# Implementation Plan: Canlı Kamerayla Elektronik Komponent Tanıma

**Branch**: `001-pcb-component-detection` | **Date**: 2026-07-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-pcb-component-detection/spec.md`

## Summary

Bir web kamerasından gelen canlı görüntüde elektronik kart (PCB) üzerindeki komponentleri tespit eden, canlı görüntü üzerine işaret/etiket bindiren ve seçilen komponentin türü + (mümkünse) spesifik parça numarası + tipik işlevini gösteren, **tamamen çevrimdışı çalışan cross-platform bir masaüstü uygulaması**.

Teknik yaklaşım: **Python + Qt (PySide6)** tabanlı masaüstü uygulaması. Kamera yakalama OpenCV ile; komponent tespiti cihaz üzerinde **ONNX Runtime** ile çalışan, **ayrı bir projede eğitilip teslim edilen** bir nesne tespit modeliyle (`components.onnx`); parça numarası okuma yerel bir **OCR** motoruyla (offline); komponent bilgisi uygulamayla paketlenen yerel bir **SQLite katalog** ile sağlanır. Görüntü hiçbir zaman cihazdan dışarı çıkmaz. Gerçek zamanlılığı korumak için canlı döngü yalnızca hızlı tespit+tür sınıflandırması yapar; ağır OCR/parça-no eşleme, seçim veya dondurma anında (talep üzerine) çalışır.

> **Kapsam sınırı**: Tespit modelinin eğitimi, veri toplama/etiketleme ve doğruluk optimizasyonu bu planın kapsamı **dışındadır**; ayrı bir model projesinde yürütülür. Bu plan, modeli tüketen uygulamayı ve model↔uygulama arayüz sözleşmesini (contracts/detector.md) kapsar.
>
> **Model kaynağı (karar, 2026-07-05)**: Tespit modeli [neias/electrack-model](https://github.com/neias/electrack-model) reposunda eğitildi ve test edildi; electrack bu modeli kullanır. Ultralytics YOLO tabanlı; 6 sınıf (`ic`, `capacitor`, `connector`, `led`, `resistor`, `transistor`); ölçülen kabul metrikleri recall ≥%80 @ IoU 0.5, yanlış-pozitif <%10, ≥15 FPS (M4). Repo şu an yalnızca Core ML (`models/export/electrack.mlpackage`) export'u içerir; electrack sözleşmesi ONNX beklediğinden `models/weights/mvp/weights/best.pt` ağırlıklarından `components.onnx` export'u model projesinde üretilip teslim edilmelidir (bkz. T017b).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: PySide6 (Qt 6 GUI), OpenCV (kamera yakalama + görüntü işleme), ONNX Runtime (cihaz-üstü model çıkarımı), bir OCR motoru (bkz. research.md — aday: PaddleOCR / EasyOCR, tamamen offline), NumPy. **Not**: Tespit modeli (`components.onnx`) electrack içinde eğitilmez; **ayrı bir projede** üretilip gömülü artefakt olarak teslim edilir (çalışma zamanı yalnızca ONNX Runtime kullanır — Ultralytics/PyTorch electrack bağımlılığı değildir).

**Storage**: Uygulamayla paketlenen salt-okunur **SQLite** katalog veritabanı (komponent türleri, parça no. eşleşmeleri, tipik işlev metinleri). Kullanıcı verisi/geçmiş **kalıcı değil** (spec: uygulama içi geçmiş yok). Dışa aktarılan anlık görüntüler cihazın dosya sistemine yazılır.

**Testing**: pytest; Qt arayüz testleri için pytest-qt; tespit/OCR/katalog için sabit görüntü fixture'larıyla birim ve entegrasyon testleri

**Target Platform**: Cross-platform masaüstü — Windows 10+, macOS 12+, Linux (X11/Wayland). Web kamerası veya USB kamera gerektirir.

**Project Type**: Tek proje — masaüstü uygulaması (Python paketi + Qt UI)

**Performance Goals**: Canlı tespit döngüsü, aynı karede ~50 komponente kadar gerçek zamanlı his (kart hareketiyle işaret arasında <0.5 sn gözle görülür gecikme — SC-002). Hedef: orta seviye masaüstü CPU'da ≥10–15 FPS tespit; GPU sağlayıcısı (CUDA/CoreML/DirectML) varsa opsiyonel hızlandırma. OCR gerçek zamanlı döngüde çalışmaz.

**Constraints**: Tamamen çevrimdışı (tanıma ve detay için internet yok — FR-016, FR-017); görüntü cihazdan çıkmaz; modeller ve katalog uygulama paketine gömülü; kamera izni/erişimi olmadan zarif başarısızlık (FR-013).

**Scale/Scope**: Kare başına ~50 komponente kadar gerçek zamanlı; üzerinde zarif bozulma (FR-015). Tek kullanıcı, tek pencere, çok iş parçacıklı (yakalama / çıkarım / UI ayrı thread'ler).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` henüz özelleştirilmemiş bir şablondur (yer tutucu ilkeler: `[PRINCIPLE_1_NAME]` vb.). Projeye özgü ratified ilke bulunmadığından **uygulanacak somut anayasa kapısı yoktur**.

**Sonuç: PASS (kapı yok).** Yine de aşağıdaki genel mühendislik varsayımları benimsenir ve tasarımı yönlendirir:

- **Çevrimdışı-öncelik & gizlilik**: Hiçbir ağ çağrısı tanıma/detay yolunda yer almaz (spec kararı). — *Karşılanıyor.*
- **Basitlik (YAGNI)**: Tek proje, tek çalıştırılabilir; gereksiz servis/katman yok. — *Karşılanıyor.*
- **Test edilebilirlik**: Tespit/OCR/katalog saf fonksiyonlar olarak sabit görüntü fixture'larıyla test edilir; UI'dan ayrık. — *Tasarımda planlandı.*

> Proje ileride `/speckit-constitution` ile resmi ilkeler tanımlarsa bu bölüm yeniden değerlendirilmelidir.

## Project Structure

### Documentation (this feature)

```text
specs/001-pcb-component-detection/
├── plan.md              # This file (/speckit-plan command output)
├── spec.md              # Feature specification
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   ├── detector.md      # Tespit motoru iç sözleşmesi (frame → detections)
│   ├── ocr.md           # Parça-no OCR iç sözleşmesi
│   ├── catalog.md       # Katalog sorgu sözleşmesi + SQLite şeması
│   └── component-schema.md  # DetectedComponent veri sözleşmesi
├── checklists/
│   └── requirements.md  # Spec kalite checklist'i
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
src/electrack/
├── __init__.py
├── app.py                   # Giriş noktası; QApplication bootstrap
├── config.py                # Ayarlar (güven eşiği, FPS hedefi, model yolları)
├── ui/                      # Qt arayüz katmanı (yalnızca sunum)
│   ├── main_window.py       # Ana pencere; kamera seçimi, dondur/dışa aktar aksiyonları
│   ├── camera_view.py       # Video widget + overlay çizimi (işaret/etiket)
│   ├── detail_panel.py      # Seçili komponent detayı (tür, parça no., işlev)
│   └── messages.py          # İzin/ışık/mesafe uyarı bileşenleri (FR-013, FR-014)
├── capture/
│   └── camera_source.py     # OpenCV VideoCapture sarmalayıcı; cihaz listeleme
├── detection/
│   ├── detector.py          # ONNX Runtime tespit + tür sınıflandırma
│   ├── tracker.py           # Kareler arası işaret takibi (FR-005)
│   └── models/              # Paketlenmiş .onnx model dosyaları
├── ocr/
│   └── part_reader.py       # Komponent bölgesinden parça-no okuma (talep üzerine)
├── catalog/
│   ├── catalog.py           # Sorgu / bulanık eşleşme (parça-no, tür → bilgi)
│   └── data/catalog.db      # Paketlenmiş salt-okunur SQLite
├── core/
│   ├── component.py         # DetectedComponent (domain veri sınıfı)
│   └── session.py           # Kare/oturum durumu (geçici)
├── pipeline/
│   └── worker.py            # Yakalama→tespit→takip iş parçacığı orkestrasyonu
└── export/
    └── snapshot.py          # Overlay'li kareyi dosyaya dışa aktarma (FR-012)

tests/
├── unit/                    # detector, catalog, ocr, tracker birim testleri
├── integration/             # sabit görüntü → tespit → katalog uçtan uca
└── ui/                      # pytest-qt ile pencere/panel duman testleri

assets/                      # ikonlar, örnek test kartı görüntüleri
pyproject.toml               # Bağımlılıklar + paketleme (PyInstaller hedefleri)
README.md
```

**Structure Decision**: Tek Python masaüstü projesi seçildi. UI (Qt) sunumdan; `detection`/`ocr`/`catalog`/`core` çekirdek mantıktan sorumlu ve UI'dan bağımsız test edilebilir. `pipeline.worker` iş parçacıklarını (yakalama/çıkarım/UI) Qt sinyal-slot ile birbirine bağlar; böylece ağır çıkarım UI'yı dondurmaz. Modeller ve katalog `src/electrack` altında paketlenip PyInstaller ile çalıştırılabilire gömülür (tam çevrimdışı).

## Complexity Tracking

> Anayasa kapısı ihlali yok; bu bölüm boş bırakıldı.

Uygulanacak ratified anayasa ilkesi bulunmadığından gerekçelendirilmesi gereken bir karmaşıklık ihlali yoktur. Tespit modelinin doğruluğu (SC-003) eğitim verisine bağlı temel risktir; ancak bu risk **ayrı model projesine** aittir. electrack açısından model bir **harici bağımlılıktır**: teslim edilmeden US1 uçtan uca tamamlanamaz (geliştirmede geçici stub model kullanılabilir).
