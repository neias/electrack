"""Kare kalite sezgileri (T020) — research.md R8, FR-014.

Ucuz istatistiklerle (histogram/fark) ışık, hareket ve mesafe ipuçları üretir;
UI bunları engellemeyen uyarı olarak gösterir.
"""

from __future__ import annotations

import cv2
import numpy as np

from electrack import config
from electrack.core.session import FrameQuality
from electrack.detection.detector import Detection


class QualityEstimator:
    def __init__(self) -> None:
        self._prev_gray: np.ndarray | None = None

    def assess(self, frame: np.ndarray, detections: list[Detection]) -> FrameQuality:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        brightness = float(gray.mean())
        contrast = float(gray.std())

        motion = 0.0
        if self._prev_gray is not None and self._prev_gray.shape == gray.shape:
            motion = float(np.abs(gray.astype(np.int16) - self._prev_gray.astype(np.int16)).mean())
        self._prev_gray = gray

        distance_hint = _distance_hint(frame.shape[:2], detections)

        advisories: list[str] = []
        if brightness < config.QUALITY_BRIGHTNESS_LOW:
            advisories.append("Görüntü karanlık — daha iyi aydınlatma deneyin")
        elif brightness > config.QUALITY_BRIGHTNESS_HIGH:
            advisories.append("Aşırı parlama var — ışığı veya kart açısını ayarlayın")
        if contrast < config.QUALITY_CONTRAST_LOW and detections:
            advisories.append("Düşük kontrast — ışığı iyileştirin")
        if motion > config.QUALITY_MOTION_HIGH:
            advisories.append("Görüntü hareketli — kartı/kamerayı sabit tutun")
        if distance_hint == "too_far":
            advisories.append("Komponentler çok küçük görünüyor — kartı yaklaştırın")
        elif distance_hint == "too_close":
            advisories.append("Kart kadraja sığmıyor — biraz uzaklaştırın")

        return FrameQuality(
            brightness=brightness,
            contrast=contrast,
            motion_blur=motion,
            distance_hint=distance_hint,
            advisories=advisories,
        )


def _distance_hint(frame_hw: tuple[int, int], detections: list[Detection]) -> str:
    """Kutu boyutlarından mesafe sezgisi (Edge: çok uzak / çok yakın)."""
    if not detections:
        return "ok"
    frame_area = frame_hw[0] * frame_hw[1]
    fractions = [(w * h) / frame_area for (_, _, w, h) in (d.bbox for d in detections)]
    median = float(np.median(fractions))
    if median < 0.0004:  # komponent karenin %0.04'ünden küçük → ayırt edilemez
        return "too_far"
    if median > 0.35:  # tek komponent karenin üçte birinden büyük → çok yakın
        return "too_close"
    return "ok"
