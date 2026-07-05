# Feature Specification: Canlı Kamerayla Elektronik Komponent Tanıma

**Feature Branch**: `001-pcb-component-detection`

**Created**: 2026-07-01

**Status**: Draft

**Input**: User description: "kameradan gelen canlı görüntü ile elektronik kart üzerinden belirleyebildiği komponentleri işaretleyip ne olduğunu gösteren bir uygulama yapmak istiyorum."

## Clarifications

### Session 2026-07-01

- Q: Komponent tanıma cihazda mı yoksa bir bulut servisinde mi çalışmalı? → A: Yerel/çevrimdışı — tanıma tamamen cihazda çalışır; görüntü dışarı gönderilmez, internet gerekmez.
- Q: Komponent bilgisi (parça no., tipik işlev) nereden gelecek? → A: Gömülü yerel katalog — parça no. ve işlev bilgisi uygulamayla gelen yerel bir veri kümesinden sağlanır; tamamen çevrimdışı.
- Q: Kaydedilen anlık görüntüler için uygulama içi geçmiş/kütüphane olacak mı? → A: Hayır — kaydet/paylaş tek seferlik dışa aktarmadır; uygulama içi geçmiş tutulmaz.
- Q: Parça numarası tanıma için ölçülebilir doğruluk hedefi ne olmalı? → A: %70 — üzerindeki işaretleme okunabilir ve katalogda karşılığı olan komponentlerin en az %70'inde doğru parça numarası verilir.
- Q: Gerçek zamanlı performans hedefi hangi komponent yoğunluğuna kadar geçerli olmalı? → A: Aynı karede ~50 komponente kadar; bunun üzerinde zarif bozulma (FR-015) geçerlidir.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Canlı görüntüde komponentleri işaretleme ve etiketleme (Priority: P1)

Kullanıcı, elindeki elektronik kartı (PCB) cihazın kamerasına doğru tutar. Uygulama canlı görüntü üzerinde tanıyabildiği komponentlerin etrafına bir işaret (çerçeve/kutu) çizer ve her işaretin yanında komponentin ne olduğunu (ör. "Direnç", "Kondansatör", "Entegre / IC", "Konnektör") gösterir. Kullanıcı kartı hareket ettirdikçe işaretler görüntüye göre güncellenir.

**Why this priority**: Bu, ürünün çekirdek değeridir — canlı görüntüde komponentleri görüp tanımak olmadan uygulamanın hiçbir anlamı yoktur. Tek başına teslim edilse bile kullanıcıya değer sağlar (bir kartı kameraya tutup üzerindeki parçaların ne olduğunu görmek).

**Independent Test**: Bilinen komponentler içeren bir test kartı kameraya tutulur; uygulamanın komponentleri canlı görüntüde işaretlemesi ve doğru tür etiketini göstermesi doğrulanabilir.

**Acceptance Scenarios**:

1. **Given** kamera açık ve bir PCB görüş alanında, **When** kullanıcı kartı sabit tutar, **Then** uygulama tanıyabildiği her komponenti canlı görüntü üzerinde işaretler ve türünü metin olarak gösterir.
2. **Given** görüntüde birden fazla komponent var, **When** görüntü işlenir, **Then** her komponent ayrı ayrı işaretlenir ve etiketlenir (birbirine karışmadan).
3. **Given** kullanıcı kartı yavaşça hareket ettirir, **When** komponentin görüntüdeki konumu değişir, **Then** işaret komponenti takip eder ve etiket görünür kalır.
4. **Given** görüş alanında tanınamayan bir nesne veya boş bir yüzey var, **When** görüntü işlenir, **Then** uygulama yanlış (hayali) bir işaret çizmez.

---

### User Story 2 - Bir komponentin detayını görüntüleme (Priority: P2)

Kullanıcı, işaretlenmiş bir komponente dokunarak (veya seçerek) o komponent hakkında daha fazla bilgi görür: türü, mümkünse spesifik parça numarası/modeli (ör. "LM358"), tipik işlevi ve varsa okunabilen üzerindeki değer/işaretleme (ör. direnç değeri, IC üzerindeki metin).

**Why this priority**: Sadece "bu bir direnç" demek çoğu kullanıcı için yeterli değildir; ne işe yaradığını ve değerini görmek öğrenme ve teşhis değerini büyük ölçüde artırır. Ancak P1 olmadan anlamsızdır, bu yüzden ikinci önceliktir.

**Independent Test**: İşaretlenmiş bir komponent seçilir; uygulamanın o komponente ait bir detay görünümü (tür + açıklama + varsa okunan değer) göstermesi doğrulanabilir.

**Acceptance Scenarios**:

1. **Given** görüntüde işaretlenmiş komponentler var, **When** kullanıcı bir işarete dokunur, **Then** uygulama o komponente ait bir detay paneli açar.
2. **Given** komponent üzerinde okunabilir bir işaretleme/değer var, **When** detay açılır, **Then** uygulama okuyabildiği metni/değeri gösterir; okuyamıyorsa bunu açıkça belirtir.

---

### User Story 3 - Görüntüyü dondurma ve yakalama (Priority: P3)

Kullanıcı, canlı görüntüyü dondurabilir (freeze) veya işaretlenmiş görüntünün anlık görüntüsünü (snapshot) kaydedip paylaşabilir; böylece elini serbest bırakarak inceleme yapabilir veya sonucu başkasıyla paylaşabilir.

**Why this priority**: Kullanım kolaylığını artıran bir iyileştirmedir; çekirdek değer için zorunlu değildir, bu yüzden en düşük önceliktir.

**Independent Test**: Canlı görüntü sırasında "dondur" tetiklenir; işaretlerle birlikte durağan bir kare gösterilmesi ve bu karenin kaydedilebilmesi doğrulanabilir.

**Acceptance Scenarios**:

1. **Given** canlı görüntü işaretli komponentler gösteriyor, **When** kullanıcı "dondur"a basar, **Then** görüntü ve üzerindeki işaretler sabitlenir.
2. **Given** dondurulmuş bir kare var, **When** kullanıcı kaydet/paylaş seçer, **Then** işaretlerle birlikte görüntü kaydedilir veya paylaşılabilir.

---

### Edge Cases

- **Zayıf ışık / aşırı parlama**: Kart yeterince aydınlatılmadığında veya yansıma olduğunda uygulama tanıma güvenini düşürür ve kullanıcıyı daha iyi aydınlatma için uyarır; yanlış işaret basmaz.
- **Kartın çok uzak / çok yakın olması**: Komponentler ayırt edilemeyecek kadar küçük veya kadraja sığmayacak kadar büyük olduğunda uygulama kullanıcıyı mesafeyi ayarlamaya yönlendirir.
- **Çok kalabalık kart**: Yüzlerce küçük komponent olduğunda uygulama, canlı akıcılığı korumak için tanıdıklarını gösterir; hepsini işaretleyemezse bunu belli eder (sessizce bir kısmını atlamaz).
- **Kısmen görünen / üst üste binmiş komponentler**: Bir komponent başka bir parça veya kablo tarafından kısmen kapatıldığında uygulama düşük güvenle işaretler veya işaretlemez.
- **Bilinmeyen komponent türü**: Uygulama nesneyi bir komponent olarak algılar ama türünü belirleyemezse "Bilinmeyen komponent" olarak işaretler, yanlış tür uydurmaz.
- **Kamera izni reddedildi**: Kullanıcı kamera erişimini vermezse uygulama net bir açıklama ve izni açma yönergesi gösterir.
- **Titrek/hareketli görüntü**: Kullanıcı cihazı hızla hareket ettirdiğinde işaretlerin görüntüyle senkron kalması; senkron sağlanamıyorsa işaretlerin gecikmeli/hatalı gösterilmemesi.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Sistem cihazın kamerasından canlı görüntüyü alıp kullanıcıya gerçek zamanlı olarak göstermelidir.
- **FR-002**: Sistem canlı görüntüde bir elektronik kart üzerindeki komponentlerin konumunu tespit etmelidir.
- **FR-003**: Sistem tespit ettiği her komponentin etrafına, canlı görüntü üzerinde konumuyla hizalı bir görsel işaret (çerçeve/kutu veya vurgu) çizmelidir.
- **FR-004**: Sistem her işaretlenmiş komponentin ne olduğunu okunabilir bir etiketle göstermelidir.
- **FR-005**: Sistem, kullanıcı kartı veya kamerayı hareket ettirdikçe işaretleri ve etiketleri komponentin görüntüdeki güncel konumuna göre takip ettirmelidir.
- **FR-006**: Sistem, tanıyamadığı ya da güveni düşük olduğu durumlarda yanlış/hayali komponent işareti çizmemeli; bir nesneyi komponent olarak görüp türünü belirleyemediğinde onu "bilinmeyen" olarak işaretlemelidir.
- **FR-007**: Sistem, her tanıma için bir güven düzeyi kullanmalı ve yalnızca belirlenen güven eşiğini aşan tanımaları kullanıcıya göstermelidir.
- **FR-008**: Sistem, mümkün olan en geniş komponent türü kümesini tanıyabilmelidir — en az: direnç, kondansatör (elektrolitik ve seramik), diyot, LED, transistör, entegre (IC), konnektör, kristal/osilatör, bobin/indüktör, potansiyometre, sigorta ve yüzey montaj (SMD) parçaları. Sistem, kapsamdaki türleri zamanla genişletebilecek şekilde tasarlanmalıdır.
- **FR-009**: Sistem, bir komponenti yalnızca türüyle değil, mümkün olduğunda spesifik parça numarası/modeli (ör. "ATmega328P", "LM358", "1N4148") ile tanımlamaya çalışmalıdır. Parça numarası belirlenemediğinde en az komponent türünü göstermeli ve parça numarasının belirlenemediğini açıkça belirtmelidir.
- **FR-010**: Kullanıcı, işaretlenmiş bir komponenti seçerek türü ve tipik işlevi dahil detaylı bilgiyi görebilmelidir. *(User Story 2)*
- **FR-017**: Sistem, komponent detay bilgisini (tipik işlev açıklaması, parça no. eşleşmeleri) uygulamayla birlikte dağıtılan gömülü yerel bir katalogdan sağlamalı; detay görüntüleme internet bağlantısı gerektirmemelidir. Katalogda karşılığı bulunmayan bir parça no. için sistem yalnızca türü ve okunan ham metni gösterir.
- **FR-011**: Sistem, komponent üzerinde okunabilir bir işaretleme/değer (ör. direnç değeri, IC etiketi) varsa bunu okuyup göstermeye çalışmalı; okuyamadığında bunu açıkça belirtmelidir. *(User Story 2)*
- **FR-012**: Kullanıcı, canlı görüntüyü dondurabilmeli ve işaretlerle birlikte bir anlık görüntüyü cihazın dosya/paylaşım sistemine tek seferlik olarak dışa aktarabilmelidir. Sistem uygulama içinde bir geçmiş/kütüphane tutmaz; dışa aktarılmayan anlık görüntüler kalıcı hale gelmez. *(User Story 3)*
- **FR-013**: Sistem, kamera erişimi olmadığında veya reddedildiğinde kullanıcıya net bir açıklama ve çözüm yönergesi göstermelidir.
- **FR-014**: Sistem, tanıma kalitesini düşüren koşullarda (yetersiz ışık, aşırı yakın/uzak mesafe, aşırı hareket) kullanıcıyı düzeltici eylem için yönlendirmelidir.
- **FR-015**: Sistem, işleme yükü nedeniyle tüm komponentleri gösteremediğinde bunu kullanıcıya belli etmeli, sessizce eksik göstermemelidir.
- **FR-016**: Sistem, komponent tanımayı tamamen cihaz üzerinde (çevrimdışı) gerçekleştirmeli; kamera görüntülerini veya karelerini tanıma amacıyla harici bir servise göndermemeli ve tanıma işlevi internet bağlantısı olmadan çalışmalıdır.

### Key Entities *(include if feature involves data)*

- **Komponent (Tespit Edilen)**: Canlı görüntüde tespit edilen tek bir elektronik parça. Öznitelikleri: görüntüdeki konum/sınır (işaretin çizileceği bölge), tahmini tür, tanıma güven düzeyi, varsa okunan değer/işaretleme metni.
- **Komponent Türü / Parça Kataloğu**: Uygulamayla birlikte gelen gömülü yerel bilgi kümesi. Öznitelikleri: komponent türü adı, tipik işlev açıklaması, görsel ayırt edici özellikler ve (mümkün olduğunda) parça numarası eşleşmeleri. Tamamen çevrimdışı erişilir; detay görünümünün kaynağıdır.
- **Tanıma Oturumu / Kare**: Belirli bir andaki canlı görüntü karesi ve o karede tespit edilen komponentlerin listesi. Geçicidir; yalnızca kullanıcı dondurup dışa aktardığında cihaz dosya sistemine tek seferlik bir görüntü olarak çıkar, uygulama içinde saklanmaz.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Kullanıcı, uygulamayı açtıktan sonra bir kartı kameraya tutup ilk komponent işaretini 5 saniyeden kısa sürede görebilir.
- **SC-002**: Aynı karede ~50'ye kadar komponent bulunduğunda, işaretler ve etiketler kullanıcının algıladığı gecikme "gerçek zamanlı" hissi verecek şekilde güncellenir; kart hareketiyle işaret arasındaki gözle görülür gecikme yarım saniyeyi geçmez. ~50'nin üzerindeki yoğunluklarda FR-015 uyarınca zarif bozulma uygulanır.
- **SC-003**: Kapsamdaki komponent türleri için, uygun aydınlatma ve mesafede tutulan tipik bir kartta uygulama görünür komponentlerin en az %80'ini doğru türle işaretler.
- **SC-004**: Uygulamanın kullanıcıya gösterdiği işaretlerin en az %90'ı gerçek bir komponente karşılık gelir (yanlış-pozitif oranı %10'un altında).
- **SC-005**: İlk kez kullanan bir kullanıcı, hiçbir eğitim almadan, bir kartı kameraya tutup en az bir komponentin ne olduğunu öğrenme görevini %90 oranında ilk denemede tamamlar.
- **SC-006**: Kullanıcı, işaretli bir komponentin detayına dokunuşla 2 saniyeden kısa sürede ulaşır.
- **SC-007**: Üzerindeki işaretlemesi okunabilir ve katalogda karşılığı bulunan komponentlerin en az %70'inde sistem doğru spesifik parça numarasını verir.

## Assumptions

- **Platform**: Uygulama, bir bilgisayara bağlı kamera (web kamerası) ile masaüstü/web ortamında çalışacak şekilde tasarlanır. Genellikle kart bir çalışma tezgahında, kamera ise sabit veya yarı-sabit konumdadır. Mobil cihaz desteği v1 kapsamı dışıdır.
- **Kullanım bağlamı**: Kart, makul aydınlatmalı bir çalışma tezgahında kameranın görüş alanına yerleştirilir; kullanıcının iki elini serbest bırakabildiği masa üstü bir kurulum varsayılır.
- **Hedef kullanıcı**: Elektronik öğrencileri, hobiciler, teknisyenler ve mühendisler; komponent türü hakkında temel farkındalığı olabilir ama kesin tanı için uygulamaya güvenir.
- **Bağlantı**: Tanıma tamamen cihaz üzerinde (çevrimdışı) çalışır; kart görüntüleri cihazdan dışarı gönderilmez ve tanıma için internet bağlantısı gerekmez (bkz. Clarifications, FR-016).
- **Kapsam sınırı (v1)**: Devre şeması çıkarımı, netlist üretimi veya komponentler arası bağlantı/iz (trace) analizi v1 kapsamı dışıdır; odak tekil komponentlerin tespit ve etiketlenmesidir.
- **Tanıma modeli (harici bağımlılık)**: Komponentleri tespit/sınıflandıran yapay zeka modeli **ayrı bir projede** geliştirilip teslim edilir; bu ürün onu gömülü bir bileşen olarak tüketir. Modelin eğitimi, veri toplama/etiketleme ve doğruluk optimizasyonu bu spesifikasyonun kapsamı dışındadır. Model doğruluğuna bağlı başarı kriterleri (SC-003), teslim edilen modelin kalitesine tabidir.
- **Gizlilik**: Kamera görüntüsü kullanıcının kontrolündedir; anlık görüntüler yalnızca kullanıcı kaydet/paylaş dediğinde kalıcı hale gelir.
