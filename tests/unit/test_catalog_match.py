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


def test_ocr_confusion_5_vs_s(catalog):
    """OCR 'LM358N' → 'LM3S8N' okur; kanonik eşleştirme yakalar (R6)."""
    match = catalog.match_part("LM3S8N")
    assert match is not None
    assert match.part_number == "LM358"


def test_ocr_confusion_multiple_chars(catalog):
    """Birden çok karışma: 'NE5S5' (5↔S) → NE555."""
    match = catalog.match_part("NE5S5")
    assert match is not None
    assert match.part_number == "NE555"


def test_ocr_confusion_o_vs_zero(catalog):
    """'2N7OOO' (O↔0) → 2N7000."""
    match = catalog.match_part("2N7OOO")
    assert match is not None
    assert match.part_number == "2N7000"


def test_tda7056_with_ocr_confusion(catalog):
    """Gerçek vaka: OCR 'TDA7O56AT' okur (O↔0) → TDA7056A eşleşmeli."""
    match = catalog.match_part("TDA7O56AT 6613820 D4")
    assert match is not None
    assert match.part_number == "TDA7056A"
    assert match.type_code == "ic"
    assert "ses" in match.description.lower()


def test_part_name_in_middle_of_text(catalog):
    """Parça adı OCR metninin ortasında: token bazlı arama bulmalı."""
    match = catalog.match_part("PHILIPS TDA7056AT HSH9906")
    assert match is not None
    assert match.part_number == "TDA7056A"


def test_marking_with_suffix_letters(catalog):
    """'NE555N', '74HC00D' gibi sonek harfli işaretlemeler eşleşir."""
    assert catalog.match_part("NE555N").part_number == "NE555"
    assert catalog.match_part("74HC00D").part_number == "74HC00"


def test_no_false_positive_on_random_numbers(catalog):
    """Rastgele sayı blokları parçaya eşleşmemeli (yanlış-pozitif koruması)."""
    assert catalog.match_part("2335Y28751 128") is None
    assert catalog.match_part("QK16989 02") is None
