# Phase 0 Research: Canlı Kamerayla Elektronik Komponent Tanıma

**Feature**: 001-pcb-component-detection | **Date**: 2026-07-01

Bu belge, plan aşamasındaki teknik bilinmeyenleri çözer. Her madde: **Karar / Gerekçe / Değerlendirilen alternatifler** formatındadır. Spec kararlarıyla (çevrimdışı, gizlilik, gömülü katalog) ve kullanıcı yönlendirmesiyle (Python masaüstü, Qt, cross-platform) tutarlıdır.

---

## R1. Uygulama kabuğu ve GUI çerçevesi

- **Karar**: Python 3.11+ ile **PySide6 (Qt 6)** masaüstü uygulaması.
- **Gerekçe**: Kullanıcı Python + Qt + cross-platform istedi. PySide6 resmi Qt bağlamasıdır ve **LGPL** lisanslıdır — kapalı/serbest dağıtım için PyQt6'nın GPL/ticari ikilemine göre daha esnek. Qt, yüksek performanslı özel çizim (QPainter/QGraphicsView) ve video widget'ları sunar; overlay işaret/etiket çizimi ve detay paneli için idealdir.
- **Alternatifler**:
  - *PyQt6*: İşlevsel olarak benzer ama GPL/ticari lisans; dağıtımı kısıtlar.
  - *Tkinter*: Hafif ama gerçek zamanlı video overlay ve modern UI için zayıf.
  - *Electron/Tauri (web UI)*: Kullanıcı Python çekirdeği istediğinden reddedildi; Python↔JS köprüsü gereksiz karmaşıklık.

## R2. Kamera yakalama

- **Karar**: **OpenCV `cv2.VideoCapture`** ile kamera akışı; cihaz numaralandırma ve kare okuma ayrı bir yakalama iş parçacığında.
- **Gerekçe**: OpenCV cross-platform webcam erişimi sağlar (Windows DirectShow/MSMF, macOS AVFoundation, Linux V4L2), kare formatları (BGR ndarray) doğrudan tespit hattına beslenebilir. Zaten görüntü işleme için kullanılacak.
- **Alternatifler**:
  - *Qt Multimedia (QCamera)*: Qt-native ama kare piksellerine erişip modele beslemek OpenCV'ye göre daha dolaylı; platformlar arası codec tutarsızlıkları.
  - *Platforma özgü SDK'lar*: Cross-platform hedefiyle çelişir.

## R3. Komponent tespiti (konum + tür sınıflandırması)

- **Karar**: **ONNX formatında bir nesne tespit modeli**, **ONNX Runtime** ile cihaz üzerinde çalıştırılır. Model **ayrı bir projede** (YOLO ailesi, elektronik komponent veri kümeleriyle eğitilir) üretilip `components.onnx` olarak electrack'e teslim edilir; electrack yalnızca **çıkarım** (inference) tarafını uygular. Sınıflar = MVP kapsamındaki komponent türleri (bkz. R3.1).
- **Gerekçe**: Tek-aşamalı detektörler gerçek zamanlı (≥10–15 FPS CPU, GPU ile daha yüksek) ve kare başına onlarca nesneyi (~50, SC-002) aynı anda tespit edebilir. ONNX Runtime cross-platform ve çoklu yürütme sağlayıcısı (CPU, CUDA, DirectML, CoreML) sunar; eğitim çerçevesini (PyTorch/Ultralytics) çalışma zamanından tamamen kaldırıp paketi küçültür ve electrack'i eğitim bağımlılıklarından ayırır. **Model↔uygulama arayüzü**: contracts/detector.md (girdi: BGR kare; çıktı: bbox + type_id + type_confidence).
- **Alternatifler**:
  - *İki-aşamalı (Faster R-CNN)*: Daha doğru olabilir ama gerçek zamanlı hedef için çok yavaş.
  - *Klasik CV (kenar/şablon eşleştirme)*: Çeşitli komponent görünümleri ve SMD için dayanıksız; ölçeklenmez.
  - *Doğrudan PyTorch çalıştırma*: Mümkün ama daha büyük bağımlılık ve daha yavaş soğuk başlangıç; ONNX tercih edildi.
- **⚠️ Temel risk (harici — ayrı projede sahiplenilir)**: 50+ komponent türü + SMD için hazır, yüksek doğruluklu açık bir model/veri kümesi sınırlıdır. SC-003 (%80 tür doğruluğu) doğrudan eğitim verisi kalitesine bağlıdır; bu risk **ayrı model projesine** aittir. electrack tarafındaki azaltma: (a) MVP'de sınıf kümesini az ve ayırt edilebilir tutarak arayüzü sadeleştirme (R3.1); (b) düşük güvende "bilinmeyen komponent" etiketi (FR-006) ile yanlış-pozitifi bastırma (SC-004); (c) model teslim edilene kadar geliştirmede geçici stub model kullanma.

### R3.1 MVP sınıf kümesi ve model projesi arayüzü (karar)

Bu bölüm, electrack ile **ayrı model projesi** arasındaki sözleşmedir. Model projesi bu sınıfları üretmek ve `components.onnx` + sınıf meta verisini teslim etmekle yükümlüdür; veri toplama/etiketleme ve eğitim o projenin kapsamındadır.

- **Karar**: İlk sürüm modeli **6 sınıfla** başlar — hepsi görsel olarak belirgin ve büyük/delikli (through-hole) parçalar, dolayısıyla daha az veriyle daha yüksek doğruluk:

  | Sınıf kodu | Görünen ad (TR) | Neden MVP'de |
  |------------|-----------------|--------------|
  | `ic` | Entegre / IC | Belirgin dikdörtgen siyah gövde, yüzeyde metin |
  | `capacitor_elec` | Elektrolitik kondansatör | Ayırt edici silindir biçim |
  | `connector` | Konnektör / header | Pin sıraları belirgin |
  | `led` | LED | Ayırt edici gövde/renk |
  | `resistor_th` | Direnç (delikli) | Renk bantlı, yaygın |
  | `transistor_to92` | Transistör (TO-92) | Ayırt edici yarım-daire gövde |

- **Kapsam dışı (sonraki sürüm)**: SMD direnç/kondansatör, diyot, kristal/osilatör, bobin, potansiyometre, sigorta. SMD parçalar küçük olduğundan çok daha fazla veri ve çözünürlük gerektirir; FR-008'in "zamanla genişletme" maddesiyle kademeli eklenir.
- **Veri stratejisi (ayrı model projesi)**: Açık PCB/komponent veri kümelerinin değerlendirilmesi, eksik MVP sınıfları için görüntü toplama ve YOLO formatında etiketleme model projesinde yapılır — electrack kapsamı dışıdır.
- **electrack tarafı entegrasyon (T017a–T017b)**: Teslim edilen `components.onnx` + sınıf listesi `detection/models/` içine gömülür ve `config.py` ile eşleştiği doğrulanır.
- **Kabul (T017c)**: Teslim edilen modelle SC-003 (≥%80 tür doğruluğu) ve SC-004 (<%10 yanlış-pozitif) fixture kartlarında doğrulanır; güven eşiği `config.py`'de buna göre ayarlanır.
- **Not**: Katalog (SQLite) MVP'nin 6 türünden fazlasını içerebilir; model yalnızca eğitildiği 6 sınıfı tespit eder, gerisi "bilinmeyen komponent" (FR-006) olarak işaretlenir.

## R4. Kareler arası işaret takibi

- **Karar**: Hafif bir **çok-nesne takip** katmanı (IoU + centroid eşleştirme, ör. SORT benzeri) tespitleri kareler arasında ilişkilendirir; her komponente kararlı bir kimlik verir.
- **Gerekçe**: FR-005 işaretlerin komponenti takip etmesini ister; her karede bağımsız tespit, titreşim ve kimlik atlamasına yol açar. Basit IoU/centroid takibi ek model gerektirmez, ucuzdur ve overlay'i akıcı tutar (SC-002).
- **Alternatifler**:
  - *Derin takip (DeepSORT)*: Görünüm gömme modeli ekler; gereksiz maliyet.
  - *Takip yok, her kare bağımsız*: Titrek işaretler, kötü UX.

## R5. Parça numarası okuma (OCR)

- **Karar**: Yerel, tamamen çevrimdışı bir **OCR motoru** (aday: **PaddleOCR** veya **EasyOCR**), yalnızca **talep üzerine** çalışır — kullanıcı bir komponenti seçtiğinde veya görüntüyü dondurduğunda, ilgili komponentin kırpılmış bölgesinde. Okunan metin R6'daki katalogla eşleştirilir.
- **Gerekçe**: OCR gerçek zamanlı döngüde her kare çalışırsa FPS'i düşürür; parça-no "en iyi çaba" (FR-009) olduğundan talep-üzerine çalıştırmak gerçek zamanlılığı korur (SC-002) ve doğruluğu artırır (dondurulmuş net kare). PaddleOCR/EasyOCR modelleri yerel paketlenir → çevrimdışı (FR-016). IC üstü küçük/az kontrastlı metin için bölge-kırpma + ön işleme (kontrast/eşikleme) uygulanır.
- **Alternatifler**:
  - *Tesseract (pytesseract)*: Hafif ama eğik/az kontrastlı komponent işaretlemelerinde PaddleOCR/EasyOCR'a göre zayıf.
  - *Bulut OCR API*: Çevrimdışı/gizlilik kararını ihlal eder — reddedildi.
  - *Her karede OCR*: Performans hedefini bozar — reddedildi.
- **Karar noktası (implementasyonda kesinleştirilecek)**: PaddleOCR (küçük metin doğruluğu daha iyi) vs EasyOCR (kurulum/paketleme daha basit). Fixture görüntülerle karşılaştırma sonrası seçilir; her ikisi de offline ve pip ile paketlenebilir.

## R6. Komponent bilgisi kataloğu (gömülü, çevrimdışı)

- **Karar**: Uygulamayla paketlenen **salt-okunur SQLite** veritabanı. Tablolar: komponent türleri (ad, tipik işlev açıklaması, görsel ipuçları) ve parça-no eşleşmeleri (parça no. / regex kalıbı → tür + açıklama). Sorgu: OCR metnini önce tam, sonra **bulanık/regex** eşleştirme.
- **Gerekçe**: FR-017 gömülü yerel katalog ister. SQLite sıfır-kurulum, tek dosya, Python stdlib (`sqlite3`) ile gelir, salt-okunur paketlenebilir ve indeksli hızlı arama sağlar. Parça-no alanı geniş olduğundan tam eşleşme + yaygın aileler için regex/prefix kalıpları (ör. `LM358*`, `1N4148`) birlikte tutulur.
- **Alternatifler**:
  - *Gömülü JSON/CSV*: Küçük veri için yeterli ama indeksleme/bulanık arama ve büyümede SQLite'a göre zayıf.
  - *Harici parça API'si (Octopart vb.)*: Çevrimdışı kararını ihlal eder — reddedildi.
- **Kapsam notu**: Katalog kapsamlı bir parça veritabanı değildir; en yaygın parça aileleri ve tüm kapsam-türleriyle başlar. Katalogda olmayan parça-no için sistem yalnızca türü + ham okunan metni gösterir (FR-009/FR-017).

## R7. Eşzamanlılık modeli (gerçek zamanlılığı korumak)

- **Karar**: Üç mantıksal akış: **(1) Yakalama iş parçacığı** (kamera kareleri), **(2) Çıkarım işçisi** (tespit + takip), **(3) UI iş parçacığı** (Qt olay döngüsü, overlay çizimi). Kareler işçiye kuyruklanır; işçi en güncel kareyi işler (geç kalınca eski kareler atlanır — "en son kare kazanır"). Sonuçlar Qt sinyalleriyle UI'ya iletilir. OCR ise ayrı, talep-üzerine bir görevdir.
- **Gerekçe**: UI'nın donmaması ve algılanan gecikmenin <0.5 sn kalması (SC-002) için ağır çıkarım UI thread'inden ayrılmalı. "En son kare kazanır" stratejisi birikmeyi önler; canlı his verir. Qt sinyal-slot iş parçacıkları arası güvenli iletişim sağlar.
- **Alternatifler**:
  - *Tek iş parçacığı*: Çıkarım sırasında UI donar — kabul edilemez.
  - *Her kare için işlem (multiprocessing)*: Kare kopyalama/IPC maliyeti; tek işçi thread + ONNX Runtime iç paralelizmi daha yalın.

## R8. Zorlayıcı koşulların ele alınışı (ışık/mesafe/hareket)

- **Karar**: Çıkarım hattında hafif **kare kalite sezgileri**: ortalama parlaklık/kontrast (ışık — FR-014), tespit kutu boyutları/sayısı (mesafe), ardışık kareler arası optik akış/farkla hareket bulanıklığı tahmini. Eşik dışıysa UI kullanıcıyı yönlendiren, engellemeyen bir ipucu gösterir.
- **Gerekçe**: Edge Cases ve FR-014, düşük kaliteli girdide yanlış işaret yerine kullanıcıyı yönlendirmeyi ister. Bu sezgiler ucuzdur (histogram/istatistik) ve gerçek zamanlı döngüde çalışabilir.
- **Alternatifler**: Ayrı bir kalite-değerlendirme modeli — gereksiz ağırlık.

## R9. Anlık görüntü dışa aktarımı

- **Karar**: Dondurulmuş kare + overlay, tek bir raster görüntüye (PNG/JPEG) **QPainter** ile birleştirilir ve Qt dosya iletişim kutusuyla kullanıcının seçtiği konuma yazılır. Uygulama içi geçmiş tutulmaz (FR-012).
- **Gerekçe**: Spec tek-seferlik dışa aktarma ister; QPainter ile overlay'i kareye gömmek platformdan bağımsız ve basittir. İşletim sistemi paylaşım entegrasyonu opsiyonel/ikincildir.
- **Alternatifler**: Uygulama içi kütüphane — spec kararıyla (Q3) reddedildi.

## R10. Paketleme ve dağıtım

- **Karar**: **PyInstaller** ile platform başına tek çalıştırılabilir/kurulum; modeller (.onnx), OCR model dosyaları ve `catalog.db` pakete gömülür.
- **Gerekçe**: PyInstaller cross-platform (Win/mac/Linux) donmuş uygulamalar üretir ve veri dosyalarını (modeller, DB) bundle'a ekleyebilir → gerçek çevrimdışı dağıtım. Python yorumlayıcısı son kullanıcıda gerekmez.
- **Alternatifler**:
  - *Briefcase (BeeWare)*: Qt entegrasyonu ve ONNX/OCR ikili bağımlılık paketlemede PyInstaller kadar olgun değil.
  - *Salt `pip install`*: Geliştirici için uygun; son kullanıcı dağıtımı için değil.

## Çözülen NEEDS CLARIFICATION özeti

| Konu | Durum |
|------|-------|
| Dil/GUI çerçevesi | Çözüldü — Python 3.11+ / PySide6 |
| Kamera erişimi | Çözüldü — OpenCV VideoCapture |
| Tespit modeli/çalışma zamanı | Çözüldü — YOLO→ONNX, ONNX Runtime (ML doğruluk riski izleniyor) |
| Takip | Çözüldü — IoU/centroid hafif takip |
| Parça-no OCR | Çözüldü — yerel PaddleOCR/EasyOCR, talep-üzerine (motor implementasyonda kesinleşir) |
| Katalog depolama | Çözüldü — gömülü salt-okunur SQLite |
| Eşzamanlılık | Çözüldü — yakalama/çıkarım/UI ayrık, "en son kare kazanır" |
| Kalite sezgileri | Çözüldü — parlaklık/kontrast/hareket istatistikleri |
| Dışa aktarma | Çözüldü — QPainter ile raster dışa aktarım |
| Paketleme | Çözüldü — PyInstaller |

**Kalan araştırma-türü açık uç** (implementasyonda deneyle kesinleşecek, planı bloke etmez): (1) PaddleOCR vs EasyOCR seçimi; (2) tespit modeli için başlangıç veri kümesi/checkpoint seçimi ve MVP sınıf kümesinin nihai listesi.
