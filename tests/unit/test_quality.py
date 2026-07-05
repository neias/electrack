"""FrameQuality sezgileri birim testleri (T041 — research.md R8, FR-014)."""

import numpy as np

from electrack.detection.detector import Detection
from electrack.detection.quality import QualityEstimator


def test_dark_frame_advises_lighting(dark_frame):
    q = QualityEstimator().assess(dark_frame, [])
    assert q.brightness < 50
    assert any("aydınlat" in a.lower() or "karanlık" in a.lower() for a in q.advisories)


def test_overexposed_frame_advises_glare():
    bright = np.full((480, 640, 3), 245, dtype=np.uint8)
    q = QualityEstimator().assess(bright, [])
    assert any("parlama" in a.lower() for a in q.advisories)


def test_normal_frame_no_advisories(blank_frame):
    q = QualityEstimator().assess(blank_frame, [])
    assert q.advisories == []
    assert q.distance_hint == "ok"


def test_motion_between_frames_advises_stability(blank_frame):
    est = QualityEstimator()
    est.assess(blank_frame, [])
    moved = blank_frame.copy()
    moved[:, : moved.shape[1] // 2] = 255  # karenin yarısı değişti — hızlı hareket
    q = est.assess(moved, [])
    assert q.motion_blur > 0
    assert any("sabit" in a.lower() or "hareket" in a.lower() for a in q.advisories)


def test_tiny_boxes_hint_too_far(blank_frame):
    tiny = [
        Detection(bbox=(i * 20, 50, 5, 5), type_id="resistor", type_confidence=0.8)
        for i in range(5)
    ]
    q = QualityEstimator().assess(blank_frame, tiny)
    assert q.distance_hint == "too_far"
    assert any("yaklaştır" in a.lower() for a in q.advisories)


def test_huge_box_hints_too_close(blank_frame):
    huge = [Detection(bbox=(10, 10, 620, 400), type_id="ic", type_confidence=0.9)]
    q = QualityEstimator().assess(blank_frame, huge)
    assert q.distance_hint == "too_close"
    assert any("uzaklaştır" in a.lower() for a in q.advisories)
