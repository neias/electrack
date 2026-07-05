# Phase 1 Data Model: Canlı Kamerayla Elektronik Komponent Tanıma

**Feature**: 001-pcb-component-detection | **Date**: 2026-07-01

Bu uygulama büyük ölçüde **geçici (in-memory)** veriyle çalışır; tek kalıcı veri, uygulamayla paketlenen **salt-okunur katalog**tır. Kullanıcı içeriği (kareler, tespitler) yalnızca çalışma süresince bellekte tutulur (spec: uygulama içi geçmiş yok).

---

## 1. DetectedComponent *(runtime, geçici)*

Canlı görüntüde tespit edilen tek bir komponent. `core/component.py` içinde veri sınıfı.

| Alan | Tip | Açıklama | Kaynak/Kural |
|------|-----|----------|--------------|
| `track_id` | int | Kareler arası kararlı kimlik | Tracker atar (R4); yeni tespitte artan |
| `bbox` | (x, y, w, h) | Görüntüdeki sınırlayıcı kutu (piksel) | Detektör çıktısı; overlay bu bölgeye çizilir (FR-003) |
| `type_id` | str \| null | Komponent türü kodu (katalog `component_type.code`) | Detektör sınıfı; belirlenemezse null → "bilinmeyen" (FR-006) |
| `type_confidence` | float [0..1] | Tür tahmini güveni | Yalnızca ≥ eşik gösterilir (FR-007) |
| `part_number` | str \| null | Okunan/eşleşen spesifik parça no. | OCR+katalog; yoksa null (FR-009) |
| `part_confidence` | float [0..1] \| null | Parça-no eşleşme güveni | OCR talep-üzerine doldurur |
| `raw_marking_text` | str \| null | Komponent üstünden okunan ham metin | OCR çıktısı; katalogda eşleşmese de gösterilebilir (FR-011) |
| `state` | enum | `tracked` \| `unknown` \| `low_confidence` | Aşağıdaki durum geçişleri |

**Doğrulama / kurallar**:
- `type_confidence < eşik` → komponent gösterilmez (FR-007) veya `low_confidence` durumunda düşük vurguyla (Edge: kısmen görünen).
- Detektör bir nesneyi komponent olarak bulup `type_id` üretemezse → `state = unknown`, etiket "Bilinmeyen komponent" (FR-006).
- `part_number` yalnızca `raw_marking_text` katalogda eşleştiğinde dolar; eşleşmezse `part_number = null`, `raw_marking_text` korunur.

**Durum geçişleri**:
```
(yeni tespit) → tracked            [type_confidence ≥ eşik ve type_id var]
(yeni tespit) → unknown            [komponent var ama type_id yok]
tracked ↔ low_confidence           [güven eşik civarında dalgalanır]
(herhangi) → (silinir)             [N ardışık karede eşleşmezse tracker düşürür]
```

---

## 2. RecognitionFrame / Session *(runtime, geçici)*

Belirli bir andaki kare ve tespit listesi. `core/session.py`. Kalıcı değildir; yalnızca dışa aktarımda raster'a dönüşür.

| Alan | Tip | Açıklama |
|------|-----|----------|
| `image` | ndarray (BGR) | O anki kamera karesi |
| `components` | List[DetectedComponent] | Karede aktif komponentler |
| `frame_quality` | FrameQuality | Işık/mesafe/hareket sezgileri (R8) |
| `is_frozen` | bool | Kullanıcı dondurdu mu (US3) |
| `capacity_exceeded` | bool | ~50 üstü → zarif bozulma bayrağı (FR-015, SC-002) |

**Kural**: `capacity_exceeded = True` iken UI, tümünü gösteremediğini belli eder (FR-015) — sessizce atlamaz.

---

## 3. FrameQuality *(runtime, geçici)*

Zorlayıcı koşul sezgileri (R8, FR-014).

| Alan | Tip | Açıklama |
|------|-----|----------|
| `brightness` | float | Ortalama parlaklık; düşük/yüksek → ışık uyarısı |
| `contrast` | float | Kontrast ölçüsü |
| `motion_blur` | float | Kareler arası hareket tahmini |
| `distance_hint` | enum | `too_far` \| `too_close` \| `ok` (kutu boyut/sayı sezgisi) |
| `advisories` | List[str] | UI'da gösterilecek engellemeyen ipuçları |

---

## 4. ComponentType *(kalıcı, salt-okunur katalog)*

Uygulamayla paketlenen SQLite'ta `component_type` tablosu. Tanınabilen türler ve bilgi (FR-008, FR-010, FR-017).

| Alan | Tip | Açıklama |
|------|-----|----------|
| `code` | TEXT PK | Tür kodu (ör. `resistor`, `ic`, `led`, `capacitor_elec`) |
| `display_name` | TEXT | Kullanıcıya gösterilen ad (ör. "Direnç") — TR |
| `typical_function` | TEXT | Tipik işlev açıklaması (FR-010) |
| `visual_hints` | TEXT | Görsel ayırt edici ipuçları (bilgi amaçlı) |

---

## 5. PartMapping *(kalıcı, salt-okunur katalog)*

`part_mapping` tablosu; okunan metni parça no. + türe bağlar (R6, FR-009).

| Alan | Tip | Açıklama |
|------|-----|----------|
| `id` | INTEGER PK | |
| `part_number` | TEXT | Kanonik parça no. (ör. `LM358`) |
| `match_pattern` | TEXT | Tam metin veya regex/prefix kalıbı (ör. `^LM358`) |
| `type_code` | TEXT FK→component_type.code | İlgili tür |
| `description` | TEXT | Parçaya özgü kısa açıklama (opsiyonel) |

**İlişkiler**:
```
component_type (1) ──< part_mapping (N)      [type_code FK]
DetectedComponent.type_id ─── component_type.code   [runtime lookup]
DetectedComponent.part_number ─── part_mapping.part_number [runtime lookup]
```

**Sorgu kuralı** (catalog.py): OCR `raw_marking_text` → önce `part_mapping` tam eşleşme → yoksa `match_pattern` regex/prefix → eşleşme varsa `part_number` + `type_code` + `description` döner; yoksa yalnızca detektör `type_id`'sine ait `component_type` bilgisi döner.

---

## Kalıcılık özeti

| Varlık | Kalıcılık | Not |
|--------|-----------|-----|
| DetectedComponent | Geçici (bellek) | Kare ile yaşar/ölür |
| RecognitionFrame / Session | Geçici (bellek) | Yalnızca dışa aktarımda raster'a döner |
| FrameQuality | Geçici (bellek) | — |
| ComponentType | Kalıcı, salt-okunur | Paketlenmiş SQLite |
| PartMapping | Kalıcı, salt-okunur | Paketlenmiş SQLite |

Kullanıcı görüntüleri/tespitleri **diske yazılmaz** (dışa aktarım hariç, o da kullanıcının seçtiği konuma tek seferlik). Bu, gizlilik/çevrimdışı kararıyla (Q1, FR-016) tutarlıdır.
