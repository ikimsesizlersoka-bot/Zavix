# PDF referansları, Aşama 1 (2D): 01 Arayüz s.1, s.3, s.4 (Claude)

Tarih: 2026-12-13 · Dal: `test/v28` = `claude/empire` @ `1e71442` · Yedek dalı: `claude/yedek-asama1-1e2026d`

**Durum:** s.1, s.3 ve s.4 oyuna uygulandı ve testler geçti. Görsel kabul proje sahibinde, bu yüzden Aşama 1 tamamlanmış sayılmaz. s.5–9 paneller henüz yapılmadı. 3D'ye başlanmadı. Motor, ekonomi, kayıt ve sunucu kodu değişmedi. Canlı yazma kilidi kapalı.

## Yapılanlar
- **Ayarlar** (`screens.gd`):
  - Sürüm satırı ve kayıt notu simgeli koyu kutularda.
  - "Grafik Kalitesi" grubu ekran simgeli; seçili seçenek altın, diğerleri lacivert. Eski " ●" işareti kalktı.
  - Üç eylem düğmesi simgeli: kale, yenile, sunucu.
  - Panelin altında soluk kale silueti var.
  - Seçenekler, sıraları ve işlevleri aynı.
- **Sunucu hesabı** (`online_account.gd`):
  - Başlık plakası ve yuvarlak simge madalyonu.
  - (i) bilgi kutusu.
  - Simgeli alan etiketleri: Sunucu Adresi, Kullanıcı adı, Parola.
  - Parola alanında göz düğmesi (gizle/göster).
  - Hata, uyarı simgeli kırmızı şeritte gösteriliyor ("Sunucuya ulaşılamadı. Tekrar dene.").
  - Giriş yap / Hesap oluştur düğmeleri simgeli.
  - Düğüm adları ve testlerin dayandığı adlar korundu: OnlineName, OnlinePassword, OnlineStatus, OnlineLogin, OnlineRegister.
- **Kapatma düğmesi:** bütün sayfalarda kırmızı, yuvarlak ve altın kenarlı.
- **Bina adları** (s.3): Lato Heavy yazı tipi, yumuşak kalın beyaz yazı, kompakt yarı saydam siyah zemin. Yazı tipi OFL lisanslı, npm `lato-font` paketinden alındı; lisans metni `fonts/OFL_Lato.txt`.
- **Yükseltme sayacı** (s.4):
  - Saat simgesi ve SS:DD:SS (bir saatin altında DD:SS).
  - Çubuk yok.
  - Görünen hap küçük ama dokunma alanı en az 96×56.
  - Asker eğitiminde saat yerine birim simgesi kalıyor, çünkü bu bilgiyi taşıyor.
- **Simgeler:** 17 simgeyi vektör olarak ben çizdim (`app/empire/ui_art/src/*.svg`). PNG'ye `tools/shots/gen_form_icons.gd` ile dönüştürülüyor. Emoji veya geçici simge kullanılmadı.

## Testler (gerçekten çalıştırıldı)
- Tüm birim testleri: **214 çalıştı, 0 başarısız** (47.467 denetim).
- Yeni test `test_pdf01_settings_account_tags_and_timer` şunları denetliyor:
  - Simgeler ve yazı tipi yükleniyor.
  - Grafik seçenekleri: sıra, seçili renk, seçimin çalışması.
  - Ayar düğmelerinin sırası ve simgeleri.
  - Kırmızı kapatma düğmesi.
  - Göz düğmesinin gizle/göster işlevi.
  - Hata şeridi.
  - Sayaç biçimi, çubuğun olmaması, dokunma alanı.
- HTTP sunucu testleri: 12/12.
- 40 tasarım çekimi: 40 görüntü, 0 betik hatası; hepsine tek tek bakıldı.
- Mobil denetim: 15/15 OK.
- Sınır denetimi geçti (61 dosya).
- Ekran genişlikleri 320 / 360 / 390 / 720'de taşma veya kesilme görülmedi.
- **Yapılmadı:** gerçek cihazda test ve performans ölçümü.

## Referansla karşılaştırma (dürüst değerlendirme)
Karşılaştırma görüntüleri `tasarim/pdf_asama1/` klasöründe.
- **s.3–4 (bina adı ve sayaç):** referansa çok yakın.
- **s.1 (Ayarlar / hesap):** yerleşim, simgeler, renk mantığı ve hata şeridi uyuyor. Kalan farklar:
  1. **Düğmeler ve yazılar referanstan küçük.** Referansta düğmeler daha iri ve yazı daha büyük. Ortak düğme boyunu (60 px, 23 pt yazı) büyütmek bütün ekranları etkiler; ayrı bir turda ele alınmalı.
  2. **Kale silueti düz ve soluk.** Referansta boyalı ve ışıklı bir kale var; bunun için bir çizim gerekiyor (ChatGPT'den istendi, REQUESTS #72).
  3. **Pencere yerleşimi farklı.** Referansta pencere ekranın ortasında; oyunda alttan açılan pencere korundu (konum değiştirilmedi).
  4. **Ayarlar'da sol üstte "!" bilgi düğmesi var.** Referansta yok; mevcut işlev olduğu için kaldırılmadı.
  5. **Referanstaki "Yeni özellik açıldı" şeridi** oyunun kendi bildirim sistemine ait; bu çekimde o an bildirim olmadığı için görünmüyor.
- **Not:** "Orta" düğmesi eskiden beri "medium" değerini gönderiyor; profil sistemi bunu varsayılan "mid" olarak uyguluyor. İşleve dokunmadım; yalnız seçili görünüm ikisini de "Orta" sayıyor.

## Sıradaki işler
- s.1'deki 1. farkın (düğme ve yazı boyu) ortak çözümü.
- s.5–9 panelleri: Binalar, Hükümet Konağı, Araştırma, Kahramanlar, şehir arayüzü.
- Ardından proje sahibinin görsel kabulü. 3D (Aşama 2) ancak bu kabulden sonra başlar.
