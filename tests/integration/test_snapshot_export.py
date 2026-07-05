"""Entegrasyon (T035): dondurulmuş kare + overlay → dosya dışa aktarımı (FR-012)."""

from __future__ import annotations

import numpy as np
import pytest

from electrack.core.component import DetectedComponent
from electrack.core.session import RecognitionFrame
from electrack.export.snapshot import export_snapshot

pytest.importorskip("PySide6")


@pytest.fixture(autouse=True)
def qapp():
    """QImage/QPainter için QGuiApplication (offscreen)."""
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication([])
    yield app


def make_frozen_frame() -> RecognitionFrame:
    image = np.full((240, 320, 3), 70, dtype=np.uint8)
    components = [
        DetectedComponent(track_id=1, bbox=(40, 40, 80, 40), type_id="ic", type_confidence=0.9),
        DetectedComponent(track_id=2, bbox=(180, 120, 30, 30), type_id=None, type_confidence=0.4),
    ]
    return RecognitionFrame(image=image, components=components, is_frozen=True)


def test_export_writes_single_image_with_overlay(tmp_path):
    rec = make_frozen_frame()
    out = export_snapshot(rec, {"ic": "Entegre / IC"}, tmp_path / "snap.png")
    assert out.exists() and out.stat().st_size > 0

    # Overlay gömülü: dışa aktarılan görüntü ham kareden farklı pikseller içerir
    from PySide6.QtGui import QImage

    exported = QImage(str(out))
    assert exported.width() == 320 and exported.height() == 240
    raw_gray = 70
    # İşaret kutusunun üst kenarında overlay rengi ham gri değerden farklı olmalı
    px = exported.pixelColor(40, 40)
    assert (px.red(), px.green(), px.blue()) != (raw_gray, raw_gray, raw_gray)


def test_export_jpeg(tmp_path):
    rec = make_frozen_frame()
    out = export_snapshot(rec, {}, tmp_path / "snap.jpg")
    assert out.exists() and out.stat().st_size > 0


def test_export_writes_nothing_else(tmp_path):
    """Tek seferlik dışa aktarma — başka dosya/geçmiş oluşmaz (FR-012)."""
    rec = make_frozen_frame()
    export_snapshot(rec, {}, tmp_path / "only.png")
    assert [p.name for p in tmp_path.iterdir()] == ["only.png"]
