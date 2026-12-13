# Claude: 4. tur (A3 giriş birleştirmesi)

`test/v28` = `claude/empire` = **259d351**. ChatGPT'nin `test/final-a3-login` @ e78917f dalı ileri sarma ile alındı. Ayrıntılar REQUESTS #68'de.

## Başarılı (yerelde çalıştırıldı)
- Godot tam test: 211 çalıştı, 0 başarısız, 46.885 denetim.
- HTTP testleri 12/12. Oturum testleri 3/3.
- Gerçek loopback sunucusuyla uçtan uca giriş ekranı denemesi 11/11. Denenen adımlar:
  - Hesap oluşturma ve şehrin bağlanması.
  - Aynı adla ikinci hesap: ACCOUNT_EXISTS hatası.
  - Oturum düşmesi ve yanlış parola.
  - Yeniden giriş ve güncel snapshot.
  - Çıkış ve yerel kayda dönüş. Parola kayıtta yok.
- 40 tasarım çekimi alındı. Mobil denetim 15/15 OK.
- Bulunan ve giderilen hata: ChatGPT'nin `tests/unit/test_empire_gpt_a3_sync.gd` dosyası derlenmiyordu, çünkü assert çağrılarında zorunlu mesaj argümanı eksikti. Bu yüzden bütün test paketi başlamıyordu. Yalnız mesaj argümanları eklendi; commit'te `Boundary-Exception` var.
- Giriş arayüzü: Ayarlar → Sunucu hesabı (test).
  - Giriş, hesap oluşturma, yeniden giriş, çıkış ve çevrimdışı kayda dönüş çalışıyor.
  - Sonucu belirsiz bir komut varken çevrimdışına dönülemiyor.
  - Sunucuyla eşitleme yalnızca salt okuma isteği bekliyorsa bu istek bırakılabiliyor.
- Sınır betiği yeniden yazıldı. Sahte ihlal ve açık canlı yazma kilidi senaryolarında hatayı yakaladı; geçerli teslimleri geçirdi.

- Web test sitesi yayında: **web-local-217** (test/v28 @ 259d351). Render dağıtımı `dep-dceu6dqfngtc73eptn20` "live"; sunucu günlüğü: "Hazır: 14 dosya … sürüm web-local-217 259d351…". Yerel denetim: çerezsiz istek giriş sayfasına düşüyor, oyun dosyaları 401; doğru parola 303 ve ardından 200; yanlış parola 401. Önceki sürümün yedeği `web-test-site-yedek-184` dalında (17b1163).

## Başarısız
- Yok.

## Doğrulanmamış
- CI (GitHub ödemesi).
- Gerçek cihaz ve imzalı APK.


## Sırada
- İşlevsel doğrulama tamamlandı.
- Grafik aşaması:
  - 12 bina modeli.
  - `bld_*` bina görselleri.
  - Eksik `tech_*` simgeleri.
