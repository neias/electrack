"""Fare tekerleği dijital zoom testleri (CameraView)."""

from __future__ import annotations

import numpy as np
import pytest

from electrack.core.component import DetectedComponent
from electrack.core.session import RecognitionFrame
from electrack.ui.camera_view import CameraView


@pytest.fixture()
def view(qtbot):
    v = CameraView({"ic": "Entegre / IC"})
    qtbot.addWidget(v)
    v.resize(640, 480)
    frame = RecognitionFrame(
        image=np.full((480, 640, 3), 90, dtype=np.uint8),
        components=[
            DetectedComponent(
                track_id=1, bbox=(300, 220, 40, 40), type_id="ic", type_confidence=0.9
            )
        ],
    )
    v.update_frame(frame)
    return v


def test_zoom_in_increases_scale(view):
    base_scale = view._image_geometry()[0]
    view.zoom_at(320, 240, 1.5)
    assert view._zoom == pytest.approx(1.5)
    assert view._image_geometry()[0] == pytest.approx(base_scale * 1.5)


def test_zoom_keeps_cursor_point_fixed(view):
    """İmleç altındaki görüntü noktası zoom sonrası aynı widget noktasında kalır."""
    wx, wy = 400.0, 300.0
    scale, off_x, off_y = view._image_geometry()
    ix, iy = (wx - off_x) / scale, (wy - off_y) / scale

    view.zoom_at(wx, wy, 2.0)
    scale2, off_x2, off_y2 = view._image_geometry()
    assert (ix * scale2 + off_x2, iy * scale2 + off_y2) == (
        pytest.approx(wx, abs=1.5),
        pytest.approx(wy, abs=1.5),
    )


def test_zoom_clamped_to_limits(view):
    view.zoom_at(320, 240, 100.0)
    assert view._zoom == pytest.approx(view._MAX_ZOOM)
    view.zoom_at(320, 240, 0.001)
    assert view._zoom == pytest.approx(1.0)
    # 1x'e dönünce kaydırma sıfırlanır (görüntü ortalanır)
    assert view._pan_x == 0.0 and view._pan_y == 0.0


def test_click_hits_component_while_zoomed(view, qtbot):
    """Zoom'luyken tıklama doğru komponenti bulur (geometri tutarlılığı)."""
    view.zoom_at(320, 240, 2.0)
    scale, off_x, off_y = view._image_geometry()
    # Komponent merkezi (320, 240 görüntü koordinatı) → widget koordinatı
    wx = 320 * scale + off_x
    wy = 240 * scale + off_y

    from tests.ui.test_focus_mode import click

    with qtbot.waitSignal(view.component_selected, timeout=1000) as sig:
        click(view, wx, wy)
    assert sig.args[0] == 1
