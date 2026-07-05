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


class InvertedOnlyBackend:
    """Yalnızca ters kontrastta okuyabilen sahte motor (koyu lazer yazı)."""

    def __init__(self):
        self.calls = 0

    def read(self, image):
        self.calls += 1
        if self.calls == 1:
            return []  # normal kontrast: hiçbir şey okunamadı
        return [("TDA7056AT", 0.92)]  # ters kontrast: okundu


class NormalReadsBackend:
    """Normal kontrastta okuyan motor — ters varyant hiç denenmemeli."""

    def __init__(self):
        self.calls = 0

    def read(self, image):
        self.calls += 1
        return [("LM358N", 0.9)]


def test_inverted_variant_used_only_as_fallback():
    """Normal okuma boşsa ters kontrast denenir (koyu lazer yazılar)."""
    backend = InvertedOnlyBackend()
    result = PartReader(backend=backend).read_marking(make_ic_crop("TDA7056AT"))
    assert backend.calls == 2
    assert result.raw_text == "TDA7056AT"


def test_normal_variant_wins_without_second_pass():
    """Normal kontrast okuduysa ikinci varyant çalıştırılmaz (gerileme koruması)."""
    backend = NormalReadsBackend()
    result = PartReader(backend=backend).read_marking(make_ic_crop())
    assert backend.calls == 1
    assert result.raw_text == "LM358N"


class RotationAwareBackend:
    """Yalnızca dik yönelimde (yükseklik > genişlik → 90° dönmüş) okuyan motor.

    Kırpım yatay (60×160); yazı 90° dönük monte edilmiş komponenti simüle eder:
    ancak kırpım döndürülünce (160 yüksek × 60 geniş) okunabilir.
    """

    def read(self, image):
        if image.shape[0] > image.shape[1]:
            return [("TDA7056AT", 0.9)]
        return []


def test_rotated_marking_read_via_rotation_variants():
    """Yan monte komponent: 90/180/270° denenir, dönük yazı okunur."""
    reader = PartReader(backend=RotationAwareBackend())
    result = reader.read_marking(make_ic_crop("TDA7056AT"))
    assert result.raw_text == "TDA7056AT"
    assert result.confidence == pytest.approx(0.9, abs=1e-3)


class UpsideDownBackend:
    """0°'de düşük güvenli saçma, 180°'de yüksek güvenli okuma dönen motor."""

    def __init__(self):
        self.calls = 0

    def read(self, image):
        self.calls += 1
        if self.calls == 1:
            return [("1V85OO7", 0.35)]  # baş aşağı yazının bozuk okunması
        if image.shape == (60, 160) or image.shape[0] < image.shape[1]:
            return [("LM358N", 0.88)] if self.calls >= 4 else []
        return []


def test_upside_down_marking_higher_confidence_wins():
    """0°'deki düşük güvenli bozuk okuma yerine 180°'deki emin okuma seçilir."""
    reader = PartReader(backend=UpsideDownBackend())
    result = reader.read_marking(make_ic_crop())
    assert result.raw_text == "LM358N"
