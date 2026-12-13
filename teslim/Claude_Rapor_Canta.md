# Zero Empire: Çanta raporu

Görsel kabul proje sahibinindir. Bu rapor "tamamlandı" demiyor. Yapılanları, test sonuçlarını ve açık kalan işleri ayrı ayrı yazıyor.

## Dal ve commit
- Depo: `zero-empire-godot`
- Dal: `claude/canta-final`
  - Başlangıç noktası: `test/v28` @ `7ab45ce`
  - Son commit: `ce02f47`
- `test/v28` ile birleştirme yapılmadı. Şartname yeşil CI olmadan birleştirmeyi yasaklıyor, GitHub'da bu dal için CI çalışması da görünmüyor.
- `main` dalına ve canlı sunucuya dokunulmadı. Canlı yazma kilidi kapalı.
- Geri dönüş: `test/v28` dalı değişmedi. Çanta değişikliği yalnız bu dalda duruyor.

## Uygulananlar (şartname maddeleri)

### Ekran ve kategoriler
- Dikey tam ekran. Sol üstte geri oku, sağ üstte özet simgesi. Başlığa dokunmak çantayı kapatmaz.
- Tek satırda 5 sekme: Kaynaklar, Hızlandırma, Sandıklar, Donanım, Diğer. "Tümü" sekmesi ve yatay kaydırma yok. "Hızlandırma" sığmazsa iki satıra bölünür.

### Kartlar ve sıralama
- Her ölçüde sabit 4 sütun. Kartlar eşit boyda ve kare.
- Değer veya süre kartın üstünde (500, 5K, 2,5K, 1 dk, 1 sa). Adet sağ altta. Kartta uzun ad yok.
- Sıralama tür grubuna göre, grup içinde sayısal olarak artan. Eşitlikte katalog sırası kullanılır, metne göre sıralanmaz.
- Yalnız sahip olunan eşyalar görünür. Aynı eşya tek kartta toplanır. Adedi 0 olan kart kalkar ve boşluk kapanır.

### Seçim ve kullanım
- Seçili kartın dört köşesinde altın işaret var.
- Açıklama, kartın satırının hemen altında tam genişlikte açılır. Pencere ve bulanıklık yok, aynı anda tek açıklama açık olur.
- Aynı karta tekrar dokunmak açıklamayı kapatır. Kategori değişince seçim sıfırlanır.
- Kaynak paketi ve sandıkta şu denetimler var:
  - miktar 1'den başlar;
  - −, +, kaydırıcı ve Maks.;
  - seçilen / sahip olunan adet;
  - canlı önizleme (miktar × birim ödül);
  - Kullan veya Aç düğmesi.
- Hızlandırma kartında Kullan düğmesi yok. Hızlandırmalar ilgili işlemin Hızlandır penceresinden kullanılır.
- Depo kuralları aynen korundu:
  - dolu depoda Kullan kapalı;
  - sığmayan kısım önceden yazılır;
  - "Sığanları kullan (n)" seçeneği var;
  - yalnız kaynak kaybolacaksa onay sorulur, olağan kullanımda ikinci onay yok.

### Animasyon
- Kazanç animasyonu yalnız motor veya sunucudan başarı sonucu geldikten sonra oynar. Başarısız işlemde ne adet düşer ne animasyon oynar.
- Düğmede kısa parlama olur. Gerçek ödül görseli ve yeşil "+5.000 Gıda" yazısı yaklaşık 0,55 saniyede yukarı çıkar.
- Çanta kapanmaz.

### Özet
- Bulanık arka plan üstünde ortalanmış küçük pencere, sağ üstte X. Salt okunur.
- Kaynaklar sekmesi her kaynak için "Çantada" ve "Toplam" (depo + çanta) gösterir. Sandıklar toplama dahil değildir, bu not ekranda yazılı.
- Hızlandırmalar sekmesi dört türü gösterir: Genel, İnşaat, Araştırma, Eğitim.
  - Gün / Saat / Dakika birimleri arasında geçiş var. Saniye kaybolmaz.
  - Araştırma toplamına Araştırma Notu (10 dk) dahildir.

### Geri, sıfırlama ve bildirim
- Geri tuşu sırası: önce özet, sonra açıklama, en son çanta.
- Çanta kapanıp yeniden açılınca Kaynaklar sekmesi, en üst konum ve seçimsiz başlar.
- Özet açılıp kapandığında kategori ve seçim korunur.
- Yeni eşya için alt menü çantasında, kategori sekmesinde ve kartta küçük kırmızı nokta görünür. Sayı ve yazı yoktur. Durum hesap başına kalıcıdır.

### Diğer maddeler
- Boş kategori: deri çanta görseli ve "Bu kategoride henüz malzeme bulunmuyor."
- Alt menüde çantanın seviye kilidi yok.
- Tek kartta 50.000 adet gösterilebilir.

## Testler (gerçek oyun, yerel)

| Denetim | Sonuç |
|---|---|
| Tam test paketi | 230 test, 0 başarısız, 47.970 denetim |
| Çanta kabul testleri A01–A12 | 11 test, 103 denetim, hepsi geçti |
| Eski çanta testleri | 6 test yeni yapıya taşındı, amaçları korundu |
| Sunucu HTTP testi | 12/12 |
| Mobil denetim | 15/15 |
| 40 tasarım çekimi | 0 taşma |
| Alan sınırı denetimi | geçti (29 dosya) |

- A13 (performans) gerçek cihazda ölçülmedi.
- A14 (gerileme) tam paketle karşılandı.
- GitHub CI bu dalda çalışmadı.

## Ekran görüntüleri (`teslim/tasarim/canta/`)

### Referansla karşılaştırma
| Dosya | İçerik |
|---|---|
| `c01_ana_referans_oyun.jpg` | Ek 01 ile oyun yan yana |
| `c02_ozet_kaynak.jpg` | Ek 02 ile kaynak özeti |
| `c03_ozet_hiz.jpg` | Ek 03 ile hızlandırma özeti |
| `c04_hizlandirma.jpg` | Ek 04 ile hızlandırma ızgarası |
| `c05_animasyon.jpg` | Ek 05 ile kullanım animasyonu |
| `c06_bos.jpg` | Ek 06 ile boş kategori |
| `c00_once_sonra.jpg` | Eski çanta ve yeni çanta |

### Oyun çekimleri (360×800)
| Dosya | İçerik |
|---|---|
| `b01_b04_kaynak_hizlandirma_360x800.jpg` | B01–B04 |
| `b05_b06_ozet_360x800.jpg` | B05–B06 |
| `b09_b07_animasyon_bos_360x800.jpg` | B07, B09 |
| `b08_b10_b11_sandik_nokta_diger_360x800.jpg` | B08, B10, B11 |

### Diğer ölçüler
- `olcu_320x640.jpg`
- `olcu_390x844.jpg`
- 720×1600 çekimleri 360×800 ile aynı mantıksal ölçüdedir.

## Açık kalanlar (REQUESTS #77)

### Motor ve sunucu (ChatGPT alanı)
- Seçimli sandık ve rastgele sandık yok. Bunlar için motor ve sunucu desteği gerekiyor. Sabit sandık çalışıyor.
- Okunmamış eşya durumu şimdilik cihazdaki hesap dosyasında tutuluyor. Cihazlar arası tutarlılık için sunucu alanı gerekiyor.
- İyileştirme hızlandırması oyunda yok.
- Tek komutta en çok 10.000 adet kullanılabiliyor. Bu sınırın bilerek konup konmadığı onay bekliyor.

### Proje sahibi kararı
- Kalite renkleri: motorda 3 nadirlik var ve yeşil "yaygın" seviyesinin karşılığı yok.
  - Şu anki eşleme: Nadir = mavi, Destansı = mor, Efsanevi = turuncu.
  - Bu yüzden Ek 01'de yeşil görünen kaynak paketleri oyunda mavi.
  - Yeni nadirlik uydurulmadı. Karar proje sahibinde.

### Geçici görseller (son sayılmaz)
- Hızlandırma tür rozetleri.
- Mavi hızlandırma kartı (mor karttan renk kaydırma).
- Donanım malzemeleri, deneyim kitapları, anahtarlar ve yetenek kitabı genel hazine simgesi kullanıyor.
- Alt menü çantası ve boş kategori çantası Ek 06'dan kesildi.
- Özet ve geri simgeleri kodla çizildi.
- Özgün görseller ChatGPT'den istendi.

### Diğer notlar
- Eski çanta kodu silinmedi, artık çağrılmıyor.
- Ek 01'deki süslü başlık çerçevesi uygulanmadı. Şartname md. 16'daki düz renk teması (#222E40 / #E4D7BC) uygulandı.
- Kahramanlar bölümüne geçilmedi.
