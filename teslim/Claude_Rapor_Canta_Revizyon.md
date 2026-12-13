# Zero Empire: Çanta revizyonu raporu

Çanta henüz tamamlanmadı: eşyaya özgü 9 görsel eksik ve seçimli/rastgele sandık motoru yok. Görsel ve işlevsel kabul proje sahibinindir.

## 1. Kabul edilmeyen ekran büyük olasılıkla eski çanta

"Kaldırılacaklar" listesindeki ekran `test/v28` dalındaki eski çantaya ait:
- üç sütun,
- sağda sabit ayrıntı paneli,
- yatay kayan sekmeler,
- "Tümü" kategorisi,
- kart altında uzun adlar,
- açık şehir ve alt menü.

Yeni çanta yalnız `claude/canta-final` dalında. Hiçbir APK veya web sürümüne girmedi, çünkü GitHub Actions işleri başlamıyor. Bunun nedeni kod hatası değil, GitHub hesabının ödeme durumu. GitHub'ın mesajı: "recent account payments have failed or your spending limit needs to be increased". Bu durum 13.12'deki bütün çalıştırmalarda var (`test/v28` dahil).

Eski ve yeni çantanın karşılaştırması: `tasarim/canta_r2/k00_eski_yeni.jpg`.

Bu nedenle yeni çantada kaldırılacaklar listesindeki hiçbir öğe yok:
- 3 sütun yerine sabit 4 sütun.
- Sağ panel yerine açıklama kartın satırının altında.
- Sekmeler tek satırda, yatay kaydırma yok, "Tümü" yok.
- Kart altında ad yok.
- Çanta açıkken şehir, üst kaynak çubuğu ve alt menü görünmüyor.

## 2. Bu turda yapılanlar

| Talimat | Durum |
|---|---|
| Kalite renkleri gri, yeşil, mavi, mor, turuncu | Yapıldı. Hızlandırmada süreye göre (Ek 04: 1 dk gri, 5 dk yeşil, 1 sa mavi, 3 sa mor, 8 sa turuncu). Diğer eşyada motor nadirliğine göre (1 yeşil, 2 mavi, 3 mor). Ayrıntıda kalite adı yazıyor (Yaygın, Nadir…). Kural katalogdaki `quality` alanıyla değiştirilebilir. |
| Hızlandırma: çift ok ve türe özgü yardımcı simge | Afiş 5 renkte, onaylı 01 görselinden yalnız kumaş rengi değiştirildi. Tür simgesi (çekiç, kitap, miğfer) sol altta. |
| Kahraman parçaları: gerçek portre | Yapıldı. Kahramanın oyundaki gerçek portresi kullanılıyor. |
| İnce metalik altın ve bronz | Seçim köşeleri, sekme ve çerçeve çizgileri inceltildi. |
| Çift işlem koruması | Sunucu isteği sürerken ikinci istek gönderilmiyor. Sunucu ayrıca istek kimliği ve revizyonu denetliyor. Bu koruma yerel testlerle sınandı; canlı bir sunucuda denenmedi. |
| Eşyaya özgü görsel için hazır bağlantı | Teslim edilen görsel `art/empire_ui/bag_items/<eşya>.png` adıyla konduğunda kod değişmeden kullanılır. |

## 3. Eksik görseller (çalışma bu yüzden tamamlanmış sayılmaz)

Bu eşyaların depoda özgün görseli yok. Şimdilik genel bir simge gösteriyorlar:
- `xp_s`, `xp_m`, `xp_l` (deneyim kitapları)
- `skill_book`
- `hero_key`, `hero_key_adv`
- `office_key`
- `gear_mat`
- `ruler_mat`

Ek olarak:
- Hızlandırma tür rozetleri mevcut sekme simgelerinden alındı. Özgün küçük simge istendi.
- Araştırma Notu araştırma hızlandırması afişiyle gösteriliyor.

Bu görseller ChatGPT'den istendi (REQUESTS #78). Liste bir testte sabitlendi, böylece eksik görsel gözden kaçmaz.

## 4. Motor gerektiren, bekleyen işler (ChatGPT alanı, REQUESTS #77–78)

- Seçimli sandık.
- Rastgele sandık ve çıkma oranları.
- Türe ve kaliteye özgü sandıklar.
- Okunmamış eşya durumunun sunucuda tutulması.

Oyunda yalnız sabit içerikli sandık var. Tekli ve toplu açma (miktar ve Maks.) çalışıyor. Şartname gereği sahte veriyle düğme eklenmedi.

## 5. Testler (gerçek oyun, yerel)

| Denetim | Sonuç |
|---|---|
| Tam paket | 231 test, 0 başarısız, 48.858 denetim |
| Çanta testleri | 15 test, 166 denetim (A01–A12 ve kalite/görsel testi) |
| Sunucu HTTP testi | 12/12 |
| Mobil denetim | 15/15 |
| 40 tasarım çekimi | 0 taşma |
| Çanta görüntüleri | 320×640, 360×800, 390×844'te 23'er görüntü, 0 taşma |
| Alan sınırı denetimi | geçti |

Ayrıca:
- Gerçek cihazda performans ölçülmedi.
- GitHub CI ödeme nedeniyle çalışmadığı için ortak dala birleştirme yapılmadı.

## 6. Dal ve geri dönüş

- Dal: `claude/canta-final`
  - `ce02f47`: yeni çanta
  - `f7fd59a`: bu revizyon
- `test/v28` dalı değişmedi; eski sürüm orada korunuyor.
- `main` dalına ve canlı sisteme dokunulmadı.

## Görüntüler (`tasarim/canta_r2/`)

| Dosya | İçerik |
|---|---|
| `k00_eski_yeni.jpg` | Eski çanta ve yeni çanta |
| `k01_ana_referans_oyun.jpg` | Ek 01 ile oyun |
| `k04_hizlandirma.jpg` | Ek 04 ile hızlandırma ızgarası |
| `k02_k03_ozet.jpg` | Ek 02–03 ile özet pencereleri |
| `k05_k06_animasyon_bos.jpg` | Ek 05–06 ile animasyon ve boş kategori |
| `k07_sandik_nokta_diger.jpg` | Sandık, kırmızı noktalar, Donanım ve Diğer (eksik görseller görünür) |
| `olcu_320x640.jpg` | 320 genişlik |
| `olcu_390x844.jpg` | 390 genişlik |
