# Premium V1 2D pilotu: entegrasyon raporu (Claude)

Tarih: 2026-12-13 · Dal: `test/v28` = `claude/empire` @ `a951565` (taban `c0d6242`, ChatGPT `test/final-ui-skin` ileri sarmayla birleştirildi)

**Durum: pilot. Görsel kabul proje sahibinde; bu aşama tamamlandı sayılmaz.** 3D'ye başlanmadı. Motor, ekonomi, kayıt ve sunucu kodu değişmedi. Canlı yazma kilidi kapalı kaldı.

## Ne yapıldı
- 16 SVG dokusu yalnızca ortak tema dosyası `app/empire/skin.gd` (`ZEmpSkin`) üzerinden bağlandı. Ekran başına ayar yapılmadı.
  - Bağlananlar: düğmeler (6 renk, seçili sekme = altın), çerçeve, başlık plakası, HUD hapları, yuvarlak düğmeler, alt menü (öğe, seçili öğe, zemin), normal ödül yuvası.
  - Giriş alanlarına (LineEdit) kit dokusu ve ince altın odak çerçevesi verildi.
- Seçenekler, sıra, konumlar, düğme boyları, içerik payları ve işlevler aynı kaldı.
- Geri dönüş: `ZEmpSkin.premium = false` önceki çizime döner. Dosya eksikse o öğe eski çizime düşer ve eksik listesine yazılır (şu an eksik yok).
- Ölçek düzeltmesi:
  - Sorun: README'deki kenar payları 1x dokuya göre. 44–52 px'lik −/+ ve "Ödülü Al" düğmelerinde bu paylar köşeleri eziyordu.
  - Çözüm: düğme dokusu 0.75 ölçekte, hap dokusu 0.7 ölçekte kullanılıyor.
- HUD'daki 28 px yeşil "+" düğmesine uygun doku kitte yok; o düğme eski parlak çizimde kaldı.

## Testler (bu makinede çalıştırıldı)
| Test | Sonuç |
| --- | --- |
| Godot tam paket | 212 çalıştı, 0 başarısız (48.536 denetim), 0 SCRIPT ERROR |
| Yeni test `test_premium_v1_kit_is_wired_with_fallback` | 83 denetim, geçti |
| HTTP / sunucu | 12/12 |
| 40 tasarım çekimi | 40/40, 0 SCRIPT ERROR |
| Mobil denetim | 15/15 OK |
| Sınır denetimi | geçti |

Gerçek cihazda test edilmedi. Performans ölçülmedi.

## Görüntüler (`teslim/tasarim/premium_v1_pilot/`)
Hepsi düzenlenmemiş, oyun içi Godot çekimi. Eski ve yeni çekimler aynı kayıt dosyasından açıldı; kaynak sayıları ve saat, çekim arasında geçen süre kadar farklı olabilir.
- `cmp_*_360.jpg`: 360×800, solda eski, sağda yeni. Ekranlar: Şehir HUD + alt menü, Ayarlar, Sunucu hesabı, Sunucu hesabı hata (+ odak), Profil, VIP, Ordu.
- `cmp_*_720.jpg`: aynı ekranlar 720×1600'de (ayrıntı için).
- `yeni_320_6ekran.jpg`, `yeni_390_6ekran.jpg`: 320×640 ve 390×844 kontrolü. Taşma ya da kesilme görülmedi.
- `durumlar_dugme_alan.png`: her renk için normal / üzerinde / basılı / devre dışı; küçük −; giriş alanı normal / odak / salt okunur; haplar; yuvarlak düğme; yuva; plaka.

## Benim gözlemim (kabul değil)
**İyileşenler:**
- Giriş alanları artık görünür kutular.
- Çerçeve ve başlık plakası daha işlenmiş görünüyor.
- Alt menü ve haplar tutarlı.
- Dokuz dilimde ezilme yok (0.75/0.7 ölçekten sonra).

**Zayıflayanlar (ChatGPT'ye revizyon isteği, REQUESTS #70):**
1. Küçük yeşil "+" için rozet dokusu gerekli.
2. Ana eylem düğmeleri (yeşil "Eğit", "Giriş yap") ve tehlikeli eylem düğmeleri (kırmızı "Yeni oyuna başla", VIP) koyu ve mat; eskisi kadar öne çıkmıyor.
3. Seçili sekme ile seçili olmayan sekme arasındaki fark küçük boyda zayıf.
4. Alt menüdeki bordo neredeyse siyah görünüyor.
5. Gri (devre dışı) düğme ile lacivert düğme neredeyse aynı.
6. `.svg.import` dosyaları ChatGPT'nin `art/` alanında; onun dalında eklenmeli. Godot içe aktarmada bunları kendisi üretiyor.
