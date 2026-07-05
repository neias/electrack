"""DetailPanel duman testleri (T032/T034 — FR-009, FR-010, FR-011 gösterim kuralları)."""

from __future__ import annotations

import pytest

from electrack.catalog.catalog import Catalog
from electrack.core.component import DetectedComponent
from electrack.pipeline.worker import PartIdentification
from electrack.ui.detail_panel import DetailPanel


@pytest.fixture()
def panel(qtbot, catalog_db_path):
    p = DetailPanel(Catalog(catalog_db_path))
    qtbot.addWidget(p)
    return p


def comp(type_id="ic", conf=0.9):
    return DetectedComponent(
        track_id=1, bbox=(10, 10, 50, 30), type_id=type_id, type_confidence=conf
    )


def test_shows_type_and_function(panel):
    """FR-010: tür + tipik işlev gösterilir."""
    panel.show_component(comp())
    assert "Entegre" in panel._title.text()
    assert panel._function.text()  # tipik işlev dolu


def test_unknown_component_labelled(panel):
    """FR-006: type_id=None → 'Bilinmeyen komponent'."""
    panel.show_component(comp(type_id=None, conf=0.4))
    assert "Bilinmeyen" in panel._title.text()


def test_part_number_shown_when_matched(panel):
    panel.show_component(comp())
    panel.show_part_info(
        PartIdentification(1, "LM358", 0.9, "LM358N", "Çift işlemsel kuvvetlendirici")
    )
    assert "LM358" in panel._part.text()
    assert panel._hint.text() == ""


def test_raw_text_with_explicit_no_match_note(panel):
    """FR-009: katalogda yok → ham metin + 'belirlenemedi' açık bildirimi."""
    panel.show_component(comp())
    panel.show_part_info(PartIdentification(1, None, 0.7, "QQ99ZZ", None))
    assert "QQ99ZZ" in panel._part.text()
    assert "belirlenemedi" in panel._hint.text()


def test_unreadable_marking_explicit_note(panel):
    """FR-011: hiç okunamadı → 'okunamadı' açıkça belirtilir."""
    panel.show_component(comp())
    panel.show_part_info(PartIdentification(1, None, None, None, None))
    assert "okunamadı" in panel._hint.text()
