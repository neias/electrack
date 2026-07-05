"""PartReader OCR sözleşme testleri (T027 — contracts/ocr.md T1–T3)."""

from __future__ import annotations

import socket

import cv2
import numpy as np
import pytest

from electrack.ocr.part_reader import MarkingResult, PartReader


class FakeBackend:
    """Deterministik OCR arka ucu — sözleşme mantığını motordan bağımsız test eder."""

    def __init__(self, results):
        self.results = results
        self.received = None

    def read(self, image):
        self.received = image
        return self.results


def make_ic_crop(text: str = "LM358") -> np.ndarray:
    crop = np.full((60, 160, 3), 30, dtype=np.uint8)
    cv2.putText(crop, text, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (220, 220, 220), 2)
    return crop


def test_t1_clear_marking_is_read():
    """T1: net 'LM358' işaretli kırpım → raw_text metni içerir."""
    reader = PartReader(backend=FakeBackend([("LM358", 0.94)]))
    result = reader.read_marking(make_ic_crop())
    assert result.raw_text is not None
    assert "LM358" in result.raw_text
    assert result.confidence == pytest.approx(0.94, abs=1e-3)


def test_t2_unreadable_crop_returns_null():
    """T2/G2: okunamaz kırpım → raw_text=None, asla uydurma metin yok (FR-011)."""
    reader = PartReader(backend=FakeBackend([]))
    result = reader.read_marking(make_ic_crop())
    assert result == MarkingResult(raw_text=None, confidence=0.0)


def test_t2b_low_confidence_noise_filtered():
    """Gürültü (düşük güvenli OCR çıktısı) bastırılır → null."""
    reader = PartReader(backend=FakeBackend([("~%#@", 0.11)]))
    result = reader.read_marking(make_ic_crop())
    assert result.raw_text is None


def test_t2c_empty_crop_returns_null():
    reader = PartReader(backend=FakeBackend([("LM358", 0.9)]))
    assert reader.read_marking(np.empty((0, 0, 3), dtype=np.uint8)).raw_text is None


def test_t3_offline_no_network(monkeypatch):
    """T3/G1: ağ tamamen engelliyken read_marking çalışır (FR-016)."""

    def no_network(*args, **kwargs):
        raise AssertionError("OCR ağ erişimi denedi — FR-016 ihlali")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    reader = PartReader(backend=FakeBackend([("ATMEGA328P", 0.88)]))
    result = reader.read_marking(make_ic_crop("ATMEGA328P"))
    assert result.raw_text == "ATMEGA328P"


def test_g3_input_not_modified():
    """G3: girdi kırpımı değiştirilmez (yan etkisizlik)."""
    crop = make_ic_crop()
    original = crop.copy()
    PartReader(backend=FakeBackend([("X", 0.9)])).read_marking(crop)
    assert np.array_equal(crop, original)


class VariantAwareBackend:
    """Ters kontrast varyantında daha iyi okuyan sahte motor."""

    def read(self, image):
        # Ön işlenmiş görüntünün ortalama parlaklığına göre farklı sonuç:
        # koyu görüntü (ters çevrilmiş açık yazı) daha güvenli okunur
        if image.mean() > 127:
            return [("5 65931", 0.4)]  # bozuk okuma
        return [("TDA7056AT", 0.92)]  # doğru okuma


def test_best_contrast_variant_wins():
    """Normal ve ters kontrast denenir; toplam güveni yüksek olan seçilir."""
    reader = PartReader(backend=VariantAwareBackend())
    result = reader.read_marking(make_ic_crop("TDA7056AT"))
    assert result.raw_text == "TDA7056AT"
    assert result.confidence == pytest.approx(0.92, abs=1e-3)
