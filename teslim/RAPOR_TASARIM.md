# Zero Empire — Onaylı tasarım uygulaması: teslim raporu

Tarih: 2026-12-11 · Dal: `claude/empire` → `test/v28` (commit `febb4eb`). `main`'e birleştirilmedi; canlı sunucu,
veritabanı ve oyuncu kayıtlarına dokunulmadı; `WriteGuard.LIVE_WRITES_UNLOCKED = false`.

## Yapılanlar

**Tasarım sistemi (6 referans görsele göre)**
- Lacivert / altın / bronz / parşömen renk dili; altın çerçeveler, gölge ve parlama, parşömen dokusu, 9 dilimli düğme,
  sekme, şerit, plaka, ilerleme çubuğu, kırmızı "!" rozeti. Hepsi kodla çizilir; hiçbir görsel tek parça arka plan değildir.
- Yazı tipleri: Vollkorn (başlıklar), Fira Sans Condensed (metin) — ikisi de OFL lisanslı.
- Üst çubuk: logo, avatar + Lv (Konak seviyesi), güç + yükselme oku, VIP rozeti, posta / başarım / ayarlar, 5 kaynak.
- Alt menü 8 sekme (referans sırası): Şehir, Binalar, Görevler, Kahramanlar, Ordu, Araştırma, İttifak, Çanta. Etkin sekme altın çerçeveli, kırmızı "!" rozetleri gerçek duruma göre.
- Sayfa çerçevesi: afiş + başlık plakası + "!" bilgi düğmesi + simgeli sekmeler + kaydırılan içerik + alt eylem şeridi. Modal sayfalarda "?" ve "✕".

**Sayfalar (bütün sayılar motordan; referanstaki örnek sayılar kullanılmadı)**
- Görevler: Ana / Günlük / Yan / Başarımlar. Bölüm başlığı, görev satırları (küçük resim, yeşil çubuk a/b, ödül yuvaları, Git » / Al / ✔), Bölüm Ödülü ve Günlük Sandık şeritleri.
- Ordu: Eğitim / Birlikler / Yükselt / Dizilim / Garnizon. Birim kartı (Can, Saldırı, Savunma, Hız), I–IV birlik kartları, − kaydırıcı + sayı, maliyet, süre/kapasite/ordu, büyük Eğit düğmesi, Eğitim Kuyruğu ve hızlandırma.
- Araştırma: Ekonomi / Askeri / Şehir / Gelişim. Sol ağaç (simge, Lv x/y, kilit gerekçesi), sağ ayrıntı (Lv » Lv, etki, gereksinimler ✔/✘, süre, Araştır), kuyruk.
- Vatandaş & İşçi Yönetimi: Vatandaşlar / İşçiler / Atama / Eğitim. Sayı kartları, memnuniyet, konut kapasitesi (+), işçi atama satırları (− / + gerçek atama), Yeni Vatandaş Al, İşçi Eğit, Konut Yükselt.
- Kahramanlar: Kahramanlar / Yükselt / Beceriler / Ekipman / Bağ. Büyük kart (portre, S/A/B, yıldız, Lv çubuğu, istatistikler, beceri yuvaları, ‹ ›), rol süzgeci, kahraman ızgarası.
- İttifak: referans düzeni; çevrimiçi sistem olmadığı açıkça yazılı, 6 eylem kilitli ve gerekçeli. Sahte üye/güç/sıralama yok.
- Yeni: Binalar (bütün binalar, durum, İnşa Et / Yükselt / Git), Etkinlikler, Başarımlar, VIP. Çanta, Dünya, Mağaza, Posta, Profil, Ayarlar, Fetih aynı çerçeveye alındı.

**Yeni oyun sistemleri**
- Süvari Ahırı (ayrı bina, süvari yalnızca burada), birlik hızı (ordu en yavaş birliğin hızıyla yürür),
  haftalık yerel etkinlik (5 basamak, her ödül bir kez), oyunda kazanılan VIP (satın alınmaz), Akademi'de işçi eğitimi (beceri 0–5, +%5 verim), gece bina ışıkları.
- Bina küçük resimleri oyunun onaylı 3B modellerinden üretildi (20 bina). Modeli olmayan binalar yer tutucu gösterir.

## Doğrulama
- Otomatik test: **129 test, 0 başarısız, 39.921 denetim, 0 betik hatası** (yerel). Yeni `test_empire_design.gd`: 8 sekmeli menü, 17 ekranın her iç sekmesi, Eğit / Araştır / − / + düğmelerinin gerçek motor eylemi, işçi eğitimi, etkinlik ödülü bir kez, VIP, Ahır + yürüyüş hızı, gece ışıkları, ittifak düğmelerinin kilitli olması.
- Gerçek oyun akışı: bot üretim koduyla Konak 12'ye ilerletildi, 2 saatlik üretim beklendi, gerçek eğitim emirleri verildi; 37 ekran bu durumdan çekildi (`tasarim/`). Çekimlerde betik hatası yok.
- Referans karşılaştırmaları: `tasarim/karsilastirma_1…6_*.jpg` (solda referans, sağda oyun).
- CI, web test (Render) ve APK (`test-empire-3`) durumu sohbet mesajında.

## Kalanlar / bilinen farklar (dürüst durum)
- **Grafikler**: referanstaki özel çizimler (logo, hükümdar portresi, afişler, boyalı birlik portreleri, 3B sekme/menü simgeleri, araştırma simgeleri, ittifak sancağı) henüz yok; mevcut premium simgelerle geçici karşılanıyor. 15 bina küçük resmi, Kuşatma resmi, 3 simge tamamen eksik. Tam liste: `EKSIK_GRAFIKLER.md`. Bu yüzden görüntüler referansla **birebir aynı değildir**; düzen, renk dili, bileşenler ve işlevler aynıdır.
- 13 bina modeli + Süvari Ahırı modeli (manifest onayı bekliyor), Demir Han / Yıldız / Bora portreleri eksik.
- Kuşatma birliği, Araştırma "Özel" sekmesi, kahraman "Bağ" sistemi oyun kurallarında yok: kilitli ve açıklamalı.
- Referanstaki altın külçe kaynağı yerine oyunun gerçek kaynağı (gıda) gösteriliyor.
- Çok oyunculu, çevrimiçi ittifak, sunucu tarafı hile koruması yok.
- Mobil performans gerçek cihazda ölçülmedi.

---

## Ek güncelleme — ChatGPT'nin yeni tasarımları (Hükümet Konağı, Çanta, ikon sayfası)

**Neden ChatGPT bunları oyuna uygulayamıyordu:** gönderilen görseller tek parça konsept resimlerdir. Oyunda çalışması için
her parçanın ayrı kod bileşeni (sekme, kart, çubuk, düğme, ızgara) olarak yazılması, motorun gerçek verisine ve gerçek eylemlerine
bağlanması ve simgelerin ayrı dosyalar olarak kesilmesi gerekir. Bu ek güncellemede bu yapıldı (commit `37ba918`, `test/v28`).

**Hükümet Konağı sayfası (yeni, tam sayfa)**
- Sekmeler: Genel Bakış / Yükseltme / Görevler / Yönetim / Politika (son dördü mevcut gerçek ekranları kullanır).
- Genel Bakış: bina kartı (model küçük resmi, açıklama, Lv x/30, ilerleme çubuğu, +), Şehir Gelişim Aşaması I–V (Konak 1/7/13/19/25; yalnızca gösterim gruplaması, kural değişmedi),
  Mevcut Etkiler (nüfus, işçi, ordu kapasitesi, inşa hızı, inşaat sırası — motordan), Sonraki Seviyede Açılacaklar (gerçek açılım listesi),
  Aktif Görevler, Yükseltme Gereksinimleri (✔ / Git), Yükseltme Maliyeti + süre + gerçek **Yükselt** düğmesi, İnşaat Kuyruğu.
- Şehirde Konak'a dokununca bu sayfa açılır (yıkık Konak onarımı eski akışta kaldı).

**Çanta sayfası (yeni)**
- Sekmeler: Tümü / Kaynaklar / Hızlandırmalar / Sandıklar / Savaş / Özel; 3 sütun eşya ızgarası (nadirlik çerçevesi, xN, ad), sağda seçili eşya ayrıntısı.
- Düğmeler gerçek eylem: kaynak eşyası → Kullan / Toplu Kullan; hızlandırma → "Bir işe kullan" (inşaat ekranı); kitap/parça → kahramanlar; anahtar → bina; malzeme → ekipman.
- Oyunda sandık eşyası tanımlı olmadığı için Sandıklar sekmesi boş ve bunu açıkça söyler (sahte eşya yok).

**İkon sayfası** — kullanıcının gönderdiği yüksek çözünürlüklü sayfadan kesildi (`app/empire/ui_art/`): logo, buğday/odun/taş/demir/elmas, kupa, ayarlar, kılıçlar (güç), yeşil +.
Üst çubuk artık bunlarla keskin görünüyor. Alınmayanlar: avatar ("Lv.12" resme gömülü), "VIP 4" rozeti (yazı gömülü; oyundaki VIP seviyesi dinamik),
posta ve zil (kırmızı rozet resme gömülü; rozetler gerçek duruma göre ayrıca çiziliyor), sayı rozetleri (sayılar oyundan gelir).

**Sayı biçimi**: 15.855 artık "15,9K" (eski "15.0B" milyar gibi okunuyordu); 1,2M ve G de eklendi.

**Doğrulama**: 133 test, 0 başarısız, 40.289 denetim, 0 betik hatası (yerel). 39 ekran yeniden çekildi (`tasarim/`, Konak 13 durumu).
Karşılaştırmalar: `tasarim/karsilastirma_7_hukumet_konagi.jpg`, `tasarim/karsilastirma_8_canta.jpg` (diğerleri de yenilendi).

**Referansla kalan farklar (dürüst)**
- Referanstaki örnek sayılar (2.840.650 güç, 1,2M vb.) kullanılmadı; ekranda oyunun gerçek değerleri var.
- Çanta eşya çizimleri (kaynak paketi, hızlandırma, sandık, kupon simgeleri) yok; geçici simgeler kullanılıyor. Referanstaki kupon/sandık/güçlendirme eşyaları oyun kurallarında yok.
- Konak büyük sanat görseli yok; bina küçük resmi (3B model) kullanılıyor. Sayfa afişleri referanstan farklı.
- Konak'ın kendi yükseltmesi nüfus/ordu gibi değerleri doğrudan artırmadığı için referanstaki "+1.000" farkları yerine gerçek açılımlar gösteriliyor.
- Gereksinimler ve maliyet bölümü 720×1280 ekranda kaydırınca görünüyor (referans hepsini tek ekrana sığdırıyor).

## Ek güncelleme 2 — Referanslardan birebir kesilmiş arayüz parçaları (commit 6922136, 2dc377c)

**Kullanıcı isteği:** Simgeler, resimler ve kaydırıcılar referansla aynı olsun. Düğmeler ve kaydırıcılar profesyonel görünsün. Kahraman sekmesi daha az mavi olsun. Bütün sekmeler referansla birebir olsun.

### Yapılanlar
- **Kesme aracı:** `tools/ref_extract/` eklendi. 8 referans görüntüden doku ve simge kesiyor; arka planı temizliyor; yazısız 9 dilimli doku üretiyor.
- **Düğmeler:** yeşil, altın ve mavi düğmeler artık referansın kendi dokusu. Basılı ve üzerine gelme durumları da var.
- **Sekmeler:** aktif sekme altın, pasif sekme koyu; doku referanstan. Sekme simgeleri (34 adet) referanslardan kesildi.
- **Çubuklar ve kaydırıcılar:** ilerleme çubuğu, kaydırıcı yolu, dolgusu ve topuzu referans dokusu.
- **Simgeler ve resimler:** başlık simgeleri, bina resimleri (8), birim resimleri, istatistik simgeleri, araştırma simgeleri, eşyalar, ittifak simgeleri, bölüm kartı (taçlı hükümdar ve kartal sancağı), Konak ve vatandaş büyük resimleri.
- **Üst afişler:** referanstaki kale ve manzara şeridi (720×200) her sayfa için kullanılıyor.
- **Kahramanlar sayfası:** mavi zemin kaldırıldı. Yerine parşömen kart ve koyu-altın palet geldi; beceri yuvaları referans stilinde.
- **Palet:** referansa uygun olarak daha koyu lacivert ve siyah tonlara çekildi.
- **Sağ kenar taşması:** düzeltildi. Bütün çerçeveler artık 716 px genişlikte.

### Doğrulama
- **Testler:** 133 test, 0 başarısız, 40.289 kontrol, 0 SCRIPT ERROR.
- **Tasarım çekimleri:** 39 ekran, hatasız.
- **CI:** test/v28 @ 2dc377c yeşil.
- **Web test sitesi:** yeniden yayınlandı.
- **APK:** test-empire-5 tetiklendi.
- **Karşılaştırma:** `teslim/tasarim/karsilastirma_*.jpg` (8 sayfa, referans ile oyun yan yana).

### Hâlâ birebir olmayanlar (dürüst durum)
- **Görev satırları:** Ev ve kule gibi binalar için referansta resim yok. Bu satırlarda 3B render küçük resimler gösteriliyor.
- **Yemekhane:** resmi yok, yer tutucu görünüyor.
- **Ordu:** birim kartları referanstakinden kısa. Aslanlı sancak birim kartında gösterilmiyor.
- **Konak:** aşama işaretleri kalkan değil, hap şeklinde.
- **Araştırma:**
  - Depolama, askeri ve savunma araştırma simgeleri ChatGPT'nin premium simgeleri.
  - "Özel" sekmesi eklenmedi, çünkü onaylı oyun kurallarında yok.
- **Kahraman portreleri:** referanstaki kahramanlar (Ardan vb.) oyun kadrosunda yok. Gerçek kadronun portreleri kullanılıyor.
- **Sayılar:** referanstaki örnek sayılar değil, oyunun gerçek değerleri gösteriliyor.
- **İttifak:** çevrim içi ittifak sistemi yok. Ekran bunu dürüstçe belirtiyor.
- **Gerçek cihaz:** performans ölçülmedi.

## Ek güncelleme 3 — Birebir tur 2 (commit 78be3ee)

**Kullanıcı isteği:** "Evet yap, hepsini birebir aynı yap."

### Yapılanlar
- **Üst afişler:** referansın ekranla hizalı kesitinden üretildi. Kale bandı, referanstaki gibi üst çubuğun hemen altından başlıyor.
- **Ordu:**
  - Başlık üstte, afiş çerçevenin içinde (referans düzeni).
  - Birim seçim kartları (I Piyade, II Okçu, III Süvari, IV Kuşatma) referanstan kesildi.
  - Birim kartında büyük resim ve aslanlı sancak var.
- **Bölüm başlıkları:** referanstaki ok uçlu koyu lacivert şerit. Kuyruklar (Eğitim ve İnşaat) parşömen kart oldu.
- **Konak:** Şehir Gelişim Aşaması kalkanları referanstan alındı. Geçilen aşama kahverengi, mevcut aşama lacivert ve parlak, sonraki aşamalar gri; sıradaki aşamada asma kilit var.
- **Sekmeler:** yazı boyutu ölçülerek seçiliyor; sekme adları artık kesilmiyor.
- **Görev satırları ve Konak kartı:** referans ölçülerine yaklaştırıldı.
- **ChatGPT'den çizim isteği:** `docs/REQUESTS.md` #34'e eklendi.

### Doğrulama
- **Testler:** 133 test, 0 başarısız, 40.289 kontrol, 0 SCRIPT ERROR.
- **Tasarım çekimleri:** 39 ekran, hatasız.
- **CI:** test/v28 @ 78be3ee yeşil.
- **Web test sitesi:** yayına alınıyor.
- **APK:** test-empire-6 tetiklendi. Bir önceki APK (test-empire-5) hazır.

### Hâlâ birebir olmayanlar
1. **Çizim gerekenler** (`docs/REQUESTS.md` #34): 12 binanın resmi yok (Yemekhane, Komuta Merkezi, Adliye vb.). 13 binada 3B render küçük resim var. Ayrıca kahraman portreleri ve askeri, savunma, şehir ve gelişim araştırma simgeleri gerekiyor.
2. **Oyun kuralları gereği farklı olanlar:**
   - Referanstaki örnek sayılar yerine gerçek değerler gösteriliyor.
   - Eğitim sürerken "Eğit" düğmesi pasif.
   - Kuşatma birimi oyunda yok, kilitli görünüyor.
   - "Özel" araştırma sekmesi yok.
   - Referanstaki kahramanlar kadroda yok.
3. **Yerleşim farkları:** Konak sayfası referanstan daha uzun. Yükseltme Gereksinimleri ve Maliyet bölümleri kaydırınca görünüyor.
