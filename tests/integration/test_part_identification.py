"""Entegrasyon (T029): komponent kırpımı → OCR → katalog → parça no. (US2).

Worker'ın talep-üzerine parça tanıma akışı sahte OCR arka ucuyla uçtan uca
doğrulanır: part_info_ready sinyali doğru PartIdentification taşır ve sonuç
sonraki karelerde track'e iliştirilmiş kalır.
"""

from __future__ import annotations

import numpy as np
import pytest

from electrack.catalog.catalog import Catalog
from electrack.detection.detector import Detection
from electrack.ocr.part_reader import PartReader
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


class FakeDetector:
    def __init__(self, detections):
        self._detections = detections

    def detect(self, frame):
        return list(self._detections)


class FakeOCRBackend:
    def __init__(self, results):
        self._results = results

    def read(self, image):
        return self._results


@pytest.fixture()
def frame():
    return np.full((480, 640, 3), 90, dtype=np.uint8)


def make_worker(frame, ocr_results, catalog_db_path):
    detections = [Detection(bbox=(100, 100, 120, 60), type_id="ic", type_confidence=0.9)]
    return PipelineWorker(
        camera=FakeCamera(frame),
        detector=FakeDetector(detections),
        part_reader=PartReader(backend=FakeOCRBackend(ocr_results)),
        catalog=Catalog(catalog_db_path),
    )


def test_selection_to_part_number(qtbot, frame, catalog_db_path):
    """Kırpım → OCR('LM358') → katalog eşleşmesi → parça no. + açıklama (SC-007)."""
    worker = make_worker(frame, [("LM358N", 0.91)], catalog_db_path)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    worker.freeze()  # OCR yalnızca donmuş görüntüde çalışır
    with qtbot.waitSignal(worker.part_info_ready, timeout=3000) as ps:
        assert worker.request_part_info(track_id)
    result = ps.args[0]
    assert result.track_id == track_id
    assert result.part_number == "LM358"
    assert result.description  # katalogdan tipik işlev açıklaması
    assert result.raw_marking_text == "LM358N"

    # Sonuç track'e iliştirildi → sonraki karede korunur (FR-009 gösterimi)
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs2:
        worker.process_one_frame()
    comp = fs2.args[0].components[0]
    assert comp.part_number == "LM358"
    assert comp.raw_marking_text == "LM358N"


def test_unreadable_marking_reports_null(qtbot, frame, catalog_db_path):
    """Okunamayan işaretleme → part_number=None, raw=None (FR-011 açık bildirim)."""
    worker = make_worker(frame, [], catalog_db_path)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    worker.freeze()  # OCR yalnızca donmuş görüntüde çalışır
    with qtbot.waitSignal(worker.part_info_ready, timeout=3000) as ps:
        assert worker.request_part_info(track_id)
    result = ps.args[0]
    assert result.part_number is None
    assert result.raw_marking_text is None


def test_capacitor_value_parsed(qtbot, frame, catalog_db_path):
    """Kondansatör seçimi: OCR '330 6.3V' → value alanı dolu (FR-011)."""
    detections = [Detection(bbox=(100, 100, 60, 60), type_id="capacitor", type_confidence=0.7)]
    worker = PipelineWorker(
        camera=FakeCamera(frame),
        detector=FakeDetector(detections),
        part_reader=PartReader(backend=FakeOCRBackend([("0Fm 330 6.3V", 0.85)])),
        catalog=Catalog(catalog_db_path),
    )
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    worker.freeze()  # OCR yalnızca donmuş görüntüde çalışır
    with qtbot.waitSignal(worker.part_info_ready, timeout=3000) as ps:
        assert worker.request_part_info(track_id)
    result = ps.args[0]
    assert result.part_number is None
    assert result.value == "330 µF, 6.3 V (elektrolitik)"
    assert result.raw_marking_text == "0Fm 330 6.3V"


def test_manual_marking_overrides_bad_ocr(qtbot, frame, catalog_db_path):
    """OCR '5 65931' gibi hatalı okudu → elle 'TDA7056AT' girilir → parça bulunur."""
    worker = make_worker(frame, [("5 65931", 0.6)], catalog_db_path)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    # OCR sonucu: eşleşme yok
    worker.freeze()  # OCR yalnızca donmuş görüntüde çalışır
    with qtbot.waitSignal(worker.part_info_ready, timeout=3000) as ps:
        assert worker.request_part_info(track_id)
    assert ps.args[0].part_number is None

    # Elle düzeltme → katalog eşleşmesi + pinout, track'e iliştirilir
    with qtbot.waitSignal(worker.part_info_ready, timeout=1000) as ps2:
        worker.apply_manual_marking(track_id, "TDA7056AT")
    result = ps2.args[0]
    assert result.part_number == "TDA7056A"
    assert result.pinout
    assert result.raw_marking_text == "TDA7056AT"

    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs2:
        worker.process_one_frame()
    assert fs2.args[0].components[0].part_number == "TDA7056A"


def test_manual_value_for_capacitor(qtbot, frame, catalog_db_path):
    """Kondansatörde elle '330 6.3V' girilir → değer çözümlenir."""
    detections = [Detection(bbox=(100, 100, 60, 60), type_id="capacitor", type_confidence=0.7)]
    worker = PipelineWorker(
        camera=FakeCamera(frame),
        detector=FakeDetector(detections),
        part_reader=None,
        catalog=Catalog(catalog_db_path),
    )
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    with qtbot.waitSignal(worker.part_info_ready, timeout=1000) as ps:
        worker.apply_manual_marking(track_id, "330 6.3V")
    assert ps.args[0].value == "330 µF, 6.3 V (elektrolitik)"


def test_ocr_refused_while_live(qtbot, frame, catalog_db_path):
    """Görüntü donmamışken OCR başlatılmaz (canlı karede okuma isabetsiz)."""
    worker = make_worker(frame, [("LM358N", 0.91)], catalog_db_path)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    emitted = []
    worker.part_info_ready.connect(emitted.append)
    assert worker.request_part_info(track_id) is False  # donmadan reddedilir
    qtbot.wait(50)
    assert emitted == []

    worker.freeze()
    assert worker.request_part_info(track_id) is True


def test_read_but_not_in_catalog(qtbot, frame, catalog_db_path):
    """Okundu ama katalogda yok → ham metin korunur, parça no. None (FR-009)."""
    worker = make_worker(frame, [("QQ99ZZ", 0.8)], catalog_db_path)
    worker._open()
    with qtbot.waitSignal(worker.frame_ready, timeout=1000) as fs:
        worker.process_one_frame()
    track_id = fs.args[0].components[0].track_id

    worker.freeze()  # OCR yalnızca donmuş görüntüde çalışır
    with qtbot.waitSignal(worker.part_info_ready, timeout=3000) as ps:
        assert worker.request_part_info(track_id)
    result = ps.args[0]
    assert result.part_number is None
    assert result.raw_marking_text == "QQ99ZZ"
