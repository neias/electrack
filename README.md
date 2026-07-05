# Electrack

Canlı kamerayla elektronik kart (PCB) üzerindeki komponentleri tanıyan, **tamamen çevrimdışı** çalışan cross-platform masaüstü uygulaması. Kamera görüntüsü cihazdan asla dışarı çıkmaz.

Tespit modeli ayrı bir projede eğitilir ve gömülü artefakt olarak tüketilir: [neias/electrack-model](https://github.com/neias/electrack-model) (YOLO tabanlı, 6 sınıf: `ic`, `capacitor`, `connector`, `led`, `resistor`, `transistor`).

## Özellikler

- **Canlı tespit + etiketleme** — komponentler canlı görüntüde çerçevelenir, tür etiketi gösterilir; kart hareket ettikçe işaretler takip eder (US1)
- **Komponent detayı** — işarete tıklayınca tür, tipik işlev ve (okunabiliyorsa) spesifik parça numarası; parça no. gömülü katalogla eşleştirilir (US2)
- **Dondur & dışa aktar** — görüntüyü dondurup işaretlerle birlikte tek seferlik PNG/JPEG dışa aktarımı; uygulama içi geçmiş tutulmaz (US3)
- **Zarif bozulma** — ~50 komponent üstünde en güvenilir tespitler gösterilir ve bu kullanıcıya açıkça bildirilir
- **Koşul ipuçları** — ışık/mesafe/hareket sorunlarında engellemeyen yönlendirme

## Kurulum (geliştirici)

Gereksinim: Python 3.11+ ve bir web/USB kamera.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# OCR modellerini bir kez indir (~100 MB, sonrası tamamen çevrimdışı)
python -m electrack.ocr.download_models
```

Paketlenmiş varlıklar depoyla birlikte gelir; ek indirme gerekmez:

- `src/electrack/detection/models/components.onnx` — tespit modeli (electrack-model teslimatı)
- `src/electrack/catalog/data/catalog.db` — komponent türü + parça no. kataloğu

## Çalıştırma

```bash
python -m electrack
```

Araç çubuğundan kamera seçin; kartı kameraya tutun. İşaretli bir komponente tıklayarak detayını görün. **Dondur** ile kareyi sabitleyip **Dışa aktar** ile işaretli görüntüyü kaydedin.

## Testler

```bash
pytest tests/unit          # detector, catalog, ocr, tracker sözleşme testleri
pytest tests/integration   # sabit görüntü → tespit → katalog uçtan uca
pytest tests/ui            # pytest-qt pencere/panel/sinyal testleri
pytest                     # tümü
```

## Paketleme (dağıtım)

```bash
pip install pyinstaller
pyinstaller packaging/electrack.spec
```

Model, sınıf meta verisi ve katalog pakete gömülür; üretilen çalıştırılabilir çevrimdışı çalışır.

## Mimari (özet)

```
kamera (OpenCV, yakalama thread'i)
  → PipelineWorker (tespit + takip + kalite, "en son kare kazanır")
      → Detector (ONNX Runtime, components.onnx)
      → Tracker (IoU eşleştirme, kararlı track_id)
      → QualityEstimator (ışık/mesafe/hareket ipuçları)
  → Qt sinyalleri → UI (overlay çizimi, detay paneli)

seçim → (talep üzerine) PartReader (EasyOCR) → Catalog (SQLite) → parça no.
```

Ayrıntılar: [`specs/001-pcb-component-detection/`](specs/001-pcb-component-detection/) (spec, plan, research, data-model, contracts, quickstart).

## Katalog güncelleme ve genişletme

Tohum verisi `src/electrack/catalog/seeds/` altındaki JSON dosyalarındadır:

- `component_types.json` — komponent türleri (TR ad + tipik işlev)
- `parts_curated.json` — elle derlenen parçalar: TR açıklama + veri sayfasından doğrulanmış pinout. **Yeni parça eklemek için buraya kayıt ekleyin.**
- `parts_kicad.json` — KiCad sembol kütüphanesinden üretilen toplu veri (~6.000 parça; EN açıklama + pin listesi). Elle düzenlemeyin — importer ile yeniden üretilir. Aynı parça iki dosyada varsa curated kazanır.

```bash
python -m electrack.catalog.build_catalog   # seed'leri doğrular + catalog.db üretir
```

### KiCad'den toplu içe aktarma

```bash
# .kicad_sym dosyalarını indirin (örnek: 9.0.9.1 sürüm etiketi)
curl -L "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/9.0.9.1/Timer.kicad_sym" -o /tmp/Timer.kicad_sym
python tools/import_kicad.py /tmp/*.kicad_sym    # → seeds/parts_kicad.json
python -m electrack.catalog.build_catalog
```

Importer, KiCad joker adlarını (`MCP601-xOT` → `MCP601`) köke indirger, türetilmiş sembollerin pinlerini ebeveynden çözer ve pin elektriksel tiplerini Türkçe etiketler. Kaynak lisansı: KiCad kütüphaneleri CC-BY-SA 4.0 (kullanım istisnalı).

### Eksik parça listesi

Katalogda eşleşmeyen bir okuma gördüğünüzde detay panelindeki **"Eksik parça listesine ekle"** düğmesi okumayı `~/electrack-eksik-parcalar.txt` dosyasına ekler (tek seferlik, kopya eklemez). Bu liste, `parts_curated.json`'a hangi parçaların ekleneceğinin öncelik sırasıdır.

## Model güncelleme

Yeni model teslimatında (`electrack-model` reposundan):

1. `best.pt` → ONNX: `yolo export model=best.pt format=onnx imgsz=1280 opset=17` (1280: masaüstü/uzak kamera kurulumunda küçük komponentler için gerekli; Detector giriş boyutunu modelden okur)
2. Çıktıyı `src/electrack/detection/models/components.onnx` olarak kopyala
3. Sınıf listesi değiştiyse `src/electrack/config.py` → `CLASS_NAMES` ve `classes.json`'ı güncelle (sıra `data.yaml` ile birebir aynı olmalı)
4. `pytest` — detector sözleşme testleri sınıf uyumsuzluğunu yakalar
