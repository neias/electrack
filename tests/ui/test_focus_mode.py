"""Odak modu testleri: seçimde diğer işaretler gizlenir, boş tıklama geri getirir."""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent

from electrack.core.component import DetectedComponent
from electrack.core.session import RecognitionFrame
from electrack.ui.camera_view import CameraView


def click(widget, x: float, y: float) -> None:
    event = QMouseEvent(
        QMouseEvent.MouseButtonPress,
        QPointF(x, y),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier,
    )
    widget.mousePressEvent(event)


@pytest.fixture()
def view(qtbot):
    v = CameraView({"ic": "Entegre / IC"})
    qtbot.addWidget(v)
    v.resize(640, 480)
    frame = RecognitionFrame(
        image=np.full((480, 640, 3), 90, dtype=np.uint8),
        components=[
            DetectedComponent(
                track_id=1, bbox=(50, 50, 100, 80), type_id="ic", type_confidence=0.9
            ),
            DetectedComponent(
                track_id=2, bbox=(400, 300, 80, 60), type_id="resistor", type_confidence=0.8
            ),
        ],
    )
    v.update_frame(frame)
    return v


def test_click_component_focuses_only_it(view, qtbot):
    """Komponente tıkla → yalnızca o gösterilir (odak modu)."""
    with qtbot.waitSignal(view.component_selected, timeout=1000) as sig:
        click(view, 100, 90)  # track 1 kutusunun içi
    assert sig.args[0] == 1
    visible = view.visible_components()
    assert len(visible) == 1
    assert visible[0].track_id == 1


def test_click_empty_area_restores_all(view, qtbot):
    """Boş alana tıkla → seçim bırakılır, tüm komponentler geri gelir."""
    click(view, 100, 90)  # önce odaklan
    assert len(view.visible_components()) == 1
    with qtbot.waitSignal(view.selection_cleared, timeout=1000):
        click(view, 300, 450)  # boş alan
    assert len(view.visible_components()) == 2


def test_click_hidden_component_area_counts_as_empty(view, qtbot):
    """Odak modundayken gizli komponentin üzerine tıklama = boş alan (odaktan çıkar)."""
    click(view, 100, 90)  # track 1'e odaklan
    with qtbot.waitSignal(view.selection_cleared, timeout=1000):
        click(view, 430, 330)  # track 2'nin (gizli) kutusu
    assert len(view.visible_components()) == 2


def test_no_selection_click_empty_is_noop(view, qtbot):
    """Seçim yokken boş alana tıklama sinyal üretmez, hepsi görünür kalır."""
    click(view, 300, 450)
    assert len(view.visible_components()) == 2
