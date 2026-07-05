"""Ortak pytest fixture'ları — sabit/sentetik görüntüler ve katalog.

Gerçek kamera veya ağ gerektirmez (FR-016); UI testleri offscreen Qt ile çalışır.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

# UI testleri için başsız (headless) Qt
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture()
def blank_frame() -> np.ndarray:
    """Boş yüzey: tekdüze gri kare (SC-004 — hayali işaret çizilmemeli)."""
    return np.full((480, 640, 3), 128, dtype=np.uint8)


@pytest.fixture()
def dark_frame() -> np.ndarray:
    """Düşük parlaklık karesi (FR-014 — ışık uyarısı tetiklemeli)."""
    return np.full((480, 640, 3), 12, dtype=np.uint8)


@pytest.fixture()
def synthetic_board_frame() -> np.ndarray:
    """Sentetik 'kart' görüntüsü: yeşil zemin üzerine komponent benzeri kutular.

    Gerçek model doğruluğu ölçmez (T017c gerçek fixture kartlarıyla yapılır);
    boru hattının uçtan uca akışını test etmek içindir.
    """
    import cv2

    frame = np.full((480, 640, 3), (40, 90, 30), dtype=np.uint8)  # BGR koyu yeşil
    cv2.rectangle(frame, (100, 100), (180, 140), (20, 20, 20), -1)  # IC benzeri
    cv2.putText(frame, "LM358", (105, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
    cv2.circle(frame, (300, 200), 12, (0, 0, 200), -1)  # LED benzeri
    cv2.rectangle(frame, (400, 300), (420, 360), (150, 150, 160), -1)  # kondansatör benzeri
    return frame


@pytest.fixture(scope="session")
def catalog_db_path(tmp_path_factory) -> Path:
    """Testler için taze üretilmiş katalog veritabanı (build_catalog ile)."""
    from electrack.catalog.build_catalog import build_catalog

    db_path = tmp_path_factory.mktemp("catalog") / "catalog.db"
    build_catalog(db_path)
    return db_path
