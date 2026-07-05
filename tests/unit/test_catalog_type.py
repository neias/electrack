"""Catalog.get_type sözleşme testleri (T012 — contracts/catalog.md T3, G2, G5)."""

from electrack.catalog.catalog import Catalog


def test_get_type_returns_turkish_display_name_and_function(catalog_db_path):
    """T3: geçerli type_code → TR display_name ve typical_function dolu."""
    catalog = Catalog(catalog_db_path)
    info = catalog.get_type("resistor")
    assert info is not None
    assert info.display_name == "Direnç"
    assert info.typical_function  # boş değil
    assert "akım" in info.typical_function.lower()


def test_get_type_all_model_classes_present(catalog_db_path):
    """Model sınıf adlarının tümü katalogda karşılık bulmalı (T017a eşleme)."""
    from electrack.config import CLASS_NAMES, MODEL_CLASS_TO_TYPE

    catalog = Catalog(catalog_db_path)
    for cls in CLASS_NAMES:
        info = catalog.get_type(MODEL_CLASS_TO_TYPE[cls])
        assert info is not None, f"Katalogda eksik tür: {cls}"
        assert info.display_name


def test_get_type_unknown_code_returns_none(catalog_db_path):
    """G5: bilinmeyen type_code → None (çağıran 'bilinmeyen' gösterir)."""
    catalog = Catalog(catalog_db_path)
    assert catalog.get_type("warp_core") is None
