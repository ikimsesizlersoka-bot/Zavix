# Premium V2 (PNG) arayüz entegrasyonu: rapor (Claude)

Tarih: 2026-12-13 · Dal: `test/v28` = `claude/empire` @ `1e2026d`

**Durum:** V2 kiti ortak temaya bağlandı; testler geçti. Görsel kabul proje sahibinde, bu yüzden aşama tamamlanmış sayılmaz. 3D'ye başlanmadı. Motor, ekonomi, kayıt ve sunucu kodu değişmedi. Canlı yazma kilidi kapalı.

## Yapılanlar
- **Kit:** 21 PNG, README ve manifest `art/empire_ui/premium_v2/` altına alındı. Dosya özetleri (sha256) manifestle aynı. Dosyalar küçültülmedi; içe aktarma kayıpsız.
- **Öncelik:** V2 → V1 → önceki çizim. Bir dosya eksikse o parça bir alt katmana düşer ve eksik listesine yazılır (şu an eksik yok).
- **Bağlanan parçalar** (yalnız ortak tema dosyalarında, ekran başına ayar yok):
  - Bütün düğmeler (yeşil, mavi, kırmızı, altın/seçili sekme, gri/devre dışı, lacivert).
  - Pencere ve kart çerçeveleri.
  - Taçlı başlık plakası.
  - Üst kaynak/güç/seviye hapları.
  - Bütün yuvarlak düğmeler (profil, başarım, ayar, !, ✕).
  - Giriş alanları.
  - Alt menü kalkanları.
- **Yeni çizim sınıfı `ZEmpNineBox`.** Godot'un hazır kutusu dokunun köşelerini hep tam boyda çiziyor. Bu yüzden alçak ya da dar düğmede (46 px "Ödülü Al", 52×44 −/+, 28 px "+") altın/renkli dolgu tamamen kayboluyordu. Yeni sınıf:
  - Dokunun saydam kenarını kırpar; görünen düğme dokunma alanıyla aynı olur.
  - Dar denetimde köşeleri orantılı küçültür. Kenarlar yükseklikte en çok %60, genişlikte %50 yer kaplar, dolgu her zaman görünür.
  - Küçük çizimde kaliteli küçültülmüş kopya kullanır; kaynak çözünürlük düşürülmez.
  - Yuvarlak düğmeyi oranını koruyarak çizer.
  - Başlık plakasında yan süsleri ve tacı sabit tutar, yalnız aradaki dolguyu uzatır. Taç pencerenin üstüne taşar.
  - Alt menü kalkanında da uçlar sabit kalır.
- **Okunurluk düzeltmeleri** (yalnız V2 açıkken):
  - V2 altın dokusu koyu ve desenli; koyu yazı okunmuyordu. Altın düğmede ve seçili sekmede yazı açık renk, koyu konturlu yapıldı.
  - Çerçevenin köşe süsleri yazıya biniyordu; çerçeve iç payı 16/14'ten 24/20'ye çıkarıldı.
  - Seçili alt menü kalkanı parlak, diğerleri koyu yapıldı. İlk denemede fark zayıftı, düzeltildi.
  - Profil portresi süslü halkanın içine alındı.
- **Değişmeyenler:** seçenekler, sıralar, konumlar ve işlevler. Bunu yeni test de denetliyor: alt menü sırası ve Ayarlar seçenekleri.

## Testler (bu makinede çalıştırıldı)
| Test | Sonuç |
| --- | --- |
| Godot tam paket | 213 çalıştı, 0 başarısız, 0 SCRIPT ERROR |
| Yeni test `test_premium_v2_kit_is_wired_and_scales_without_squashing` | geçti |
| HTTP / sunucu | 12/12 |
| 40 tasarım çekimi | 40/40, 0 hata; hepsine tek tek bakıldı (`v2_40cekim_*.jpg`) |
| Mobil denetim | 15/15 OK |
| Sınır denetimi | geçti |

Gerçek cihazda test edilmedi. Performans ölçülmedi: her V2 kutusu 9 çizim çağrısı yapıyor ve gerçek cihaz ölçümü gerekiyor.

## Görüntüler (`teslim/tasarim/premium_v2_pilot/`)
Hepsi düzenlenmemiş Godot çekimi; aynı kayıt dosyasından açıldı. Kaynak sayıları ve saat, çekimler arasındaki süre kadar farklı olabilir.

| Dosya | İçerik |
| --- | --- |
| `k3_*_360.jpg`, `k3_*_720.jpg` | Eski / V1 / V2 yan yana. Ekranlar: Şehir HUD, Ayarlar, Sunucu hesabı normal ve hata, Profil, VIP, Ordu, seçili alt menü. |
| `v2_320_7ekran.jpg`, `v2_390_7ekran.jpg` | 320×640 ve 390×844 kontrolü. Taşma ya da kesilme görülmedi. |
| `v2_durumlar.png` | Her renkte normal / üzerinde / basılı / devre dışı; küçük −; giriş alanı normal / odak / salt okunur; haplar; plaka. |

## Açık kalanlar (dürüst durum)
1. **28 px "+" düğmesi.** Kitte küçük rozet yok; 9 dilimli düğme bu boyda ince yeşil bir şeride dönüşüyor.
2. **Alt menü zemini ve ödül yuvası.** V2'de karşılıkları yok; V1 dokusu kullanılıyor.
3. **Dar ekranda başlık plakası.** 320 px ekranda taçlı plaka Ordu afişinin üst kısmına biniyor.
4. **360 px'te altın düğme yazısı.** Altın düğmedeki açık yazı 360 px çekimde küçük kalıyor; 720'de rahat okunuyor. Gerçek telefon çözünürlüğü daha yüksek olsa da cihazda bakılmalı.
5. **Eksik bina resimleri.** Görevler ve İşçi atama listelerinde "◇" kutular var. Bunlar V2'den bağımsız, daha önce kayıtlı bir eksiklik: Adliye, Yemekhane gibi binaların resmi yok (REQUESTS #45). Tamamlanmış gösterilmiyor.
6. **Onaylanan tasarımla karşılaştırma.** Referans tasarım görselleri bu teslimde yoktu. Karşılaştırma eski ve V1 ekranlarla yapıldı; onaylanan referansla birebir karşılaştırmayı proje sahibi yapmalı.
