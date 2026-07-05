"""Pipeline worker (T021, T026, T033, T036) — yakalama→tespit→takip orkestrasyonu.

research.md R7: yakalama kendi iş parçacığında (CameraSource), çıkarım bu
worker'ın iş parçacığında, UI Qt olay döngüsünde. "En son kare kazanır" —
işlenemeyen ara kareler atlanır (SC-002). Sinyaller Qt kuyruklu bağlantıyla
UI thread'ine geçer (contracts/component-schema.md G1).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np

from electrack import config
from electrack.capture.camera_source import CameraError
from electrack.core.logging import get_logger
from electrack.core.session import RecognitionFrame
from electrack.detection.quality import QualityEstimator
from electrack.detection.tracker import Tracker

try:  # PySide6 her ortamda kurulu olmayabilir (ör. salt-çekirdek testleri)
    from PySide6.QtCore import QObject, Signal
except ImportError:  # pragma: no cover
    raise

log = get_logger("pipeline")


@dataclass(frozen=True)
class PartIdentification:
    """Talep-üzerine OCR + katalog sonucu (US2)."""

    track_id: int
    part_number: str | None
    part_confidence: float | None
    raw_marking_text: str | None
    description: str | None
    pinout: tuple = ()  # tuple[PinoutVariant, ...] — bacaklar ve işlevleri
    value: str | None = None  # pasiflerde çözümlenen değer, ör. "330 µF, 6.3 V" (FR-011)


class PipelineWorker(QObject):
    frame_ready = Signal(object)  # RecognitionFrame
    quality_advisory = Signal(list)  # list[str] (FR-014)
    capacity_exceeded = Signal(bool)  # FR-015
    camera_error = Signal(str)  # FR-013
    part_info_ready = Signal(object)  # PartIdentification (US2)

    def __init__(
        self,
        camera,
        detector,
        tracker: Tracker | None = None,
        quality: QualityEstimator | None = None,
        part_reader=None,
        catalog=None,
        target_fps: int = config.TARGET_FPS,
        parent=None,
    ):
        super().__init__(parent)
        self._camera = camera
        self._detector = detector
        self._tracker = tracker or Tracker()
        self._quality = quality or QualityEstimator()
        self._part_reader = part_reader
        self._catalog = catalog
        self._interval = 1.0 / max(1, target_fps)
        self._thread: threading.Thread | None = None
        self._running = False
        self._frozen = False
        self._rotation = 0  # saat yönünde çeyrek tur sayısı (0-3)
        self._last_advisories: list[str] = []
        self._last_capacity = False
        self._last_frame: RecognitionFrame | None = None
        self._lock = threading.Lock()

    # --- yaşam döngüsü ----------------------------------------------------

    def start(self) -> None:
        try:
            self._open()
        except CameraError as e:
            log.warning("Kamera hatası: %s", e)
            self.camera_error.emit(str(e))
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _open(self) -> None:
        self._camera.open()

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._camera.close()

    def _loop(self) -> None:
        while self._running:
            started = time.monotonic()
            if not self._frozen:
                try:
                    self.process_one_frame()
                except Exception:  # tek karelik hata canlı akışı öldürmesin
                    log.exception("Kare işleme hatası")
            # Hedef FPS'e göre bekle; geciktiyse hemen sıradaki EN GÜNCEL kareye geç
            elapsed = time.monotonic() - started
            if elapsed < self._interval:
                time.sleep(self._interval - elapsed)

    # --- çekirdek adım ------------------------------------------------------

    def process_one_frame(self) -> None:
        """En güncel kareyi işle ve sinyalleri yayınla. Testlerde doğrudan çağrılır."""
        frame = self._camera.latest_frame()
        if frame is None:
            if not getattr(self._camera, "is_running", True):
                self._running = False
                self.camera_error.emit(
                    "Kamera akışı kesildi. Bağlantıyı kontrol edip yeniden başlatın."
                )
            return
        if self._rotation:
            # Döndürme kareye tespitten ÖNCE uygulanır — overlay, OCR kırpımı ve
            # dışa aktarma hepsi aynı (döndürülmüş) koordinat uzayında kalır
            frame = np.ascontiguousarray(np.rot90(frame, -self._rotation))

        detections = self._detector.detect(frame)
        if config.ENABLE_AUTO_ZOOM:
            detections = self._auto_zoom_pass(frame, detections)

        # Kapasite: zarif bozulma (FR-015) — en güvenilir ilk N gösterilir, sessiz değil
        over_capacity = len(detections) > config.FRAME_CAPACITY
        if over_capacity:
            detections = sorted(detections, key=lambda d: -d.type_confidence)[
                : config.FRAME_CAPACITY
            ]
        if over_capacity != self._last_capacity:
            self._last_capacity = over_capacity
            self.capacity_exceeded.emit(over_capacity)

        components = self._tracker.update(detections)
        quality = self._quality.assess(frame, detections)
        if quality.advisories != self._last_advisories:
            self._last_advisories = list(quality.advisories)
            self.quality_advisory.emit(list(quality.advisories))

        rec = RecognitionFrame(
            image=frame,
            components=components,
            frame_quality=quality,
            is_frozen=self._frozen,
            capacity_exceeded=over_capacity,
        )
        with self._lock:
            self._last_frame = rec
        self.frame_ready.emit(rec)

    def _auto_zoom_pass(self, frame: np.ndarray, detections: list) -> list:
        """Dijital kart yakınlaştırma: tespit kümesi karede küçük kalıyorsa
        kart bölgesini kırpıp tespiti orada tekrarla (koordinatlar geri eşlenir).

        Uzak/telefon kamerası kurulumunda komponentler letterbox sonrası çok
        küçüldüğünden sınıflandırma güveni düşer; keskin geniş kareden dijital
        kırpma bunu telafi eder (optik zoom bulanıklığına gerek kalmaz).
        """
        if not detections:
            return detections
        fh, fw = frame.shape[:2]
        x1 = min(d.bbox[0] for d in detections)
        y1 = min(d.bbox[1] for d in detections)
        x2 = max(d.bbox[0] + d.bbox[2] for d in detections)
        y2 = max(d.bbox[1] + d.bbox[3] for d in detections)
        if (x2 - x1) * (y2 - y1) >= config.ZOOM_MIN_BOARD_FRACTION * fw * fh:
            return detections  # kart zaten kadrajı dolduruyor — ikinci geçiş gereksiz

        mx = int((x2 - x1) * config.ZOOM_MARGIN)
        my = int((y2 - y1) * config.ZOOM_MARGIN)
        cx1, cy1 = max(0, x1 - mx), max(0, y1 - my)
        cx2, cy2 = min(fw, x2 + mx), min(fh, y2 + my)
        # Çok dar kırpım tespit için anlamsız — merkez etrafında minimuma genişlet
        cx1, cx2 = _expand_span(cx1, cx2, _MIN_ZOOM_CROP, fw)
        cy1, cy2 = _expand_span(cy1, cy2, _MIN_ZOOM_CROP, fh)
        if cx2 - cx1 < 64 or cy2 - cy1 < 64:
            return detections  # kare zaten küçücük
        crop = frame[cy1:cy2, cx1:cx2]
        try:
            zoomed = self._detector.detect(crop)
        except Exception:
            log.exception("Yakınlaştırma geçişi hatası")
            return detections
        if not zoomed:
            return detections  # kırpımda hiçbir şey yoksa ilk geçiş sonuçları kalsın
        # Kırpım koordinatları → tam kare koordinatları
        from electrack.detection.detector import Detection

        return [
            Detection(
                bbox=(d.bbox[0] + cx1, d.bbox[1] + cy1, d.bbox[2], d.bbox[3]),
                type_id=d.type_id,
                type_confidence=d.type_confidence,
            )
            for d in zoomed
        ]

    # --- görüntü döndürme -----------------------------------------------------

    def rotate(self) -> int:
        """Görüntüyü saat yönünde 90° döndür; yeni açıyı (derece) döndürür.

        Koordinat uzayı değiştiği için takip sıfırlanır. Donmuş moddaysa yeni
        yönelimli taze bir kare işlenir (donmuş görünüm güncellenir).
        """
        self._rotation = (self._rotation + 1) % 4
        self._tracker.reset()
        if self._frozen:
            try:
                self.process_one_frame()
            except Exception:
                log.exception("Döndürme sonrası kare işleme hatası")
        return self._rotation * 90

    # --- dondurma (US3, FR-012) -------------------------------------------

    def freeze(self) -> None:
        self._frozen = True
        with self._lock:
            if self._last_frame is not None:
                self._last_frame.is_frozen = True

    def unfreeze(self) -> None:
        self._frozen = False

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    def last_frame(self) -> RecognitionFrame | None:
        with self._lock:
            return self._last_frame

    # --- talep-üzerine parça tanıma (US2, T033) -----------------------------

    def request_part_info(self, track_id: int) -> bool:
        """Seçilen komponentin bölgesinden OCR + katalog eşleşmesi (asenkron).

        YALNIZCA görüntü donmuşken çalışır: canlı akışta kare hareketli/bulanık
        olduğundan okuma isabetsizdi. Başlatıldıysa True, (donmamış / komponent
        bulunamadı) başlatılamadıysa False döner. Canlı döngü dışında ayrı bir
        iş parçacığında çalışır (SC-002 korunur).
        """
        if not self._frozen:
            return False
        with self._lock:
            rec = self._last_frame
        if rec is None:
            return False
        target = next((c for c in rec.components if c.track_id == track_id), None)
        if target is None:
            return False
        crop = _crop_with_margin(rec.image, target.bbox)
        threading.Thread(
            target=self._identify_part, args=(track_id, crop, target.type_id), daemon=True
        ).start()
        return True

    def apply_manual_marking(self, track_id: int, raw_text: str) -> None:
        """OCR hatalı okuduğunda kullanıcının elle girdiği işaretlemeyi işle.

        OCR çalıştırılmaz; katalog eşleşmesi + değer çözümleme aynı yoldan
        yapılır ve sonuç `part_info_ready` ile panele döner.
        """
        type_id = None
        with self._lock:
            rec = self._last_frame
        if rec is not None:
            target = next((c for c in rec.components if c.track_id == track_id), None)
            if target is not None:
                type_id = target.type_id
        self._resolve_marking(track_id, raw_text.strip() or None, confidence=None, type_id=type_id)

    def _identify_part(self, track_id: int, crop: np.ndarray, type_id: str | None = None) -> None:
        raw_text: str | None = None
        confidence: float | None = None
        if self._part_reader is not None:
            try:
                result = self._part_reader.read_marking(crop)
                raw_text = result.raw_text
                confidence = result.confidence if raw_text else None
            except Exception:
                log.exception("OCR hatası (track %d)", track_id)
        self._resolve_marking(track_id, raw_text, confidence, type_id)

    def _resolve_marking(
        self,
        track_id: int,
        raw_text: str | None,
        confidence: float | None,
        type_id: str | None,
    ) -> None:
        """Okunan/girilen metni katalog + değer çözümlemeden geçirip yayınla."""
        part_number = None
        description = None
        pinout: tuple = ()
        value: str | None = None
        if raw_text and self._catalog is not None:
            match = self._catalog.match_part(raw_text)
            if match is not None:
                part_number = match.part_number
                description = match.description
                pinout = match.pinout
        if part_number is None:
            # Pasiflerde işaretleme parça no. değil DEĞERdir (FR-011):
            # "330 6.3V" → 330 µF / 6.3 V; SMD direnç "472" → 4.7 kΩ
            from electrack.ocr.value_parser import parse_value

            value = parse_value(type_id, raw_text)

        self._tracker.attach_part_info(track_id, part_number, confidence, raw_text)
        self.part_info_ready.emit(
            PartIdentification(
                track_id=track_id,
                part_number=part_number,
                part_confidence=confidence,
                raw_marking_text=raw_text,
                description=description,
                pinout=pinout,
                value=value,
            )
        )


_MIN_ZOOM_CROP = 320  # piksel — yakınlaştırma kırpımının alt sınırı


def _expand_span(lo: int, hi: int, min_size: int, limit: int) -> tuple[int, int]:
    """[lo, hi) aralığını merkez sabit kalarak en az min_size'a genişlet (sınır içi)."""
    if hi - lo >= min_size or limit < min_size:
        return lo, hi
    center = (lo + hi) / 2
    new_lo = int(max(0, min(center - min_size / 2, limit - min_size)))
    return new_lo, min(limit, new_lo + min_size)


def _crop_with_margin(image: np.ndarray, bbox: tuple[int, int, int, int], margin: float = 0.15):
    """OCR için bbox'ı küçük bir kenar payıyla kırp."""
    x, y, w, h = bbox
    ih, iw = image.shape[:2]
    mx, my = int(w * margin), int(h * margin)
    x1, y1 = max(0, x - mx), max(0, y - my)
    x2, y2 = min(iw, x + w + mx), min(ih, y + h + my)
    return image[y1:y2, x1:x2].copy()
