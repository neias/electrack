# Quickstart & Validation Guide: Canlı Kamerayla Elektronik Komponent Tanıma

**Feature**: 001-pcb-component-detection | **Date**: 2026-07-01

Bu kılavuz, özelliğin uçtan uca çalıştığını kanıtlayan çalıştırılabilir doğrulama senaryolarını tanımlar. Uygulama tamamen çevrimdışıdır. Detaylar için: [plan.md](./plan.md), [data-model.md](./data-model.md), [contracts/](./contracts/).

## Önkoşullar

- Python 3.11+
- Bağlı bir web/USB kamera (canlı senaryolar için)
- Platform: Windows 10+, macOS 12+ veya Linux
- İnternet **gerekmez** (kurulum bağımlılıkları hariç); çalışma zamanında ağ kullanılmaz

## Kurulum (geliştirici)

```bash
# depo kökünden
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"        # PySide6, opencv, onnxruntime, OCR, pytest, pytest-qt
```

Paketlenmiş varlıklar (`src/electrack/detection/models/*.onnx`, OCR modelleri, `src/electrack/catalog/data/catalog.db`) depo ile birlikte gelir; ek indirme gerekmez.

## Uygulamayı çalıştırma

```bash
python -m electrack            # QApplication'ı başlatır, ana pencereyi açar
```

## Doğrulama Senaryoları

Her senaryo bir spec kabul kriterine bağlanır. Otomatik testler `tests/` altında; manuel canlı adımlar kamera gerektirir.

### S1 — Canlı tespit & etiketleme *(US1 / FR-002..FR-005, SC-001, SC-002)*
1. Uygulamayı çalıştır, kamerayı seç.
2. Bilinen komponentli bir test kartını kameraya tut.
3. **Beklenen**: 5 sn içinde ilk işaret görünür (SC-001); her görünür komponent çerçevelenir ve tür etiketi (ör. "Direnç") gösterilir; kart hareket ederken işaretler takip eder, gözle görülür gecikme <0.5 sn (SC-002).

### S2 — Yanlış-pozitif bastırma *(FR-006, SC-004)*
1. Kamerayı boş bir masaya/yüzeye çevir.
2. **Beklenen**: Hiçbir hayali işaret çizilmez. Belirsiz nesne → "Bilinmeyen komponent".

### S3 — Komponent detayı & parça no. *(US2 / FR-009..FR-011, SC-006, SC-007)*
1. İşaretli bir komponente tıkla.
2. **Beklenen**: <2 sn içinde detay paneli açılır (SC-006); tür + tipik işlev gösterilir. Üstündeki işaretleme okunabilirse ve katalogda varsa spesifik parça no. (ör. "LM358") gösterilir; okunamıyor/katalogda yoksa ham metin + "parça no. belirlenemedi" gösterilir.

### S4 — Dondur & dışa aktar *(US3 / FR-012)*
1. Canlı görüntüde "Dondur"a bas; ardından "Dışa aktar/Kaydet".
2. **Beklenen**: Görüntü + işaretler sabitlenir; seçilen konuma overlay gömülü tek bir görüntü dosyası yazılır. Uygulama içi geçmiş oluşmaz.

### S5 — Zorlayıcı koşullar & izinler *(FR-013, FR-014, Edge Cases)*
1. Kamera iznini reddet / kamerayı çıkar → **Beklenen**: Yönlendirici mesaj, çökme yok (FR-013).
2. Ortamı karart veya kartı çok uzağa tut → **Beklenen**: Engellemeyen ipucu ("Daha iyi ışık" / "Yaklaştır") gösterilir, yanlış işaret basılmaz (FR-014).

### S6 — Ölçek & zarif bozulma *(FR-015, SC-002)*
1. ~50'den fazla komponentli yoğun bir kart tut.
2. **Beklenen**: Uygulama gerçek zamanlı kalır; tümünü gösteremediğinde bunu kullanıcıya belli eder (sessizce atlamaz).

### S7 — Çevrimdışı & gizlilik *(FR-016, FR-017)*
1. Cihazın ağ bağlantısını kapat.
2. Tüm senaryoları (S1–S4) tekrarla.
3. **Beklenen**: Tespit, OCR ve detay tam çalışır; hiçbir ağ isteği yapılmaz (ağ izleme/mock ile doğrulanabilir).

## Otomatik test çalıştırma

```bash
pytest tests/unit           # detector, catalog, ocr, tracker sözleşme testleri
pytest tests/integration    # sabit görüntü → tespit → katalog uçtan uca
pytest tests/ui             # pytest-qt pencere/panel duman testleri
```

Sözleşme test kabulleri (T1..) ilgili [contracts/](./contracts/) dosyalarında tanımlıdır ve `tests/` içinde bunlara karşılık gelen testlerle eşlenir.

## Paketleme doğrulaması (opsiyonel)

```bash
pyinstaller packaging/electrack.spec     # platforma özgü çalıştırılabilir üretir
```
**Beklenen**: Üretilen çalıştırılabilir, Python kurulu olmayan bir makinede modeller + katalog gömülü olarak çevrimdışı çalışır.
