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


def test_pinout_rendered_for_identified_part(panel, catalog_db_path):
    """Tanımlı parça: bacaklar ve işlevleri panelde gösterilir."""
    from electrack.catalog.catalog import Catalog

    match = Catalog(catalog_db_path).match_part("TDA7056AT")
    panel.show_component(comp())
    panel.show_part_info(
        PartIdentification(1, match.part_number, 0.9, "TDA7056AT", match.description, match.pinout)
    )
    text = panel._pinout.text()
    assert "Bacaklar" in text
    assert "OUT+" in text and "VC" in text
    assert "SO20" in text


def test_pinout_from_catalog_on_reselect(panel):
    """Daha önce tanınmış komponente yeniden tıklanınca pinout katalogdan gelir."""
    panel.show_component(comp_with_part("NE555"))
    text = panel._pinout.text()
    assert "TRIG" in text and "DIP-8" in text


def comp_with_part(part_number):
    c = comp()
    c.part_number = part_number
    return c


def test_missing_part_button_flow(qtbot, catalog_db_path, tmp_path):
    """Eşleşmeyen okuma → düğme görünür → tıkla → dosyaya yazılır → tekrar 'zaten listede'."""
    from electrack.catalog.catalog import Catalog
    from electrack.ui.detail_panel import DetailPanel

    out = tmp_path / "eksik.txt"
    panel = DetailPanel(Catalog(catalog_db_path), missing_parts_path=out)
    qtbot.addWidget(panel)

    # Eşleşen parçada düğme görünmez
    panel.show_part_info(PartIdentification(1, "LM358", 0.9, "LM358N", "op-amp"))
    assert panel._missing_button.isHidden()

    # Eşleşmeyen okuma → düğme görünür
    panel.show_part_info(PartIdentification(1, None, 0.8, "GL124 QK1-6959", None))
    assert not panel._missing_button.isHidden()

    panel._missing_button.click()
    assert out.read_text(encoding="utf-8") == "GL124 QK1-6959\n"
    assert "eklendi" in panel._missing_button.text()

    # Aynı okumayı ikinci kez ekleme → dosya değişmez
    panel.show_part_info(PartIdentification(2, None, 0.8, "GL124 QK1-6959", None))
    panel._missing_button.click()
    assert out.read_text(encoding="utf-8") == "GL124 QK1-6959\n"
    assert "Zaten" in panel._missing_button.text()


def test_manual_edit_prefilled_and_emits(qtbot, panel):
    """Elle düzeltme alanı okunan metinle ön-dolar; Ara → sinyal yayınlanır."""
    panel.show_part_info(PartIdentification(1, None, 0.6, "5 65931", None))
    assert not panel._manual_row.isHidden()
    assert panel._manual_edit.text() == "5 65931"

    panel._manual_edit.setText("TDA7056AT")
    with qtbot.waitSignal(panel.manual_marking_entered, timeout=1000) as sig:
        panel._manual_button.click()
    assert sig.args[0] == "TDA7056AT"


def test_manual_edit_empty_does_not_emit(qtbot, panel):
    panel.show_part_info(PartIdentification(1, None, None, None, None))
    panel._manual_edit.setText("   ")
    emitted = []
    panel.manual_marking_entered.connect(emitted.append)
    panel._manual_button.click()
    assert emitted == []


def test_missing_button_hidden_when_nothing_read(qtbot, catalog_db_path, tmp_path):
    """Hiç okunamadıysa eklenecek metin yok → düğme gizli kalır."""
    from electrack.catalog.catalog import Catalog
    from electrack.ui.detail_panel import DetailPanel

    panel = DetailPanel(Catalog(catalog_db_path), missing_parts_path=tmp_path / "e.txt")
    qtbot.addWidget(panel)
    panel.show_part_info(PartIdentification(1, None, None, None, None))
    assert panel._missing_button.isHidden()
