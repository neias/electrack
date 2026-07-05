"""PartReader (T031) — komponent bölgesinden işaretleme okuma, contracts/ocr.md.

Tamamen çevrimdışı, talep-üzerine OCR (research.md R5 — EasyOCR seçildi:
paketleme PaddleOCR'a göre daha basit). Motor tembel yüklenir; kurulu değilse
`is_available=False` olur ve UI bunu belirtir — canlı tespit etkilenmez.

Sözleşme: metin okunamazsa `raw_text=None` (G2 — asla uydurma yok); ağ erişimi
yok (G1 — modeller yerelde paketlenir, `download_enabled=False`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from electrack.core.logging import get_logger

log = get_logger("ocr")

_MIN_OCR_CONFIDENCE = 0.30  # altı gürültü sayılır → null (G2)
_ROTATION_ACCEPT_CONF = 0.60  # bu güvenin üstündeki okuma için diğer yönler denenmez


@dataclass(frozen=True)
class MarkingResult:
    raw_text: str | None
    confidence: float


class PartReader:
    def __init__(self, backend=None):
        """`backend`: read(image) -> list[(text, confidence)] arayüzlü nesne.

        Verilmezse EasyOCR tembel yüklenir (ilk `read_marking` çağrısında).
        """
        self._backend = backend
        self._backend_failed = False

    @property
    def is_available(self) -> bool:
        if self._backend is not None:
            return True
        if self._backend_failed:
            return False
        try:
            import easyocr  # noqa: F401
        except ImportError:
            self._backend_failed = True
            log.warning(
                "EasyOCR kurulu değil — parça no. okuma devre dışı. Kurulum: pip install -e ."
            )
        return not self._backend_failed

    def _ensure_backend(self):
        if self._backend is None:
            import easyocr

            try:
                # download_enabled=False: modeller yerelden gelir, ağ erişimi yok (G1)
                self._backend = _EasyOCRBackend(
                    easyocr.Reader(
                        ["en"],
                        gpu=False,
                        verbose=False,
                        download_enabled=False,
                        model_storage_directory=_bundled_model_dir(),
                    )
                )
            except Exception:
                self._backend_failed = True
                log.exception(
                    "EasyOCR modelleri yüklenemedi — bir kez indirmek için: "
                    "python -m electrack.ocr.download_models"
                )
                raise
        return self._backend

    def read_marking(self, component_crop: np.ndarray) -> MarkingResult:
        """Kırpılmış BGR bölgeden ham işaretleme metni (G2, G3 — yan etkisiz).

        Komponent yazıları koyu zemine açık (lazer) veya açık zemine koyu
        basılabilir; her iki kontrast varyantı denenir ve toplam güveni en
        yüksek sonuç seçilir. Talep-üzerine çalıştığı için ek maliyet kabul
        edilebilir (canlı döngü etkilenmez — SC-002).
        """
        if component_crop is None or component_crop.size == 0:
            return MarkingResult(raw_text=None, confidence=0.0)
        if not self.is_available:
            return MarkingResult(raw_text=None, confidence=0.0)

        prepared = _prepare_for_ocr(component_crop)
        # Yan/ters monte komponentler: 0/90/180/270° denenir, en güvenli okuma
        # seçilir. Düz yönde yeterince emin okuma (≥ eşik) varsa erken çıkılır —
        # tipik durumda tek deneme, dönük yazıda en fazla dört.
        best = MarkingResult(raw_text=None, confidence=0.0)
        for k in (0, 1, 2, 3):
            rotated = np.ascontiguousarray(np.rot90(prepared, k))
            result = self._read_single(rotated)
            if result.confidence > best.confidence:
                best = result
            if best.raw_text and best.confidence >= _ROTATION_ACCEPT_CONF:
                break
        return best

    def _read_single(self, image: np.ndarray) -> MarkingResult:
        """Tek yön için okuma: normal kontrast; tamamen boşsa ters kontrast yedeği."""
        for variant in (image, 255 - image):
            try:
                results = self._ensure_backend().read(variant)
            except Exception:
                log.exception("OCR motoru hatası")
                return MarkingResult(raw_text=None, confidence=0.0)
            texts = [(t.strip(), c) for t, c in results if c >= _MIN_OCR_CONFIDENCE and t.strip()]
            if texts:
                return MarkingResult(
                    raw_text=" ".join(t for t, _ in texts),
                    confidence=round(float(np.mean([c for _, c in texts])), 3),
                )
        return MarkingResult(raw_text=None, confidence=0.0)


class _EasyOCRBackend:
    # Parça işaretlemeleri büyük harf basılır — küçük harfleri de izin listesine
    # koymak karışmayı ARTIRIYOR (a↔4, l↔1 vb.); yalnızca büyük harf + rakam.
    _ALLOWLIST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,-+/ "

    def __init__(self, reader):
        self._reader = reader

    def read(self, image: np.ndarray) -> list[tuple[str, float]]:
        return [
            (text, float(conf))
            for _, text, conf in self._reader.readtext(image, allowlist=self._ALLOWLIST)
        ]


def _bundled_model_dir() -> str | None:
    """PyInstaller paketinde gömülü model dizini; geliştirmede None (~/.EasyOCR)."""
    import sys

    if getattr(sys, "frozen", False):
        bundled = Path(getattr(sys, "_MEIPASS", "")) / ".EasyOCR" / "model"
        if bundled.exists():
            return str(bundled)
    return None


def _prepare_for_ocr(crop: np.ndarray) -> np.ndarray:
    """Küçük/az kontrastlı komponent yazıları için ön işleme (research.md R5)."""
    # Küçük kırpımları büyüt — OCR küçük metinde zayıf; uzak kamera kurulumunda
    # komponent kırpımları 30-80 piksel olabiliyor, agresif büyütme gerekir
    h, w = crop.shape[:2]
    if max(h, w) < 400:
        scale = 400 / max(h, w)
        crop = cv2.resize(crop, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    # CLAHE: IC üstü düşük kontrastlı lazer yazıları belirginleştirir
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    return clahe.apply(gray)
