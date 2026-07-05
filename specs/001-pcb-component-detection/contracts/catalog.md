# Contract: Catalog (Gömülü Yerel Katalog)

**Module**: `src/electrack/catalog/catalog.py` + `catalog/data/catalog.db` | **Feature**: 001-pcb-component-detection

Komponent türü ve parça-no bilgisini uygulamayla paketlenen salt-okunur SQLite'tan sağlayan sözleşme (R6, FR-017).

## SQLite Şeması

```sql
CREATE TABLE component_type (
    code            TEXT PRIMARY KEY,   -- ör. 'resistor', 'ic'
    display_name    TEXT NOT NULL,      -- ör. 'Direnç'
    typical_function TEXT NOT NULL,     -- FR-010
    visual_hints    TEXT
);

CREATE TABLE part_mapping (
    id            INTEGER PRIMARY KEY,
    part_number   TEXT NOT NULL,        -- kanonik, ör. 'LM358'
    match_pattern TEXT NOT NULL,        -- tam metin veya regex/prefix
    type_code     TEXT NOT NULL REFERENCES component_type(code),
    description   TEXT,
    pinout        TEXT  -- JSON: [{"package": str, "pins": [[pin, ad, işlev], ...]}, ...]; NULL = derlenmedi
);
CREATE INDEX idx_part_number ON part_mapping(part_number);
```

> **Pinout notu**: `pinout` yalnızca veri sayfasından doğrulanmış parçalar için doldurulur; `PartMatch.pinout` boş tuple dönebilir (yanlış pinout göstermektense göstermemek tercih edilir). Eşleştirme, tam metnin yanı sıra boşlukla ayrılmış her token'ın başında da denenir ve OCR karışma haritasıyla (S↔5, O↔0, I↔1, B↔8, Z↔2, G↔6) kanonik ikinci bir tur yapılır.

## Arayüz

```
class Catalog:
    def __init__(self, db_path: str): ...            # salt-okunur açar
    def get_type(self, type_code: str) -> ComponentTypeInfo | None: ...
    def match_part(self, raw_text: str) -> PartMatch | None: ...
```

### Sözleşme garantileri

- **G1**: Salt-okunur; katalog çalışma zamanında değiştirilmez.
- **G2**: `get_type(code)` → türe ait `display_name` + `typical_function` (+ hints) veya None.
- **G3**: `match_part(raw_text)` eşleştirme sırası: (1) `part_number`/`match_pattern` tam eşleşme → (2) `match_pattern` regex/prefix eşleşme → ilk eşleşen `PartMatch(part_number, type_code, description)`; hiçbiri yoksa **None** (FR-009 — parça no. belirlenemedi).
- **G4**: Ağ erişimi yok (FR-016); tüm sorgular yerel dosyadan.
- **G5**: Bilinmeyen `type_code` → `get_type` None döner (çağıran "bilinmeyen" gösterir).

## Test kabulleri

- **T1**: Given `raw_text='LM358'`, When `match_part`, Then `part_number='LM358'`, `type_code='ic'`.
- **T2**: Given `raw_text='XYZ-notincatalog'`, When `match_part`, Then None (FR-009 — yalnızca tür + ham metin gösterilecek).
- **T3**: Given geçerli `type_code='resistor'`, When `get_type`, Then TR `display_name` ve `typical_function` dolu.
- **T4**: Given prefix kalıbı `^1N400` ve `raw_text='1N4007'`, When `match_part`, Then diyot ailesi eşleşir.
