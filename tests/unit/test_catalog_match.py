"""Catalog.match_part sözleşme testleri (T028 — contracts/catalog.md T1, T2, T4, G3)."""

import pytest

from electrack.catalog.catalog import Catalog


@pytest.fixture()
def catalog(catalog_db_path):
    return Catalog(catalog_db_path)


def test_t1_exact_match(catalog):
    """T1: 'LM358' → part_number='LM358', type_code='ic'."""
    match = catalog.match_part("LM358")
    assert match is not None
    assert match.part_number == "LM358"
    assert match.type_code == "ic"


def test_t2_not_in_catalog_returns_none(catalog):
    """T2: katalog dışı metin → None (yalnızca tür + ham metin gösterilir)."""
    assert catalog.match_part("XYZ-notincatalog") is None


def test_t4_prefix_pattern_matches_family(catalog):
    """T4: '1N4007' → 1N400x diyot ailesi kalıbıyla eşleşir."""
    match = catalog.match_part("1N4007")
    assert match is not None
    assert match.type_code == "diode"
    assert match.part_number == "1N4007"


def test_marking_with_noise_still_matches(catalog):
    """OCR metni ek satır/önek içerse de kalıp arar (G3 regex araması)."""
    match = catalog.match_part("ATMEGA328P-PU 1935")
    assert match is not None
    assert match.part_number == "ATmega328P"
    assert match.type_code == "ic"


def test_case_insensitive_match(catalog):
    match = catalog.match_part("lm358n")
    assert match is not None
    assert match.part_number == "LM358"


def test_empty_text_returns_none(catalog):
    assert catalog.match_part("") is None
    assert catalog.match_part("   ") is None
