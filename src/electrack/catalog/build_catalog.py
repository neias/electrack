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
# match_pattern: regex; hem tam metinde hem tek tek token'larda aranır
# (contracts/catalog.md G3). Kapsam: hobici/servis tezgahında en sık görülen
# parça aileleri. Katalog kapsamlı bir veritabanı DEĞİLDİR (research.md R6);
# eşleşmeyen parça için tür + ham metin gösterilir.
PART_MAPPINGS: list[tuple[str, str, str, str]] = [
    # --- İşlemsel kuvvetlendiriciler / karşılaştırıcılar ---
    ("LM358", r"^LM358", "ic", "Çift işlemsel kuvvetlendirici (op-amp), tek besleme"),
    ("LM324", r"^LM324", "ic", "Dörtlü işlemsel kuvvetlendirici (op-amp)"),
    ("LM741", r"^(LM|UA)?741", "ic", "Tek işlemsel kuvvetlendirici (klasik op-amp)"),
    ("TL071", r"^TL071", "ic", "Düşük gürültülü JFET girişli op-amp (tekli)"),
    ("TL072", r"^TL072", "ic", "Düşük gürültülü JFET girişli op-amp (çiftli)"),
    ("TL074", r"^TL074", "ic", "Düşük gürültülü JFET girişli op-amp (dörtlü)"),
    ("TL081", r"^TL08[124]", "ic", "JFET girişli op-amp ailesi (TL081/2/4)"),
    ("NE5532", r"^NE5532", "ic", "Düşük gürültülü ses op-amp'ı (çiftli)"),
    ("LM393", r"^LM393", "ic", "Çift gerilim karşılaştırıcı (comparator)"),
    ("LM339", r"^LM339", "ic", "Dörtlü gerilim karşılaştırıcı"),
    ("LM311", r"^LM311", "ic", "Tek gerilim karşılaştırıcı"),
    ("TL431", r"^TL431", "ic", "Programlanabilir şönt gerilim referansı"),
    # --- Zamanlayıcı / lojik ---
    ("NE555", r"^(NE|SA|SE)?555(?![0-9])", "ic", "555 zamanlayıcı — osilatör/zamanlama devreleri"),
    ("NE556", r"^(NE|SA)?556(?![0-9])", "ic", "Çift 555 zamanlayıcı"),
    ("CD4017", r"^(CD|HEF|HCF)?4017", "ic", "CMOS onlu sayıcı/dağıtıcı (dekad sayıcı)"),
    ("CD4011", r"^(CD|HEF|HCF)?4011", "ic", "CMOS dörtlü NAND kapısı"),
    ("CD4066", r"^(CD|HEF|HCF)?4066", "ic", "CMOS dörtlü analog anahtar"),
    ("CD4051", r"^(CD|HEF|HCF)?4051", "ic", "CMOS 8 kanallı analog çoklayıcı"),
    ("74HC00", r"^74(HC|HCT|LS)?00(?![0-9])", "ic", "Dörtlü NAND kapısı (74xx lojik)"),
    ("74HC04", r"^74(HC|HCT|LS)?04(?![0-9])", "ic", "Altılı evirici (74xx lojik)"),
    ("74HC14", r"^74(HC|HCT|LS)?14(?![0-9])", "ic", "Altılı Schmitt tetiklemeli evirici"),
    ("74HC08", r"^74(HC|HCT|LS)?08(?![0-9])", "ic", "Dörtlü AND kapısı"),
    ("74HC74", r"^74(HC|HCT|LS)?74(?![0-9])", "ic", "Çift D flip-flop"),
    ("74HC138", r"^74(HC|HCT|LS)?138", "ic", "3'ten 8'e satır çözücü (decoder)"),
    ("74HC164", r"^74(HC|HCT|LS)?164", "ic", "8-bit seri-giriş kaydırmalı yazmaç"),
    ("74HC245", r"^74(HC|HCT|LS)?245", "ic", "8-bit çift yönlü veriyolu sürücüsü"),
    ("74HC373", r"^74(HC|HCT|LS)?373", "ic", "8-bit şeffaf mandal (latch)"),
    ("74HC595", r"^74(HC|HCT|LS)?595", "ic", "8-bit kaydırmalı yazmaç (shift register)"),
    # --- Mikrodenetleyiciler / arayüz ---
    ("ATmega328P", r"^ATMEGA328", "ic", "8-bit AVR mikrodenetleyici (Arduino Uno çekirdeği)"),
    ("ATmega2560", r"^ATMEGA2560", "ic", "8-bit AVR mikrodenetleyici (Arduino Mega)"),
    ("ATmega32U4", r"^ATMEGA32U4", "ic", "USB'li 8-bit AVR (Arduino Leonardo/Micro)"),
    ("ATtiny85", r"^ATTINY85", "ic", "Küçük 8-bit AVR mikrodenetleyici"),
    ("ESP32", r"^ESP32", "ic", "Wi-Fi/BT içeren mikrodenetleyici (Espressif)"),
    ("ESP8266", r"^ESP8266", "ic", "Wi-Fi mikrodenetleyicisi (Espressif)"),
    ("STM32F103", r"^STM32F103", "ic", "32-bit ARM Cortex-M3 mikrodenetleyici (Blue Pill)"),
    ("STM32F4", r"^STM32F4", "ic", "32-bit ARM Cortex-M4 mikrodenetleyici ailesi"),
    ("STM32", r"^STM32", "ic", "32-bit ARM Cortex-M mikrodenetleyici (STM32 ailesi)"),
    ("PIC16F877A", r"^PIC16F877", "ic", "8-bit PIC mikrodenetleyici"),
    ("PIC16F628A", r"^PIC16F628", "ic", "8-bit PIC mikrodenetleyici"),
    ("RP2040", r"^RP2040", "ic", "Çift çekirdek ARM M0+ (Raspberry Pi Pico)"),
    ("CH340", r"^CH340", "ic", "USB–seri (UART) dönüştürücü"),
    ("CP2102", r"^CP210[24]", "ic", "USB–seri (UART) dönüştürücü (Silicon Labs)"),
    ("FT232RL", r"^FT232", "ic", "USB–seri (UART) dönüştürücü (FTDI)"),
    ("PL2303", r"^PL2303", "ic", "USB–seri (UART) dönüştürücü (Prolific)"),
    # --- Gerilim regülatörleri / güç ---
    ("7805", r"^(LM|MC|KA|L|UA)?7805", "ic", "+5V sabit gerilim regülatörü"),
    ("7806", r"^(LM|MC|KA|L|UA)?7806", "ic", "+6V sabit gerilim regülatörü"),
    ("7808", r"^(LM|MC|KA|L|UA)?7808", "ic", "+8V sabit gerilim regülatörü"),
    ("7809", r"^(LM|MC|KA|L|UA)?7809", "ic", "+9V sabit gerilim regülatörü"),
    ("7812", r"^(LM|MC|KA|L|UA)?7812", "ic", "+12V sabit gerilim regülatörü"),
    ("7815", r"^(LM|MC|KA|L|UA)?7815", "ic", "+15V sabit gerilim regülatörü"),
    ("7905", r"^(LM|MC|KA|L)?7905", "ic", "-5V sabit gerilim regülatörü"),
    ("7912", r"^(LM|MC|KA|L)?7912", "ic", "-12V sabit gerilim regülatörü"),
    ("AMS1117", r"^AMS1117", "ic", "Düşük düşümlü (LDO) gerilim regülatörü"),
    ("LM1117", r"^(LM|LD)1117", "ic", "Düşük düşümlü (LDO) gerilim regülatörü"),
    ("LM317", r"^LM317", "ic", "Ayarlanabilir pozitif gerilim regülatörü"),
    ("LM337", r"^LM337", "ic", "Ayarlanabilir negatif gerilim regülatörü"),
    ("LM2596", r"^LM2596", "ic", "Düşürücü (buck) anahtarlamalı regülatör"),
    ("MC34063", r"^MC34063", "ic", "Anahtarlamalı regülatör denetleyicisi"),
    ("MP1584", r"^MP1584", "ic", "Yüksek frekanslı düşürücü (buck) dönüştürücü"),
    ("XL4015", r"^XL4015", "ic", "5A düşürücü (buck) DC-DC dönüştürücü"),
    # --- Ses entegre devreleri ---
    ("TDA7056A", r"^TDA7056", "ic", "3W mono ses kuvvetlendiricisi (BTL çıkış)"),
    ("TDA2003", r"^TDA2003", "ic", "10W mono ses kuvvetlendiricisi"),
    ("TDA2005", r"^TDA2005", "ic", "20W stereo/köprü ses kuvvetlendiricisi"),
    ("TDA2030", r"^TDA2030", "ic", "14W hi-fi ses kuvvetlendiricisi"),
    ("TDA2050", r"^TDA2050", "ic", "32W hi-fi ses kuvvetlendiricisi"),
    ("TDA7294", r"^TDA7294", "ic", "100W DMOS ses kuvvetlendiricisi"),
    ("TDA7297", r"^TDA7297", "ic", "2×15W stereo ses kuvvetlendiricisi"),
    ("LM386", r"^LM386", "ic", "Düşük güçlü ses kuvvetlendiricisi"),
    ("PAM8403", r"^PAM8403", "ic", "2×3W D-sınıfı stereo ses kuvvetlendiricisi"),
    ("TPA3110", r"^TPA3110", "ic", "2×15W D-sınıfı ses kuvvetlendiricisi"),
    ("PCM5102", r"^PCM5102", "ic", "Stereo DAC (I2S ses çıkışı)"),
    # --- Sürücüler / motor ---
    ("L293D", r"^L293", "ic", "Dört yarım-köprü motor sürücüsü"),
    ("L298N", r"^L298", "ic", "Çift tam-köprü (H-bridge) motor sürücüsü"),
    ("ULN2003", r"^ULN2003", "ic", "7'li Darlington transistör sürücü dizisi"),
    ("ULN2803", r"^ULN2803", "ic", "8'li Darlington transistör sürücü dizisi"),
    ("A4988", r"^A4988", "ic", "Step motor sürücüsü (mikro-adımlı)"),
    ("DRV8825", r"^DRV8825", "ic", "Step motor sürücüsü (mikro-adımlı)"),
    ("TB6612FNG", r"^TB6612", "ic", "Çift DC motor sürücüsü"),
    # --- Bellek ---
    ("24C32", r"^(AT|M)?24(LC|C|AA)\d{2,3}", "ic", "I2C seri EEPROM (24Cxx ailesi)"),
    ("W25Q64", r"^(W)?25Q\d{2,3}", "ic", "SPI NOR flash bellek (25Qxx ailesi)"),
    ("93C46", r"^93(LC|C)46", "ic", "Microwire seri EEPROM"),
    # --- Arayüz / RTC / sensör ---
    ("MAX232", r"^MAX232", "ic", "RS-232 seviye dönüştürücü"),
    ("MAX485", r"^MAX485", "ic", "RS-485 alıcı-verici"),
    ("MAX7219", r"^MAX7219", "ic", "8 haneli LED gösterge / 8×8 matris sürücüsü"),
    ("DS1307", r"^DS1307", "ic", "I2C gerçek zaman saati (RTC)"),
    ("DS3231", r"^DS3231", "ic", "Sıcaklık dengelemeli hassas RTC"),
    ("DS18B20", r"^DS18B20", "ic", "1-Wire dijital sıcaklık sensörü"),
    ("PCF8574", r"^PCF8574", "ic", "I2C 8-bit port genişletici"),
    ("PCF8563", r"^PCF8563", "ic", "I2C gerçek zaman saati (RTC)"),
    ("MCP2515", r"^MCP2515", "ic", "CAN veriyolu denetleyicisi"),
    ("MCP3008", r"^MCP3008", "ic", "8 kanallı 10-bit SPI ADC"),
    ("ADS1115", r"^ADS1115", "ic", "4 kanallı 16-bit I2C ADC"),
    ("LM35", r"^LM35(?![0-9])", "ic", "Analog sıcaklık sensörü (°C başına 10mV)"),
    ("MPU6050", r"^MPU.?6050", "ic", "6 eksenli ivmeölçer + jiroskop (I2C)"),
    ("BME280", r"^BM[EP]280", "ic", "Basınç/sıcaklık/nem sensörü (I2C/SPI)"),
    ("WS2812", r"^WS2812", "led", "Adreslenebilir RGB LED (NeoPixel)"),
    ("TM1637", r"^TM1637", "ic", "4 haneli 7-segment gösterge sürücüsü"),
    # --- Optokuplörler ---
    ("PC817", r"^PC817", "ic", "Tek kanal optokuplör (transistör çıkışlı)"),
    ("4N35", r"^4N3[567]", "ic", "Optokuplör (transistör çıkışlı)"),
    ("6N137", r"^6N137", "ic", "Yüksek hızlı optokuplör (lojik çıkışlı)"),
    ("MOC3021", r"^MOC30[24]1", "ic", "Triyak sürücü optokuplör"),
    # --- Diyotlar ---
    ("1N4148", r"^1N4148", "diode", "Küçük sinyal anahtarlama diyodu"),
    ("1N4007", r"^1N400[1-7]", "diode", "1N400x doğrultucu diyot ailesi (50–1000V)"),
    ("1N5399", r"^1N539[0-9]", "diode", "1.5A doğrultucu diyot ailesi"),
    ("1N5408", r"^1N540[0-8]", "diode", "3A doğrultucu diyot ailesi"),
    ("1N5819", r"^1N58(1[7-9])", "diode", "1A Schottky diyot — düşük düşüm, hızlı"),
    ("UF4007", r"^UF400[1-7]", "diode", "Hızlı toparlanmalı doğrultucu diyot"),
    ("M7", r"^M7(?![0-9A-Z])", "diode", "SMD 1A doğrultucu diyot (1N4007 eşleniği)"),
    ("SS14", r"^SS1[46]", "diode", "SMD 1A Schottky diyot"),
    ("SS34", r"^SS3[46]", "diode", "SMD 3A Schottky diyot"),
    ("BAT54", r"^BAT54", "diode", "SMD Schottky küçük sinyal diyodu"),
    ("BAT85", r"^BAT85", "diode", "Schottky küçük sinyal diyodu"),
    ("BZX55", r"^BZX(55|79|84)", "diode", "Zener diyot ailesi (gerilim referansı)"),
    # --- Transistörler / MOSFET'ler ---
    ("2N2222", r"^(2N|PN)2222", "transistor", "NPN genel amaçlı transistör"),
    ("2N3904", r"^(2N|MMBT)3904", "transistor", "NPN küçük sinyal transistörü"),
    ("2N3906", r"^(2N|MMBT)3906", "transistor", "PNP küçük sinyal transistörü"),
    ("BC547", r"^BC54[678]", "transistor", "NPN küçük sinyal transistör ailesi (BC546-548)"),
    ("BC557", r"^BC55[678]", "transistor", "PNP küçük sinyal transistör ailesi (BC556-558)"),
    ("BC337", r"^BC337", "transistor", "NPN küçük sinyal transistörü (800mA)"),
    ("BC327", r"^BC327", "transistor", "PNP küçük sinyal transistörü (800mA)"),
    ("BD139", r"^BD139", "transistor", "NPN orta güç transistörü"),
    ("BD140", r"^BD140", "transistor", "PNP orta güç transistörü"),
    ("TIP31", r"^TIP31", "transistor", "NPN güç transistörü"),
    ("TIP32", r"^TIP32", "transistor", "PNP güç transistörü"),
    ("TIP41", r"^TIP41", "transistor", "NPN güç transistörü (6A)"),
    ("TIP42", r"^TIP42", "transistor", "PNP güç transistörü (6A)"),
    ("TIP120", r"^TIP12[012]", "transistor", "NPN Darlington güç transistörü ailesi"),
    ("TIP122", r"^TIP122", "transistor", "NPN Darlington güç transistörü"),
    ("S8050", r"^S8050", "transistor", "NPN küçük sinyal transistörü (SMD yaygın)"),
    ("S8550", r"^S8550", "transistor", "PNP küçük sinyal transistörü (SMD yaygın)"),
    ("2N7000", r"^2N7000", "transistor", "N-kanal küçük sinyal MOSFET"),
    ("IRF540", r"^IRF540", "transistor", "N-kanal güç MOSFET (33A)"),
    ("IRF640", r"^IRF640", "transistor", "N-kanal güç MOSFET (18A)"),
    ("IRF3205", r"^IRF3205", "transistor", "N-kanal güç MOSFET (110A, düşük RDS)"),
    ("IRF9540", r"^IRF9540", "transistor", "P-kanal güç MOSFET"),
    ("IRFZ44N", r"^IRFZ44", "transistor", "N-kanal güç MOSFET (49A)"),
    ("AO3400", r"^AO3400", "transistor", "N-kanal SMD MOSFET (SOT-23)"),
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
