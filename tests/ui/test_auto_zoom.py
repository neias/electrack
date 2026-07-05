"""Otomatik kart yakınlaştırma testleri (dijital ROI ikinci geçiş)."""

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


class RecordingDetector:
    """Çağrı başına verilen sonuç listelerini döndürür; girdileri kaydeder."""

    def __init__(self, per_call_results):
        self._results = list(per_call_results)
        self.received_shapes = []

    def detect(self, frame):
        self.received_shapes.append(frame.shape[:2])
        return list(self._results.pop(0)) if self._results else []


def test_zoom_pass_runs_when_board_small(qtbot):
    """Kart karede küçükse ikinci geçiş kırpımda çalışır ve koordinatlar geri eşlenir."""
    frame = np.full((1000, 1600, 3), 90, dtype=np.uint8)
    first = [Detection(bbox=(400, 400, 60, 40), type_id=None, type_confidence=0.4)]
    # Margin sonrası kırpım dar kalır → merkez (430, 420) etrafında 320×320'e
    # genişletilir: x 270..590, y 260..580. Kırpımdaki (10, 5) → tam karede (280, 265)
    zoomed = [Detection(bbox=(10, 5, 58, 38), type_id="ic", type_confidence=0.85)]
    det = RecordingDetector([first, zoomed])
    worker = PipelineWorker(camera=FakeCamera(frame), detector=det)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as sig:
        worker.process_one_frame()
    assert len(det.received_shapes) == 2  # tam kare + kırpım
    assert det.received_shapes[1] < det.received_shapes[0]
    comp = sig.args[0].components[0]
    assert comp.type_id == "ic"  # yakınlaştırma sınıflandırmayı düzeltti
    x, y, w, h = comp.bbox
    assert (x, y) == (280, 265)  # kırpım ofseti geri eklendi


def test_no_zoom_when_board_fills_frame(qtbot):
    """Kart kadrajı dolduruyorsa ikinci geçiş yapılmaz (gereksiz maliyet yok)."""
    frame = np.full((600, 800, 3), 90, dtype=np.uint8)
    big = [
        Detection(bbox=(20, 20, 300, 250), type_id="ic", type_confidence=0.9),
        Detection(bbox=(500, 400, 250, 150), type_id="connector", type_confidence=0.8),
    ]
    det = RecordingDetector([big])
    worker = PipelineWorker(camera=FakeCamera(frame), detector=det)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000):
        worker.process_one_frame()
    assert len(det.received_shapes) == 1  # yalnızca tam kare


def test_zoom_keeps_first_pass_if_crop_empty(qtbot):
    """Kırpım geçişi boş dönerse ilk geçiş sonuçları korunur (tespit kaybolmaz)."""
    frame = np.full((1000, 1600, 3), 90, dtype=np.uint8)
    first = [Detection(bbox=(400, 400, 60, 40), type_id="led", type_confidence=0.6)]
    det = RecordingDetector([first, []])
    worker = PipelineWorker(camera=FakeCamera(frame), detector=det)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as sig:
        worker.process_one_frame()
    assert len(sig.args[0].components) == 1
    assert sig.args[0].components[0].type_id == "led"
