"""Gerçek EasyOCR ile uçtan uca parça okuma (US2 — SC-007 yolu).

EasyOCR modelleri yerelde yoksa atlanır (indirme: python -m electrack.ocr.download_models).
İlk çağrı modeli yükler (~1-2 sn); test paketinin geri kalanı sahte arka uç kullanır.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from electrack.catalog.catalog import Catalog
from electrack.ocr.part_reader import PartReader

_MODELS_PRESENT = (
    any(Path.home().joinpath(".EasyOCR", "model").glob("*.pth"))
    if Path.home().joinpath(".EasyOCR", "model").exists()
    else False
)

pytestmark = pytest.mark.skipif(
    not _MODELS_PRESENT,
    reason="EasyOCR modelleri indirilmemiş (python -m electrack.ocr.download_models)",
)


@pytest.fixture(scope="module")
def reader():
    r = PartReader()
    assert r.is_available
    return r


def make_ic_crop(text: str) -> np.ndarray:
    crop = np.full((70, 240, 3), 25, dtype=np.uint8)
    cv2.putText(crop, text, (12, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (215, 215, 215), 2)
    return crop


def test_reads_ic_marking_and_matches_catalog(reader, catalog_db_path):
    """T1 gerçek motorla: 'LM358N' kırpımı → OCR → katalogda LM358 (SC-007)."""
    result = reader.read_marking(make_ic_crop("LM358N"))
    assert result.raw_text is not None

    match = Catalog(catalog_db_path).match_part(result.raw_text)
    assert match is not None, f"OCR '{result.raw_text}' okudu ama katalog eşleşmedi"
    assert match.part_number == "LM358"
    assert match.type_code == "ic"


def test_blank_crop_returns_null(reader):
    """T2 gerçek motorla: yazısız kırpım → null (uydurma yok, FR-011)."""
    blank = np.full((60, 160, 3), 30, dtype=np.uint8)
    assert reader.read_marking(blank).raw_text is None
