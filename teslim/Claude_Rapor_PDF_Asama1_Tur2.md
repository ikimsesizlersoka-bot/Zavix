# Zero Empire: PDF Aşama 1 (2D), 2. tur raporu

Tarih: 13.12.2026 · Godot dalı: `claude/empire` = `test/v28` @ `5c4b081` (ara kayıt `0cfbd01`)

**Durum:** Aşama 1 sürüyor. Görsel kabul proje sahibinde, 3D'ye başlanmadı. Bütün görüntüler gerçek Godot çekimidir (Linux, xvfb, OpenGL 3). Gerçek telefonda deneme yapılmadı.

## 1. REQUESTS #72 grafik teslimi

- **Dosyalar:** 16 PNG, OKU_BENI ve manifest `art/empire_ui/request72/` klasörüne kopyalandı. sha256 değerleri manifestle eşleşti. Eski dosyaların hiçbiri silinmedi.
- **Öncelik:** `ZEmpUI.art_tex` yalnız `fi_*` anahtarlarında önce bu klasöre bakar. Diğer anahtarlarda arama sırası değişmedi. Bunu bir test denetliyor.
- **Boyalı kale:** 96 px yükseklikte, oranı korunarak çiziliyor ve dokunmaları engellemiyor. Saydamlık gerçek çekimlerde denendi:
  - 0,38 çok soluk kaldı.
  - 0,75 seçildi; yazının üstüne binmiyor.
- **Kırmızı kapatma diski:** Disk görselden geliyor, ✕ işaretini kod çiziyor.
- **Altın düğmedeki simgeler:** Okunsun diye koyu kahveye boyanıyor.
- **Karşılaştırma görüntüleri:** `tasarim/pdf_asama1/r72_320/360/390/720.jpg`. Her birinde Ayarlar, Sunucu hesabı, bağlantı hatası ve şehir sayacı var.
- **Okunurluk:** Simgeler 24–36 px aralığında okunuyor. Ad etiketi, sayaç, kaynaklar, alt menü sırası ve dokunma alanları değişmedi.

## 2. Mobil düğme ve yazı boyları

- **Ortak düğme:** 72 px yükseklik, 27 px yazı. Oyunun mantıksal genişliği 720 px ve bu yaklaşık 360 dp'lik bir telefona denk geliyor; yani düğme ≈ 36 dp, yazı ≈ 13,5 sp.
- **En küçük yazı:** 22 px.
- **Korunanlar:** Bilgi düğmesi yerinde duruyor, pencerelerin açılma konumları değişmedi.
- **Yeni taşma denetimi** (`tools/shots/overflow_audit.gd`): ekran dışına çıkan denetimleri ve sığmayan düğme yazılarını listeler.
  - 40 çekimde 0 taşma bulundu.
  - Bulunan tek sorun Vatandaş sayfasının alt düğmeleriydi; bu düğmelerin yazısı 23 px'e indirildi.

## 3. PDF 5–9. sayfa panelleri (solda referans, sağda oyun)

| Sayfa | Görüntü | Yapılan |
|---|---|---|
| s.5 Binalar | `s5_binalar_referans_oyun.jpg` | Solda iki sütunlu bina kartları (resim, ad, seviye; kilitliyse kilit, yükseltilebilirse yeşil ok, seçiliyse altın çerçeve). Sağda ayrıntı: etkiler, gereksinimler (✔/✘), süre ve aynı eylem düğmesi. Altta inşaat kuyruğu. Sekmeler ve sıraları aynı. |
| s.6 Hükümet Konağı | `s6_hukumet_konagi_referans_oyun.jpg` | Kartta şimdiki ve sonraki değerler: vatandaş, işçi, ordu, inşaat sırası. Değerler motorun hesabından geliyor. Açılan binalar resimli gösteriliyor. Yükselt düğmesi altın ve simgeli; işlem aynı. |
| s.7 Araştırma | `s7_arastirma_referans_oyun.jpg` | Teknoloji ağacı solda, kendi içinde kayıyor. Ayrıntı sağda: simge, ad, Lv » Lv, etki adı ve değeri, gereksinimler, saat simgeli süre, Araştır düğmesi. Kuyruk altta. Sekmeler ve düğüm sırası aynı. |
| s.8 Kahramanlar | `s8_kahramanlar_referans_oyun.jpg` | Seçili kahraman altın çerçeveli. Eskiden ad kartın dışına taşıyordu, düzeldi. Süzgeç sekmeleri artık simgeli. 4 sütunlu ızgara zaten vardı. |
| s.9 Şehir kolajı | `s9_sehir_referans_oyun.jpg` | Kolajdaki küçük paneller yukarıdaki sayfalara karşılık geliyor. Alt menü için PDF'nin kendi notu: "gerçek alt menü sırası üstün gelir". Bu yüzden değişiklik yapılmadı. |

## 4. Testler (gerçekten koşuldu)

| Test | Sonuç |
|---|---|
| Tam Godot paketi | 217 test çalıştı, 0 başarısız. Çıkışta görülen ObjectDB sızıntı uyarısı önceki koşularda da vardı. |
| HTTP sunucu testleri | 12/12 |
| Mobil denetim | 15/15 |
| 40 tasarım çekimi ve taşma denetimi | 0 taşma |
| Sınır denetimi | Geçti |

Yeni testler:
- `test_request72_icons_take_priority_for_fi_keys_only`
- `test_pdf05_buildings_grid_detail_and_action`
- `test_pdf07_research_tree_left_detail_right`

Konak testi, yeni altın Yükselt düğmesine göre güncellendi.

## 5. Yapılmayanlar ve açık kalanlar

1. **"Hemen Yükselt" / "Hemen Bitir" (elmasla anında bitirme):** Oyunda böyle bir mekanik yok, eklenmedi.
2. **Binalarda "Dekorasyon", Araştırmada "Özel" sekmesi:** Oyunda yok, eklenmedi.
3. **Konak kartı:** Değer değişmiyorsa "28 » 28" yazıyor. Bu doğru bir bilgi ama referanstaki kadar çekici değil.
4. **Yemekhane resmi:** Hâlâ eksik (REQUESTS #45).
5. **Grafik kalitesi "medium/mid" tutarsızlığı:** Hata olarak kaydedildi (REQUESTS #73), düzeltilmedi. Onayla düzeltilecek.
6. **Kale silueti ve boyalı simge çalışmaları:** ChatGPT'de. Kahraman kartında beceri simgeleri sabit 4 tane değil, kahramanın gerçek becerileri kadar.
7. **Gerçek cihaz testi ve performans ölçümü:** Yapılmadı.
8. **REQUESTS kayıtları:** #74 ve #75 açıldı.

Bu turda canlı sunucuya, veritabanına, oyuncu kayıtlarına, main dalına, ekonomiye ve ChatGPT'nin `art/`, `scenes/` ve `ui/` alanlarına dokunulmadı. Tek istisna, talimat gereği `art/empire_ui/request72/` klasörüne yapılan kopyalamadır. `LIVE_WRITES_UNLOCKED` hâlâ false.
