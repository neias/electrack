"""Entegrasyon: sabit görüntü → gerçek ONNX modeli → tespit → tür etiketi (T014).

Gerçek `components.onnx` ile çalışır (model repoda gömülü). Sentetik görüntüde
modelin ne bulacağı garanti edilmez; bu testler sözleşme değişmezlerini doğrular:
boş sahnede hayali kutu yok (SC-004), dönen tespitler geçerli ve katalogla eşleşir.
"""

from __future__ import annotations

import pytest

from electrack.catalog.catalog import Catalog
from electrack.config import CLASS_NAMES, MODEL_PATH
from electrack.detection.detector import Detector

pytestmark = pytest.mark.skipif(
    not MODEL_PATH.exists(), reason="components.onnx teslim edilmemiş (T017b)"
)


@pytest.fixture(scope="module")
def real_detector():
    return Detector()


def test_blank_surface_no_phantom_marks(real_detector, blank_frame):
    """SC-004/G4: boş yüzeyde hiçbir işaret çizilmez."""
    assert real_detector.detect(blank_frame) == []


def test_dark_empty_frame_no_phantom_marks(real_detector, dark_frame):
    """Karanlık boş karede de hayali kutu yok (FR-006)."""
    assert real_detector.detect(dark_frame) == []


def test_synthetic_board_detections_are_valid(
    real_detector, synthetic_board_frame, catalog_db_path
):
    """Dönen her tespit: kare içi bbox, geçerli tür kodu, katalog karşılığı (FR-004)."""
    h, w = synthetic_board_frame.shape[:2]
    catalog = Catalog(catalog_db_path)
    detections = real_detector.detect(synthetic_board_frame)
    for d in detections:  # sentetik görüntüde tespit olmayabilir — olanlar geçerli olmalı
        x, y, bw, bh = d.bbox
        assert x >= 0 and y >= 0 and x + bw <= w and y + bh <= h and bw > 0 and bh > 0
        assert d.type_confidence >= 0.25
        if d.type_id is not None:
            assert d.type_id in CLASS_NAMES
            assert catalog.get_type(d.type_id) is not None


def test_determinism_on_real_model(real_detector, synthetic_board_frame):
    """G3: gerçek modelde de aynı kare → aynı çıktı."""
    r1 = real_detector.detect(synthetic_board_frame)
    r2 = real_detector.detect(synthetic_board_frame)
    assert r1 == r2


def test_detection_fully_offline(monkeypatch, real_detector, synthetic_board_frame):
    """S7/FR-016: ağ tamamen engelliyken tespit çalışır — hiçbir ağ isteği yok."""
    import socket

    def no_network(*args, **kwargs):
        raise AssertionError("Tespit yolu ağ erişimi denedi — FR-016 ihlali")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    real_detector.detect(synthetic_board_frame)  # istisnasız tamamlanmalı
