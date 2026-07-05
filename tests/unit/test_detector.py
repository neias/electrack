"""Detector sözleşme testleri (T013 — contracts/detector.md T1–T4, G1–G4).

Gerçek ONNX oturumu yerine `_run_model` monkeypatch'lenir; böylece son-işleme
mantığı (eşikler, bilinmeyen, NMS, koordinat dönüşümü) deterministik ve model
ağırlıklarından bağımsız test edilir. Gerçek modelle uçtan uca akış
tests/integration/test_live_detection.py içindedir.
"""

from __future__ import annotations

import numpy as np
import pytest

from electrack.config import CLASS_NAMES, MODEL_INPUT_SIZE
from electrack.detection.detector import Detector


def make_raw_output(anchors: list[tuple[float, float, float, float, dict[int, float]]]):
    """Sentetik YOLO ham çıktısı üret: (1, 4+6, 8400).

    anchors: (cx, cy, w, h, {class_id: score}) — 640×640 letterbox uzayında.
    """
    n_attrs = 4 + len(CLASS_NAMES)
    out = np.zeros((1, n_attrs, 8400), dtype=np.float32)
    for i, (cx, cy, w, h, scores) in enumerate(anchors):
        out[0, 0, i] = cx
        out[0, 1, i] = cy
        out[0, 2, i] = w
        out[0, 3, i] = h
        for cls_id, score in scores.items():
            out[0, 4 + cls_id, i] = score
    return out


@pytest.fixture()
def detector(monkeypatch):
    """Gerçek model dosyasıyla kurulan ama çıkarımı enjekte edilebilir detektör."""
    # CPU sağlayıcı: son-işleme testleri çıkarım yolunu kullanmaz (_run_model
    # monkeypatch'li); CoreML derleme maskesini test başına ödememek için.
    det = Detector(conf_threshold=0.25, type_threshold=0.50, providers=["CPUExecutionProvider"])

    def inject(raw):
        monkeypatch.setattr(det, "_run_model", lambda blob: raw)

    det.inject = inject
    return det


# 640×640 kare → letterbox birebir (ölçek 1, dolgu 0); koordinatlar aynı kalır
SQUARE = (MODEL_INPUT_SIZE, MODEL_INPUT_SIZE, 3)


def test_t1_known_component_returns_expected_type(detector):
    """T1: eşik üstü tespit → doğru type_id + güven."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    detector.inject(make_raw_output([(320, 240, 80, 40, {0: 0.92})]))  # ic
    result = detector.detect(frame)
    assert len(result) == 1
    d = result[0]
    assert d.type_id == "ic"
    assert d.type_confidence == pytest.approx(0.92, abs=1e-3)
    x, y, w, h = d.bbox
    assert (x, y, w, h) == (280, 220, 80, 40)


def test_t2_empty_scene_returns_empty_list(detector):
    """T2/G4: boş sahne → boş liste (asla hayali kutu — SC-004)."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    detector.inject(make_raw_output([]))
    assert detector.detect(frame) == []


def test_t3_invalid_frame_raises(detector):
    """T3: None/boş kare → ValueError."""
    with pytest.raises(ValueError):
        detector.detect(None)
    with pytest.raises(ValueError):
        detector.detect(np.empty((0, 0, 3), dtype=np.uint8))


def test_t4_ambiguous_object_is_unknown(detector):
    """T4/G2: det eşiği üstü ama tür eşiği altı → type_id=None (bilinmeyen)."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    detector.inject(make_raw_output([(320, 240, 60, 60, {3: 0.35})]))  # 0.25 < 0.35 < 0.50
    result = detector.detect(frame)
    assert len(result) == 1
    assert result[0].type_id is None
    assert result[0].type_confidence == pytest.approx(0.35, abs=1e-3)


def test_g1_below_det_threshold_suppressed(detector):
    """G1: det eşiği altındaki adaylar hiç dönmez (FR-007)."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    detector.inject(make_raw_output([(320, 240, 60, 60, {2: 0.10})]))
    assert detector.detect(frame) == []


def test_g3_deterministic(detector):
    """G3: aynı kare + aynı eşik → aynı çıktı."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    raw = make_raw_output([(100, 100, 40, 30, {4: 0.8}), (500, 400, 50, 50, {1: 0.7})])
    detector.inject(raw)
    r1 = detector.detect(frame)
    r2 = detector.detect(frame)
    assert r1 == r2


def test_nms_suppresses_duplicate_boxes(detector):
    """Aynı nesneye çakışan iki aday → tek kutu (model-io.md değişmezi)."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    detector.inject(
        make_raw_output(
            [
                (320, 240, 80, 40, {0: 0.9}),
                (322, 242, 80, 40, {0: 0.85}),  # neredeyse aynı kutu
            ]
        )
    )
    result = detector.detect(frame)
    assert len(result) == 1
    assert result[0].type_confidence == pytest.approx(0.9, abs=1e-3)


def test_bbox_clamped_to_frame(detector):
    """bbox her zaman kare sınırları içinde (component-schema garantisi)."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    s = MODEL_INPUT_SIZE
    detector.inject(make_raw_output([(s - 10, s - 10, 60, 60, {5: 0.8})]))  # kenardan taşar
    result = detector.detect(frame)
    assert len(result) == 1
    x, y, w, h = result[0].bbox
    assert x >= 0 and y >= 0
    assert x + w <= MODEL_INPUT_SIZE and y + h <= MODEL_INPUT_SIZE
    assert w > 0 and h > 0


def test_oversized_low_conf_box_suppressed(detector):
    """Kareyi büyük oranda kaplayan düşük güvenli kutu → bastırılır (FR-006/SC-004).

    Gerçek vaka: masa yüzeyine %20'lik 0.41 güvenli 'bilinmeyen' dev kutu.
    """
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    s = MODEL_INPUT_SIZE
    detector.inject(make_raw_output([(s / 2, s / 2, s * 0.7, s * 0.5, {2: 0.41})]))  # %35 alan
    assert detector.detect(frame) == []


def test_oversized_high_conf_box_kept(detector):
    """Büyük ama yüksek güvenli kutu (çok yakın tutulan komponent) kalır."""
    frame = np.full(SQUARE, 100, dtype=np.uint8)
    s = MODEL_INPUT_SIZE
    detector.inject(make_raw_output([(s / 2, s / 2, s * 0.7, s * 0.5, {0: 0.9})]))
    result = detector.detect(frame)
    assert len(result) == 1
    assert result[0].type_id == "ic"


def test_coordinates_mapped_back_for_non_square_frame(detector):
    """Letterbox geri-dönüşümü: geniş karede koordinatlar orijinale ölçeklenir."""
    fw, fh = 1920, 1080
    frame = np.full((fh, fw, 3), 100, dtype=np.uint8)
    size = detector.input_size
    scale = min(size / fw, size / fh)
    pad_x, pad_y = (size - fw * scale) / 2, (size - fh * scale) / 2
    # Orijinalde (960, 540) merkezli 300×150 kutu → letterbox uzayına ileri dönüşüm
    cx, cy, w, h = 960 * scale + pad_x, 540 * scale + pad_y, 300 * scale, 150 * scale
    detector.inject(make_raw_output([(cx, cy, w, h, {0: 0.9})]))
    result = detector.detect(frame)
    assert len(result) == 1
    x, y, bw, bh = result[0].bbox
    assert (x + bw / 2, y + bh / 2) == pytest.approx((960, 540), abs=2)
    assert (bw, bh) == pytest.approx((300, 150), abs=2)
