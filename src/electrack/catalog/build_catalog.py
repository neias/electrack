"""Katalog SQLite veritabanı üretici (T009, T010, T030).

Şema: contracts/catalog.md. Uygulamayla paketlenen salt-okunur `catalog.db`
bu script ile üretilir:

    python -m electrack.catalog.build_catalog [hedef.db]

Tohum verisi `seeds/` altındaki JSON dosyalarından okunur:
- `component_types.json` — tür bilgileri (ilk 6 kod model sınıflarıyla birebir)
- `parts_curated.json`   — elle derlenen parçalar (TR açıklama + doğrulanmış pinout)
- `parts_kicad.json`     — KiCad sembol kütüphanesinden üretilen toplu veri
                           (tools/import_kicad.py; elle DÜZENLENMEZ, yeniden üretilir)

Aynı part_number iki dosyada varsa **curated kazanır**. Tüm kayıtlar yazılmadan
önce doğrulanır: regex derlenir, type_code bilinen türlerden olmalı, pinout
şemaya uymalı — bozuk seed veritabanına giremez.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

SEEDS_DIR = Path(__file__).parent / "seeds"

SCHEMA = """
CREATE TABLE component_type (
    code             TEXT PRIMARY KEY,
    display_name     TEXT NOT NULL,
    typical_function TEXT NOT NULL,
    visual_hints     TEXT
);

CREATE TABLE part_mapping (
    id            INTEGER PRIMARY KEY,
    part_number   TEXT NOT NULL,
    match_pattern TEXT NOT NULL,
    type_code     TEXT NOT NULL REFERENCES component_type(code),
    description   TEXT,
    pinout        TEXT  -- JSON: [{"package": str, "pins": [[pin, ad, işlev], ...]}, ...]
);
CREATE INDEX idx_part_number ON part_mapping(part_number);
"""


class SeedError(ValueError):
    """Tohum verisi doğrulama hatası — bozuk kayıt veritabanına giremez."""


def load_component_types(seeds_dir: Path = SEEDS_DIR) -> list[dict]:
    with open(seeds_dir / "component_types.json", encoding="utf-8") as f:
        types = json.load(f)
    for t in types:
        if not t.get("code") or not t.get("display_name") or not t.get("typical_function"):
            raise SeedError(f"Eksik tür alanı: {t}")
    return types


def load_parts(seeds_dir: Path = SEEDS_DIR) -> list[dict]:
    """Curated + kicad parçalarını yükle; part_number çakışmasında curated kazanır."""
    curated = _load_part_file(seeds_dir / "parts_curated.json")
    kicad_path = seeds_dir / "parts_kicad.json"
    kicad = _load_part_file(kicad_path) if kicad_path.exists() else []
    seen = {p["part_number"].upper() for p in curated}
    merged = curated + [p for p in kicad if p["part_number"].upper() not in seen]
    return merged


def _load_part_file(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        parts = json.load(f)
    for p in parts:
        _validate_part(p, path.name)
    return parts


def _validate_part(p: dict, source: str) -> None:
    pn = p.get("part_number")
    if not pn or not p.get("match_pattern") or not p.get("type_code"):
        raise SeedError(f"{source}: eksik alan (part_number/match_pattern/type_code): {p}")
    try:
        re.compile(p["match_pattern"], re.IGNORECASE)
    except re.error as e:
        raise SeedError(f"{source}: {pn} match_pattern derlenemedi: {e}") from e
    for variant in p.get("pinout") or []:
        if not variant.get("package") or not isinstance(variant.get("pins"), list):
            raise SeedError(f"{source}: {pn} pinout varyantı bozuk: {variant}")
        for pin in variant["pins"]:
            if len(pin) != 3 or not all(isinstance(x, str) for x in pin):
                raise SeedError(f"{source}: {pn} pin kaydı [pin, ad, işlev] olmalı: {pin}")


def build_catalog(db_path: Path | str, seeds_dir: Path = SEEDS_DIR) -> Path:
    """Seed dosyalarını doğrulayıp veritabanını üretir; dosya yolunu döndürür."""
    types = load_component_types(seeds_dir)
    parts = load_parts(seeds_dir)
    type_codes = {t["code"] for t in types}
    for p in parts:
        if p["type_code"] not in type_codes:
            raise SeedError(f"{p['part_number']}: bilinmeyen type_code '{p['type_code']}'")

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO component_type (code, display_name, typical_function, visual_hints)"
            " VALUES (?, ?, ?, ?)",
            [
                (t["code"], t["display_name"], t["typical_function"], t.get("visual_hints"))
                for t in types
            ],
        )
        conn.executemany(
            "INSERT INTO part_mapping (part_number, match_pattern, type_code, description, pinout)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                (
                    p["part_number"],
                    p["match_pattern"],
                    p["type_code"],
                    p.get("description"),
                    json.dumps(p["pinout"], ensure_ascii=False) if p.get("pinout") else None,
                )
                for p in parts
            ],
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


if __name__ == "__main__":
    from electrack.config import CATALOG_DB_PATH

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else CATALOG_DB_PATH
    out = build_catalog(target)
    n = sqlite3.connect(out).execute("SELECT COUNT(*) FROM part_mapping").fetchone()[0]
    print(f"Katalog üretildi: {out} ({n} parça)")
