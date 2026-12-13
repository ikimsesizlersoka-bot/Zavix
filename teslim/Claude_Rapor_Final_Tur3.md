# Claude: final geliştirme, 3. tur

Commit'ler `claude/empire` ve `test/v28` dallarında:
- `b5bddf9`: öğretici 7–10 ve bildirim önceliği.
- `4533f17`: Ordu, emoji, İttifak, Fetih, çift dokunma.
- `9f7d63d`: A3 arayüzü.

Kayıtlar: REQUESTS #64–66. Ekran görüntüleri: `teslim/tasarim/final_tur3/`. Bunlar gerçek oyun çıktısıdır (xvfb, 720×1280).

## Başarılı (yerelde çalıştırıldı)
- Godot tam test: 205 çalıştı, 0 başarısız, 46.825 denetim.
- HTTP sunucu testleri: 9/9. Gerçek loopback sunucuyla şehir, ittifak, arena ve dünya denendi.
- 40 tasarım çekimi alındı. Mobil denetim 15/15 OK.
- Ordu ekranları ortak kart standardında:
  - Birlikler: simgeli özet ve birlik kartları; her kartta Eğit düğmesi var.
  - Yükselt: I–V kademe rozetleri, kilit simgesi, Git düğmesi.
  - Garnizon: doluluk çubuğu, muhafız dağılımı, Muhafız ata düğmesi.
  - Dizilim: kahraman portreleri çerçeveli.
- Arayüz yazılarında emoji kalmadı: 🔒, ⚔, ⚠ ve 👑 yerine çizim simgeleri kullanılıyor. Bunu bir test denetliyor.
- İttifak (çevrimdışı): 6 alt sekmenin hepsi aynı "ittifak yok" sayfasını açıyordu, yani sahte düğmeydi. Sekmeler kaldırıldı. Çevrimiçi yol değişmedi.
- Fetih: başlık kartı ve ödül yuvalı bölüm kartları eklendi.
- Pencere denetimi: 16 ekranın her biri açılıp geri tuşuyla şehre dönüyor, iç sayfadan geri üst sayfaya dönüyor, şehirde geri tuşu güvenli. Çift dokunmada yeşil, kırmızı ve tamamlama düğmeleri 400 ms içindeki ikinci basışı işlemiyor.
- A3 arayüzü:
  - İlk eşitleme bağlantı hatası verirse aynı istek yeniden deneniyor.
  - Eşitleme beklenirken komut gönderilmiyor.
  - Oturum düşerse çevrimdışı kayda güvenli dönüş öneriliyor. Sunucu verisi yerel kayda yazılmıyor.
- Kahraman portreleri: 16 kahramanın 16'sının dosyası var.

## Başarısız
- Yok.

## Doğrulanmamış
- GitHub CI: ödeme ya da harcama sınırı nedeniyle işler başlamıyor.
- Gerçek cihaz, FPS ve bellek ölçümü yapılmadı. İmzalı APK için `DEBUG_KEYSTORE_BASE64` eksik.
- Web test sitesi güncellenmedi; yayındaki sürüm hâlâ web-local-184. Yayın için sahibin onayı gerekiyor.

## Kalan işler
- **Ortak:**
  - Çevrimiçi giriş ve yeniden giriş ekranı.
  - Yerel kayıt ile sunucu kaydının uzlaştırılması.
  - Sınır denetimi betiği ve sahiplik tablosu kararı.
- **Sahip:**
  - CI ödemesi.
  - APK imza anahtarı.
  - Kuşatma birimi kararı.
  - "Pazarda 5 takas yap" başarımı mevcut pazara bağlı. Pazar kararı gereği dokunulmadı.
- **Grafik aşaması (en son):**
  - 12 bina modeli. Yemekhane gibi binalar hâlâ yer tutucuyla görünüyor.
  - `bld_*` bina görselleri.
  - Eksik `tech_*` simgeleri.
