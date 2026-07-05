"""Pipeline sinyal sözleşme testleri (T015 — contracts/component-schema.md T1–T3).

Worker, sahte kamera/detektör ile kurulur; sinyaller qtbot ile doğrulanır.
"""

from __future__ import annotations

import numpy as np
import pytest

from electrack.capture.camera_source import CameraError
from electrack.detection.detector import Detection
from electrack.pipeline.worker import PipelineWorker


class FakeCamera:
    """Sabit kare döndüren kamera kaynağı."""

    def __init__(self, frame):
        self._frame = frame
        self.opened = False

    def open(self):
        self.opened = True

    def latest_frame(self):
        return self._frame.copy()

    def close(self):
        self.opened = False


class FailingCamera(FakeCamera):
    def open(self):
        raise CameraError("Kamera açılamadı veya erişim izni yok")


class FakeDetector:
    def __init__(self, detections):
        self._detections = detections

    def detect(self, frame):
        return list(self._detections)


def make_worker(camera, detector):
    return PipelineWorker(camera=camera, detector=detector)


def test_t1_camera_error_emitted_no_crash(qtbot, blank_frame):
    """T1: kamera açılamıyor → camera_error yayınlanır, çökme yok (FR-013)."""
    worker = make_worker(FailingCamera(blank_frame), FakeDetector([]))
    with qtbot.waitSignal(worker.camera_error, timeout=1000) as sig:
        worker.start()
    worker.stop()
    assert "amera" in sig.args[0]  # yönlendirici Türkçe mesaj


def test_t2_capacity_exceeded_on_dense_scene(qtbot, blank_frame):
    """T2: 60 komponentli sahne → capacity_exceeded(True) (FR-015)."""
    dense = [
        Detection(bbox=(5 * i, 10, 4, 4), type_id="resistor", type_confidence=0.9)
        for i in range(60)
    ]
    worker = make_worker(FakeCamera(blank_frame), FakeDetector(dense))
    worker._open()
    with qtbot.waitSignal(worker.capacity_exceeded, timeout=1000) as cap_sig:
        with qtbot.waitSignal(worker.frame_ready, timeout=1000) as frame_sig:
            worker.process_one_frame()
    assert cap_sig.args[0] is True
    rec = frame_sig.args[0]
    assert rec.capacity_exceeded is True
    # Zarif bozulma: en fazla kapasite kadar komponent gösterilir, sessizce değil
    from electrack.config import FRAME_CAPACITY

    assert len(rec.components) == FRAME_CAPACITY


def test_t3_low_light_quality_advisory(qtbot, dark_frame):
    """T3: düşük parlaklık karesi → quality_advisory ışık ipucu içerir (FR-014)."""
    worker = make_worker(FakeCamera(dark_frame), FakeDetector([]))
    worker._open()
    with qtbot.waitSignal(worker.quality_advisory, timeout=1000) as sig:
        worker.process_one_frame()
    advisories = sig.args[0]
    assert any("ışık" in a.lower() or "aydınlat" in a.lower() for a in advisories)


def test_frame_ready_components_have_stable_track_ids(qtbot, blank_frame):
    """FR-005: ardışık karelerde aynı nesne aynı track_id'yi korur."""
    det = [Detection(bbox=(100, 100, 40, 30), type_id="ic", type_confidence=0.9)]
    worker = make_worker(FakeCamera(blank_frame), FakeDetector(det))
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as s1:
        worker.process_one_frame()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as s2:
        worker.process_one_frame()
    id1 = s1.args[0].components[0].track_id
    id2 = s2.args[0].components[0].track_id
    assert id1 == id2
