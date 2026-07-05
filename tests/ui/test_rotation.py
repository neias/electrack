"""Görüntü döndürme testleri — yan/ters duran kart için 90° adımlı döndürme."""

from __future__ import annotations

import numpy as np

from electrack.detection.detector import Detection
from electrack.pipeline.worker import PipelineWorker


class FakeCamera:
    def __init__(self, frame):
        self._frame = frame

    def open(self):
        pass

    def latest_frame(self):
        return self._frame.copy()

    def close(self):
        pass


class ShapeRecordingDetector:
    def __init__(self):
        self.shapes = []

    def detect(self, frame):
        self.shapes.append(frame.shape[:2])
        return [Detection(bbox=(10, 10, 20, 20), type_id="ic", type_confidence=0.9)]


def make_worker():
    frame = np.full((480, 640, 3), 90, dtype=np.uint8)
    det = ShapeRecordingDetector()
    worker = PipelineWorker(camera=FakeCamera(frame), detector=det)
    worker._open()
    return worker, det


def test_rotate_changes_frame_orientation(qtbot):
    """90° döndürme: tespit ve yayınlanan kare döndürülmüş uzayda."""
    worker, det = make_worker()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as s1:
        worker.process_one_frame()
    assert s1.args[0].image.shape[:2] == (480, 640)

    assert worker.rotate() == 90
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as s2:
        worker.process_one_frame()
    assert s2.args[0].image.shape[:2] == (640, 480)  # dikey
    # Tam kare tespiti döndürülmüş uzayda (sonrasında auto-zoom kırpımı gelebilir)
    assert (640, 480) in det.shapes[1:]


def test_rotate_wraps_to_zero(qtbot):
    worker, _ = make_worker()
    assert worker.rotate() == 90
    assert worker.rotate() == 180
    assert worker.rotate() == 270
    assert worker.rotate() == 0


def test_rotate_while_frozen_refreshes_view(qtbot):
    """Donmuşken döndürme: donmuş görünüm yeni yönelimle tazelenir."""
    worker, _ = make_worker()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000):
        worker.process_one_frame()
    worker.freeze()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as sig:
        worker.rotate()
    rec = sig.args[0]
    assert rec.image.shape[:2] == (640, 480)
    assert rec.is_frozen is True  # donmuş kalır
