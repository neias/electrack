---
description: "Task list for Canlı Kamerayla Elektronik Komponent Tanıma"
---

# Tasks: Canlı Kamerayla Elektronik Komponent Tanıma

**Input**: Design documents from `specs/001-pcb-component-detection/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Sözleşme dosyaları (contracts/) açık test kabulleri (T1..T4) tanımladığından, bu kabullere karşılık gelen sözleşme/entegrasyon testleri her hikaye fazına dahil edildi.

**Organization**: Görevler kullanıcı hikayelerine göre gruplandı; her hikaye bağımsız uygulanıp test edilebilir.

**Path Conventions**: Tek Python masaüstü projesi — `src/electrack/`, `tests/` depo kökünde (bkz. plan.md > Project Structure).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Proje iskeleti ve bağımlılıklar

- [X] T001 Create project structure per plan.md: `src/electrack/{ui,capture,detection,ocr,catalog,core,pipeline,export}/` ve `tests/{unit,integration,ui}/`, `assets/` dizinleri (her paket için `__init__.py`)
- [X] T002 Initialize Python project in `pyproject.toml`: bağımlılıklar PySide6, opencv-python, onnxruntime, numpy, OCR motoru (paddleocr veya easyocr); dev bağımlılıkları pytest, pytest-qt, ruff
- [X] T003 [P] Configure linting/formatting (ruff + format) in `pyproject.toml`/`ruff.toml`
- [X] T004 [P] Setup pytest config in `pyproject.toml` ve `tests/conftest.py` + `tests/fixtures/` (örnek kart/komponent görüntüleri için dizin)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Tüm hikayelerin bağımlı olduğu çekirdek altyapı

**⚠️ CRITICAL**: Bu faz tamamlanmadan hiçbir kullanıcı hikayesi başlayamaz

- [X] T005 [P] Implement `config.py` in `src/electrack/config.py` (güven eşiği, FPS hedefi, model/DB yolları, ~50 komponent kapasite eşiği)
- [X] T006 [P] Create `DetectedComponent` dataclass in `src/electrack/core/component.py` per data-model.md §1 ve contracts/component-schema.md
- [X] T007 [P] Create `RecognitionFrame`/`Session` ve `FrameQuality` in `src/electrack/core/session.py` per data-model.md §2–§3
- [X] T008 [P] Setup logging + hata yönetimi temeli in `src/electrack/core/logging.py`
- [X] T009 Create catalog SQLite şeması (component_type + part_mapping tabloları + indeks) build script in `src/electrack/catalog/build_catalog.py` per contracts/catalog.md
- [X] T010 Seed `component_type` satırları (kapsam türleri, TR `display_name`, `typical_function`, `visual_hints`) in `src/electrack/catalog/build_catalog.py` ve `catalog/data/catalog.db` üret (depends T009)
- [X] T011 Implement `Catalog` (get_type + match_part) in `src/electrack/catalog/catalog.py` per contracts/catalog.md (salt-okunur, ağ yok) (depends T009)
- [X] T012 [P] Unit test `Catalog.get_type` in `tests/unit/test_catalog_type.py` (contracts/catalog.md T3) (depends T010, T011)

**Checkpoint**: Çekirdek modeller + katalog hazır — kullanıcı hikayeleri başlayabilir

---

## Phase 3: User Story 1 - Canlı görüntüde komponentleri işaretleme ve etiketleme (Priority: P1) 🎯 MVP

**Goal**: Web kamerasından canlı görüntüde komponentleri tespit edip canlı görüntü üzerinde işaretlemek ve tür etiketini göstermek; kart hareket ettikçe işaretleri takip ettirmek.

**Independent Test**: Bilinen komponentli test kartını kameraya tut → komponentler çerçevelenir, tür etiketi görünür, hareket ederken işaretler takip eder, boş yüzeyde hayali işaret çizilmez (quickstart S1, S2, S6).

### Tests for User Story 1 ⚠️

- [X] T013 [P] [US1] Detector sözleşme testi in `tests/unit/test_detector.py` (contracts/detector.md T1–T4: eşik, bilinmeyen=null, boş sahne=boş liste, deterministiklik)
- [X] T014 [P] [US1] Entegrasyon testi: sabit fixture görüntü → tespit → tür etiketleri in `tests/integration/test_live_detection.py`
- [X] T015 [P] [US1] Pipeline sinyal testi (camera_error, capacity_exceeded, quality_advisory) in `tests/ui/test_pipeline_signals.py` (contracts/component-schema.md T1–T3)

### Implementation for User Story 1

- [X] T016 [P] [US1] Camera source (OpenCV VideoCapture: cihaz numaralandırma + kare okuma, thread-safe) in `src/electrack/capture/camera_source.py`
- [X] T017a [US1] Model projesi **[neias/electrack-model](https://github.com/neias/electrack-model)** ile arayüz sözleşmesini sabitle: modelin 6 sınıfı (`ic`, `capacitor`, `connector`, `led`, `resistor`, `transistor`) ile katalog `component_type.code` değerleri (`capacitor_elec`, `resistor_th`, `transistor_to92` vb.) arasındaki eşlemeyi tanımla + model çıktı formatı (bbox + type_id + type_confidence, bkz. contracts/detector.md); sınıf listesi ve eşlemeyi `src/electrack/config.py`'ye yaz
- [X] T017b [US1] electrack-model reposundan teslim edilen `components.onnx` + sınıf meta verisini `src/electrack/detection/models/` içine entegre et; sınıf listesinin `src/electrack/config.py` ile birebir eşleştiğini doğrula. **Not**: Repo şu an yalnızca Core ML export'u içeriyor; ONNX export'u model tarafında `models/weights/mvp/weights/best.pt` üzerinden üretilmeli (Ultralytics `export format=onnx`)
- [ ] T017c [US1] Entegre modelin kabul ölçümü: fixture kartlarında tür doğruluğu (SC-003 ≥%80) ve yanlış-pozitif oranı (SC-004 <%10) doğrula; güven eşiğini `src/electrack/config.py`'de ayarla (depends T017b)
  > **Durum (2026-07-05)**: Kısmen tamamlandı. Eşikler model projesinin çalışma noktasıyla ayarlandı (det 0.25 / tür 0.50, `config.py`); performans ölçüldü (1280×720 karede ~45 FPS CPU ≥ 15 FPS hedefi); boş sahnede sıfır yanlış-pozitif entegrasyon testiyle doğrulandı. **Kalan**: SC-003 tür doğruluğu ölçümü gerçek fixture kart fotoğrafı gerektiriyor — model reposunda görüntü verisi yok (gitignore'lu); doğruluk şimdilik model projesinin ölçülmüş metriklerine (recall ≥%80, FP <%10) dayanıyor. Gerçek kartlarla `tests/fixtures/` doldurulunca tamamlanacak.
- [X] T018 [US1] Implement `Detector` (ONNX Runtime çıkarım + tür sınıflandırma, eşik filtreleme, bilinmeyen=null) in `src/electrack/detection/detector.py` per contracts/detector.md (depends T017a, T017b)
- [X] T019 [P] [US1] Implement `Tracker` (IoU/centroid kareler arası eşleştirme, kararlı track_id) in `src/electrack/detection/tracker.py` per research.md R4
- [X] T020 [P] [US1] Implement `FrameQuality` sezgileri (parlaklık/kontrast/hareket/mesafe + advisories) in `src/electrack/detection/quality.py` per research.md R8, FR-014
- [X] T021 [US1] Implement pipeline worker (yakalama→tespit→takip, "en son kare kazanır", Qt sinyalleri) in `src/electrack/pipeline/worker.py` per contracts/component-schema.md, research.md R7 (depends T016, T018, T019, T020)
- [X] T022 [US1] Uygulama giriş noktası in `src/electrack/app.py` ve `src/electrack/__main__.py` (QApplication bootstrap, `python -m electrack`)
- [X] T023 [US1] Main window (kamera seçimi, düzen, worker bağlama) in `src/electrack/ui/main_window.py` (depends T021, T022)
- [X] T024 [US1] Camera view widget + overlay çizimi (işaret kutuları + tür etiketleri, "bilinmeyen" etiketi) in `src/electrack/ui/camera_view.py` per FR-003/FR-004/FR-006 (depends T021, T023)
- [X] T025 [US1] Işık/mesafe/hareket ipuçları ve kamera izin/hata mesajları in `src/electrack/ui/messages.py` per FR-013, FR-014 (depends T023)
- [X] T026 [US1] Kapasite aşımı (~50 üstü) zarif bozulma göstergesi worker→UI bağlama in `src/electrack/pipeline/worker.py` ve `src/electrack/ui/main_window.py` per FR-015

**Checkpoint**: US1 tek başına çalışır ve test edilebilir — canlı tespit + etiketleme MVP hazır

---

## Phase 4: User Story 2 - Bir komponentin detayını görüntüleme (Priority: P2)

**Goal**: İşaretli bir komponente tıklanınca tür + tipik işlev + (mümkünse) spesifik parça numarasını gösteren detay paneli.

**Independent Test**: İşaretli komponente tıkla → <2 sn'de detay paneli açılır; okunabilir & katalogda olan parça için parça no. gösterilir, aksi halde ham metin + "belirlenemedi" gösterilir (quickstart S3).

### Tests for User Story 2 ⚠️

- [X] T027 [P] [US2] PartReader OCR sözleşme testi in `tests/unit/test_part_reader.py` (contracts/ocr.md T1–T3: okunan metin, null fallback, offline)
- [X] T028 [P] [US2] `Catalog.match_part` testi in `tests/unit/test_catalog_match.py` (contracts/catalog.md T1, T2, T4: tam/prefix eşleşme, eşleşmeyende None)
- [X] T029 [P] [US2] Entegrasyon testi: komponent kırpımı → OCR → katalog → parça no. in `tests/integration/test_part_identification.py`

### Implementation for User Story 2

- [X] T030 [P] [US2] Seed `part_mapping` satırları (yaygın parça aileleri, regex/prefix kalıpları) in `src/electrack/catalog/build_catalog.py` ve `catalog.db`'yi yeniden üret per contracts/catalog.md, research.md R6
- [X] T031 [P] [US2] Implement `PartReader` (yerel OCR, talep-üzerine, null fallback) in `src/electrack/ocr/part_reader.py` per contracts/ocr.md, research.md R5
- [X] T032 [US2] Detail panel widget (tür, tipik işlev, parça no./ham metin) in `src/electrack/ui/detail_panel.py` per FR-010
- [X] T033 [US2] Komponent seçimi → bölge kırpma → OCR → `Catalog.match_part` → `DetectedComponent` parça alanlarını doldurma (talep-üzerine, canlı döngü dışında) in `src/electrack/pipeline/worker.py` ve `src/electrack/ui/main_window.py` per FR-009, SC-002 (depends T031, T032)
- [X] T034 [US2] Parça no. yokken ham metin + "parça no. belirlenemedi" gösterimi in `src/electrack/ui/detail_panel.py` per FR-009, FR-011

**Checkpoint**: US1 ve US2 birlikte bağımsız çalışır — tıkla-detay + parça no. hazır

---

## Phase 5: User Story 3 - Görüntüyü dondurma ve yakalama (Priority: P3)

**Goal**: Canlı görüntüyü dondurup işaretlerle birlikte tek seferlik bir anlık görüntü dışa aktarmak.

**Independent Test**: "Dondur"a bas → görüntü+işaretler sabitlenir; "Dışa aktar" → seçilen konuma overlay gömülü tek görüntü yazılır; uygulama içi geçmiş oluşmaz (quickstart S4).

### Tests for User Story 3 ⚠️

- [X] T035 [P] [US3] Entegrasyon testi: dondurulmuş kare + overlay → dosya dışa aktarımı in `tests/integration/test_snapshot_export.py`

### Implementation for User Story 3

- [X] T036 [US3] Dondurma kontrolü (canlı akışı duraklat, kare+işaretleri tut) in `src/electrack/pipeline/worker.py` ve `src/electrack/ui/main_window.py` per FR-012 (US3)
- [X] T037 [US3] Snapshot dışa aktarımı (QPainter ile overlay'i kareye göm → dosya iletişim kutusu → PNG/JPEG kaydet, geçmiş yok) in `src/electrack/export/snapshot.py` per FR-012, research.md R9 (depends T036)

**Checkpoint**: Tüm hikayeler bağımsız işlevsel

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Birden çok hikayeyi etkileyen iyileştirmeler ve dağıtım

- [X] T038 [P] Paketleme: PyInstaller spec (modeller + OCR modelleri + catalog.db gömülü, cross-platform çevrimdışı) in `packaging/electrack.spec` per research.md R10
- [X] T039 [P] README + kurulum/çalıştırma (quickstart özeti) in `README.md`
- [X] T040 Performans ayarı: FPS/gecikme, "en son kare kazanır", ONNX Runtime sağlayıcı seçimi (SC-002) across `src/electrack/pipeline/worker.py`, `src/electrack/detection/detector.py`
- [X] T041 [P] Ek birim testleri (tracker, quality sezgileri) in `tests/unit/test_tracker.py`, `tests/unit/test_quality.py`
- [ ] T042 quickstart.md doğrulama senaryolarını çalıştır (S1–S7), özellikle S7 çevrimdışı/gizlilik (ağ izleme ile FR-016 doğrula)
  > **Durum (2026-07-05)**: Otomatik ayaklar tamamlandı — S2 (boş yüzeyde hayali işaret yok) ve S7 (ağ engelliyken tespit + OCR çalışır: `test_detection_fully_offline`, `test_t3_offline_no_network`) test paketinde; 57 test geçiyor. **Kalan**: S1, S3–S6 gerçek kamera + fiziksel test kartı gerektiren manuel senaryolar — kullanıcı doğrulaması bekliyor (`python -m electrack`).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Bağımlılık yok — hemen başlar
- **Foundational (Phase 2)**: Setup'a bağlı — TÜM hikayeleri bloklar
- **User Stories (Phase 3–5)**: Foundational tamamlandıktan sonra; öncelik sırası P1 → P2 → P3 veya kapasite varsa paralel
- **Polish (Phase 6)**: İstenen hikayeler tamamlandıktan sonra

### User Story Dependencies

- **US1 (P1)**: Foundational sonrası başlar — başka hikayeye bağlı değil (MVP)
- **US2 (P2)**: Foundational sonrası başlar; US1'in overlay/seçim UI'sıyla bütünleşir ama katalog+OCR bağımsız test edilebilir
- **US3 (P3)**: Foundational sonrası başlar; US1'in canlı görüntüsü üstüne dondur/dışa aktar ekler, bağımsız test edilebilir

### Within Each User Story

- Testler önce yazılır ve implementasyondan önce BAŞARISIZ olmalı
- Modeller → servisler → UI
- Çekirdek implementasyon → entegrasyon

### Parallel Opportunities

- Setup: T003, T004 paralel
- Foundational: T005, T006, T007, T008 paralel (T009→T010→T011 sıralı; T012 sonra)
- US1: T013–T015 (testler) paralel; T016/T019/T020 paralel; model entegrasyonu sıralı (T017a→T017b→T017c, T018 T017b'ye bağlı — model **ayrı projeden** gelir); T021 bunlara bağlı
- US2: T027–T029 (testler) paralel; T030/T031 paralel
- Farklı hikayeler farklı geliştiricilerce paralel yürütülebilir (Foundational sonrası)

---

## Parallel Example: User Story 1

```bash
# US1 testlerini birlikte başlat:
Task: "Detector sözleşme testi in tests/unit/test_detector.py"
Task: "Entegrasyon testi in tests/integration/test_live_detection.py"
Task: "Pipeline sinyal testi in tests/ui/test_pipeline_signals.py"

# US1 bağımsız bileşenlerini birlikte başlat:
Task: "Camera source in src/electrack/capture/camera_source.py"
Task: "Tracker in src/electrack/detection/tracker.py"
Task: "FrameQuality in src/electrack/detection/quality.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1: Setup
2. Phase 2: Foundational (KRİTİK — tüm hikayeleri bloklar)
3. Phase 3: US1
4. **DUR ve DOĞRULA**: US1'i bağımsız test et (quickstart S1, S2, S6)
5. Hazırsa demo — canlı tespit + etiketleme

### Incremental Delivery

1. Setup + Foundational → temel hazır
2. US1 → bağımsız test → demo (MVP!)
3. US2 → bağımsız test → demo (detay + parça no.)
4. US3 → bağımsız test → demo (dondur + dışa aktar)

### Parallel Team Strategy

Foundational sonrası: Geliştirici A → US1, B → US2 (OCR/katalog), C → US3. Hikayeler bağımsız bütünleşir.

---

## Notes

- [P] = farklı dosyalar, bağımlılık yok
- [Story] etiketi görevi hikayeye izler
- **Harici bağımlılık**: Tespit modeli (`components.onnx`) ve onun eğitim/veri hattı **ayrı bir projede** geliştirilir. electrack modeli yalnızca gömülü artefakt olarak tüketir; sorumluluğu entegrasyon + kabul ölçümüdür (T017a–T017c). Model teslim edilene kadar T018 ve US1 uçtan uca tamamlanamaz — geliştirme sırasında geçici bir placeholder/stub model kullanılabilir.
- **Temel risk**: Tespit modeli doğruluğu (SC-003) ayrı projedeki eğitim verisine bağlıdır (risk sahibi o proje). MVP 6 türle sınırlandı (IC, elektrolitik kondansatör, konnektör, LED, delikli direnç, TO-92 transistör); ayırt edilmesi kolay, büyük/delikli parçalar. Diğer türler (SMD dahil) sonraki sürümlerde eklenir (FR-008)
- OCR yalnızca talep-üzerine (T033) — canlı döngüde çalışmaz (SC-002 korunur)
- Her görev/mantıksal grup sonrası commit; her checkpoint'te hikayeyi bağımsız doğrula
