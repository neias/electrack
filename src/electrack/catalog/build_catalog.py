"""Katalog SQLite veritabanı üretici (T009, T010, T030).

Şema: contracts/catalog.md. Uygulamayla paketlenen salt-okunur `catalog.db`
bu script ile üretilir:

    python -m electrack.catalog.build_catalog [hedef.db]

Katalog, modelin tespit ettiği 6 MVP türünden fazlasını içerebilir (research.md
R3.1 notu); model dışı türler ileride sınıf kümesi genişleyince kullanılır.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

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
    description   TEXT
);
CREATE INDEX idx_part_number ON part_mapping(part_number);
"""

# (code, display_name, typical_function, visual_hints)
# İlk 6 kod, model sınıf adlarıyla birebir aynıdır (config.MODEL_CLASS_TO_TYPE).
COMPONENT_TYPES: list[tuple[str, str, str, str]] = [
    (
        "ic",
        "Entegre / IC",
        "Birden çok devre işlevini tek pakette toplayan entegre devre; mantık, "
        "kuvvetlendirme, denetim veya bellek görevleri üstlenir.",
        "Dikdörtgen siyah gövde, üstünde beyaz yazı, iki veya dört kenarda pinler",
    ),
    (
        "capacitor",
        "Kondansatör",
        "Elektrik yükü depolar; güç hattı süzme (dekuplaj), zamanlama ve sinyal "
        "kuplajı için kullanılır.",
        "Silindirik (elektrolitik) veya küçük disk/kutu gövde; elektrolitikte kutup şeridi",
    ),
    (
        "connector",
        "Konnektör / Header",
        "Kartlar, kablolar ve modüller arasında sökülebilir elektriksel bağlantı sağlar.",
        "Sıralı metal pinler veya soket yuvaları; genelde kart kenarında",
    ),
    (
        "led",
        "LED",
        "Işık yayan diyot; durum göstergesi ve aydınlatma için kullanılır, tek yönde iletir.",
        "Renkli/şeffaf mercek gövde; delikli tiplerde uzun bacak anot",
    ),
    (
        "resistor",
        "Direnç",
        "Akımı sınırlar ve gerilimi böler; devre noktaları arasında sabit direnç sağlar.",
        "Silindirik gövdede renk bantları (delikli) veya üstü kodlu siyah dikdörtgen (SMD)",
    ),
    (
        "transistor",
        "Transistör",
        "Akım/gerilim kuvvetlendirir veya anahtarlar; sinyal ve güç denetiminin temel taşı.",
        "Yarım-daire kesitli plastik gövde (TO-92) veya sekmeli güç paketi (TO-220)",
    ),
    # --- Model kapsamı dışı türler (FR-008: zamanla genişletme; şimdilik yalnızca
    #     katalog bilgisi olarak durur, tespit "bilinmeyen" der) ---
    (
        "diode",
        "Diyot",
        "Akımı tek yönde iletir; doğrultma ve koruma devrelerinde kullanılır.",
        "Küçük silindir gövdede katot bandı",
    ),
    (
        "inductor",
        "Bobin / İndüktör",
        "Manyetik alanda enerji depolar; süzgeç ve güç dönüştürücülerde kullanılır.",
        "Sarımlı bakır tel, toroid veya fıçı gövde",
    ),
    (
        "crystal",
        "Kristal / Osilatör",
        "Sabit frekansta salınım üretir; mikrodenetleyici saat kaynağıdır.",
        "Parlak metal oval/dikdörtgen kapak, üstünde frekans yazısı",
    ),
    (
        "potentiometer",
        "Potansiyometre",
        "Ayarlanabilir direnç; ses seviyesi ve kalibrasyon ayarlarında kullanılır.",
        "Döner mil veya vida ayarlı kutu gövde",
    ),
    (
        "fuse",
        "Sigorta",
        "Aşırı akımda devreyi keserek kartı korur.",
        "Cam/seramik tüp veya küçük SMD kutu",
    ),
]

# (part_number, match_pattern, type_code, description)
# match_pattern: '=' önekli TAM eşleşme, aksi halde regex (contracts/catalog.md G3).
PART_MAPPINGS: list[tuple[str, str, str, str]] = [
    ("LM358", r"^LM358", "ic", "Çift işlemsel kuvvetlendirici (op-amp), tek besleme"),
    ("LM324", r"^LM324", "ic", "Dörtlü işlemsel kuvvetlendirici (op-amp)"),
    ("NE555", r"^(NE|SA|SE)?555", "ic", "555 zamanlayıcı — osilatör/zamanlama devreleri"),
    ("ATmega328P", r"^ATMEGA328", "ic", "8-bit AVR mikrodenetleyici (Arduino Uno çekirdeği)"),
    ("STM32F103", r"^STM32F103", "ic", "32-bit ARM Cortex-M3 mikrodenetleyici"),
    ("ESP32", r"^ESP32", "ic", "Wi-Fi/BT içeren mikrodenetleyici modül çekirdeği"),
    ("7805", r"^(LM|MC|KA|L)?7805", "ic", "+5V sabit gerilim regülatörü"),
    ("3805", r"^AMS1117", "ic", "AMS1117 düşük düşümlü (LDO) gerilim regülatörü"),
    ("74HC595", r"^74HC595", "ic", "8-bit kaydırmalı yazmaç (shift register)"),
    ("ULN2003", r"^ULN2003", "ic", "7'li Darlington transistör sürücü dizisi"),
    ("MAX232", r"^MAX232", "ic", "RS-232 seviye dönüştürücü"),
    ("LM7912", r"^LM7912", "ic", "-12V sabit gerilim regülatörü"),
    ("1N4148", r"^1N4148", "diode", "Küçük sinyal anahtarlama diyodu"),
    ("1N4007", r"^1N400[1-7]", "diode", "1N400x doğrultucu diyot ailesi (50–1000V)"),
    ("1N5819", r"^1N58(1[7-9])", "diode", "Schottky diyot — düşük düşüm, hızlı"),
    ("2N2222", r"^(2N|PN)2222", "transistor", "NPN genel amaçlı transistör"),
    ("BC547", r"^BC547", "transistor", "NPN küçük sinyal transistörü"),
    ("BC557", r"^BC557", "transistor", "PNP küçük sinyal transistörü"),
    ("TIP120", r"^TIP12[012]", "transistor", "NPN Darlington güç transistörü ailesi"),
    ("IRF540", r"^IRF540", "transistor", "N-kanal güç MOSFET"),
    ("2N7000", r"^2N7000", "transistor", "N-kanal küçük sinyal MOSFET"),
]


def build_catalog(db_path: Path | str) -> Path:
    """Şemayı kurar ve tohum verileri yazar; üretilen dosya yolunu döndürür."""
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
            COMPONENT_TYPES,
        )
        conn.executemany(
            "INSERT INTO part_mapping (part_number, match_pattern, type_code, description)"
            " VALUES (?, ?, ?, ?)",
            PART_MAPPINGS,
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


if __name__ == "__main__":
    from electrack.config import CATALOG_DB_PATH

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else CATALOG_DB_PATH
    out = build_catalog(target)
    print(f"Katalog üretildi: {out}")
