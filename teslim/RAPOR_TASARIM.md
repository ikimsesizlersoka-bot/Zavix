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
