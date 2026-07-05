"""Detector (T018) — ONNX Runtime çıkarımı, contracts/detector.md.

electrack-model'in ürettiği YOLO tabanlı `components.onnx` ile cihaz-üstü tespit:
letterbox ön-işleme → çıkarım → decode + sınıf-içi NMS → orijinal kare
koordinatlarına geri dönüşüm. İki-eşik mantığı (model-io.md): det eşiği altı
bastırılır (G1), tür eşiği altı `type_id=None` (bilinmeyen, G2).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from electrack import config
from electrack.core.logging import get_logger

log = get_logger("detection")


@dataclass(frozen=True)
class Detection:
    bbox: tuple[int, int, int, int]  # x, y, w, h — orijinal kare pikselleri
    type_id: str | None
    type_confidence: float


class Detector:
    def __init__(
        self,
        model_path: str | Path = config.MODEL_PATH,
        conf_threshold: float = config.DET_CONF_THRESHOLD,
        type_threshold: float = config.TYPE_CONF_THRESHOLD,
        iou_threshold: float = config.NMS_IOU_THRESHOLD,
        providers: list[str] | None = None,
    ):
        import onnxruntime as ort  # içe aktarma maliyeti yalnızca kullanana

        model_path = Path(model_path)
        if not model_path.exists():
            raise FileNotFoundError(
                f"Tespit modeli bulunamadı: {model_path} — electrack-model teslimatı (T017b)"
            )
        self.conf_threshold = conf_threshold
        self.type_threshold = type_threshold
        self.iou_threshold = iou_threshold
        self._session = ort.InferenceSession(
            str(model_path), providers=providers or _select_providers(ort)
        )
        model_input = self._session.get_inputs()[0]
        self._input_name = model_input.name
        # Giriş boyutu modelin kendisinden okunur (export imgsz'ine bağlı) —
        # model değişiminde config güncellemesi gerekmez
        self._size = (
            int(model_input.shape[2])
            if isinstance(model_input.shape[2], int)
            else config.MODEL_INPUT_SIZE
        )
        n_out = self._session.get_outputs()[0].shape[1]
        if n_out != 4 + len(config.CLASS_NAMES):
            raise ValueError(
                f"Model çıktısı {n_out} öznitelikli; config.CLASS_NAMES ile uyumsuz "
                f"(beklenen {4 + len(config.CLASS_NAMES)}) — sınıf listesi eşleşmiyor (T017b)"
            )

    @property
    def input_size(self) -> int:
        return self._size

    # --- sözleşme yüzeyi -------------------------------------------------

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """BGR kare → tespit listesi. Yan etkisiz, deterministik (G3, G5)."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            raise ValueError("Geçersiz kare: boş veya None")
        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError(f"BGR HxWx3 kare bekleniyor, gelen: {frame.shape}")

        blob, scale, pad_x, pad_y = self._letterbox(frame)
        raw = self._run_model(blob)
        return self._postprocess(raw, frame.shape[:2], scale, pad_x, pad_y)

    # --- iç adımlar -------------------------------------------------------

    def _letterbox(self, frame: np.ndarray) -> tuple[np.ndarray, float, float, float]:
        h, w = frame.shape[:2]
        size = self._size
        scale = min(size / w, size / h)
        new_w, new_h = round(w * scale), round(h * scale)
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((size, size, 3), 114, dtype=np.uint8)
        pad_x, pad_y = (size - new_w) / 2, (size - new_h) / 2
        top, left = int(round(pad_y)), int(round(pad_x))
        canvas[top : top + new_h, left : left + new_w] = resized
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        blob = rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
        return blob, scale, pad_x, pad_y

    def _run_model(self, blob: np.ndarray) -> np.ndarray:
        """(1,3,S,S) → ham çıktı (1, 4+C, N). Testlerde monkeypatch noktası."""
        return self._session.run(None, {self._input_name: blob})[0]

    def _postprocess(
        self,
        raw: np.ndarray,
        frame_hw: tuple[int, int],
        scale: float,
        pad_x: float,
        pad_y: float,
    ) -> list[Detection]:
        preds = raw[0].T  # (N, 4+C)
        boxes_cxcywh = preds[:, :4]
        class_scores = preds[:, 4:]
        best_cls = class_scores.argmax(axis=1)
        best_score = class_scores.max(axis=1)

        keep = best_score >= self.conf_threshold  # G1
        if not keep.any():
            return []
        boxes_cxcywh = boxes_cxcywh[keep]
        best_cls = best_cls[keep]
        best_score = best_score[keep]

        # cxcywh → xyxy (letterbox uzayı)
        xyxy = np.empty_like(boxes_cxcywh)
        xyxy[:, 0] = boxes_cxcywh[:, 0] - boxes_cxcywh[:, 2] / 2
        xyxy[:, 1] = boxes_cxcywh[:, 1] - boxes_cxcywh[:, 3] / 2
        xyxy[:, 2] = boxes_cxcywh[:, 0] + boxes_cxcywh[:, 2] / 2
        xyxy[:, 3] = boxes_cxcywh[:, 1] + boxes_cxcywh[:, 3] / 2

        keep_idx = _nms_per_class(xyxy, best_score, best_cls, self.iou_threshold)

        frame_h, frame_w = frame_hw
        detections: list[Detection] = []
        for i in keep_idx:
            # Letterbox geri-dönüşümü → orijinal kare pikselleri
            x1 = (xyxy[i, 0] - pad_x) / scale
            y1 = (xyxy[i, 1] - pad_y) / scale
            x2 = (xyxy[i, 2] - pad_x) / scale
            y2 = (xyxy[i, 3] - pad_y) / scale
            # Kare sınırına kelepçele (component-schema garantisi)
            x1, x2 = max(0.0, x1), min(float(frame_w), x2)
            y1, y2 = max(0.0, y1), min(float(frame_h), y2)
            w, h = int(round(x2 - x1)), int(round(y2 - y1))
            if w <= 0 or h <= 0:
                continue
            score = float(best_score[i])
            # Hayali dev kutu bastırma (FR-006/SC-004): kareyi büyük oranda
            # kaplayan düşük güvenli kutular arka plan/masa yanılsamasıdır
            if (w * h) / (
                frame_w * frame_h
            ) > config.MAX_BOX_FRAME_FRACTION and score < config.LARGE_BOX_MIN_CONF:
                continue
            # İki-eşik: tür kesinliği yetersizse "bilinmeyen" (G2, FR-006)
            if score >= self.type_threshold:
                type_id: str | None = config.MODEL_CLASS_TO_TYPE[
                    config.CLASS_NAMES[int(best_cls[i])]
                ]
            else:
                type_id = None
            detections.append(
                Detection(
                    bbox=(int(round(x1)), int(round(y1)), w, h),
                    type_id=type_id,
                    type_confidence=round(score, 4),
                )
            )
        # Deterministik sıra: güven azalan, sonra konum
        detections.sort(key=lambda d: (-d.type_confidence, d.bbox))
        return detections


def _select_providers(ort) -> list[str]:
    """Yürütme sağlayıcısı seçimi (T040, research.md R3).

    1280 girişle CPU ~11 FPS'te kaldığından hızlandırma varsayılan açıktır
    (`config.ONNX_PREFER_ACCELERATION`): mevcut GPU sağlayıcıları
    (CUDA/DirectML/CoreML — M-serisi'de ölçülen ~28 FPS) CPU'nun önüne
    eklenir; hiçbiri yoksa CPU'ya düşer.
    """
    if not getattr(config, "ONNX_PREFER_ACCELERATION", False):
        return ["CPUExecutionProvider"]
    available = set(ort.get_available_providers())
    preferred = [
        p
        for p in ("CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider")
        if p in available
    ]
    return [*preferred, "CPUExecutionProvider"]


def _nms_per_class(
    xyxy: np.ndarray, scores: np.ndarray, classes: np.ndarray, iou_threshold: float
) -> list[int]:
    """Sınıf-içi greedy NMS; tutulan indeksleri döndürür."""
    kept: list[int] = []
    for cls in np.unique(classes):
        idx = np.where(classes == cls)[0]
        order = idx[np.argsort(-scores[idx])]
        while order.size:
            i = order[0]
            kept.append(int(i))
            if order.size == 1:
                break
            rest = order[1:]
            ious = _iou_one_to_many(xyxy[i], xyxy[rest])
            order = rest[ious <= iou_threshold]
    return kept


def _iou_one_to_many(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (box[2] - box[0]) * (box[3] - box[1])
    area_b = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    union = area_a + area_b - inter
    return np.where(union > 0, inter / union, 0.0)
