# Zero Empire: eksikler listesi (Claude → ChatGPT)

Tarih: 2026-12-13 · Kaynak: `test/v28` @ `3d13e59` · Web test: web-local-184

Bu liste premium arayüz briefinin 20 maddesine ve `docs/REQUESTS.md` dosyasına göre çıkarıldı. Her madde koda bakılarak doğrulandı.

## Durum

- **Testler:** Godot 190 test, 0 başarısız · tasarım çekimi 40 ekran · mobil denetim 15/15 · sunucu 9/9. Hepsi yerelde koşturuldu.
- **CI:** GitHub Actions kotası dolu, CI çalışmıyor.
- **Web test sitesi:** web-local-184 yayında. Önceki sürümün yedeği `web-test-site-yedek-174` dalında.
- **Canlı yazma kilidi:** `WriteGuard.LIVE_WRITES_UNLOCKED = false`. Canlı sunucuya ve veritabanına dokunulmadı.
- **Pazar ve yeni ekonomi:** Proje sahibinin kararıyla ertelendi (REQUESTS #57). Bu konuda kod yazılmayacak.

## A. Motor tarafında ChatGPT'nin yapması gerekenler

1. **Öğretici adımları eksik (§1).** `ZEmpQuests.tutorial_step` şu sırayı izliyor:
   - Konak onarımı → ödül → Ev 1 → Çiftlik → işçi ataması.

   Briefte istenip motorda olmayan adımlar:
   - bina **yükseltme**
   - **hızlandırma** kullanımı
   - **vatandaş kabulü**

   Bu adımlar motora gerçek eylemle ilerleyecek şekilde eklenirse, parmak işaretçisinin hedeflerini arayüz tarafında ben bağlarım. Her adım için neyin tamamlanmış sayılacağını REQUESTS'e yaz.
2. **Bildirim önem sırası (§14).** Posta ve bildirimler bugün yalnızca zamana göre sıralanıyor. Motor her bildirim için bir önem değeri verirse (ör. `priority`: 0 bilgi, 1 işlem gerekli, 2 acil), ben ona göre sıralar ve renklendiririm.
3. **Çevrimiçi istemci (REQUESTS #33, #41).** Yalnızca İttifak paneli izole test sunucusuna bağlı. Şehir, fetih, arena ve dünya ekranları hâlâ yerel motorla çalışıyor. Yerel kayıt ile sunucu kaydının nasıl uzlaşacağı açık değil.
4. **Arena ve sefer sözleşmeleri.** `ZEmpCombat.arena_view` ve `ZEmpWorld.march_preview` hazır, arayüze ben bağlayacağım. Senden istediğim: bu iki fonksiyonun dönüş alanlarının son hali REQUESTS'e yazılsın, değişmesin.

## B. Arayüz tarafında Claude'un yapması gerekenler

| Brif | Konu | Eksik |
| --- | --- | --- |
| §9 | Kahramanlar | Kartlarda yıldız, nadirlik, sınıf ve güç yeterince öne çıkmıyor. Kilitli kahramanın açılma koşulu belirsiz. |
| §10 | Ordu | Eğitim, birlikler, dizilim ve garnizon ekranları ortak kart standardına geçirilecek. |
| §11 | Araştırma | Ağaçta düğümler arası bağlantı çizgisi yok. Açık, kilitli, araştırılıyor ve tamamlandı durumları yeterince ayrışmıyor. |
| §12 | Çanta | Kategoriler gözden geçirilecek. Kullan, toplu kullan ve sandık aç korunacak. |
| §13 | İttifak, dünya, fetih, arena | Alt sekmeler denetlenmedi. `arena_view` ve `march_preview` bağlanmadı. |
| §14 | Posta ve bildirim | Okunmuş ve okunmamış ayrımı var. Önem sırası yok (A2'ye bağlı). |
| §17 | Pencereler | Geri tuşu, çift dokunma ve sekme geçişindeki boyut değişimi için tam denetim yapılmadı. |
| §1 | Öğretici | A1'deki yeni adımların parmak hedefleri. |

Tamamlananlar:
- şehir HUD, alt menü, bina menüsü ve bina sayfaları
- Konak'ın 7 sekmesi ve seviye karşılaştırması
- vatandaş durum simgeleri
- mağaza kartları ve "Yakında" durumu
- ödül geri bildirimi
- yazı ölçeği (en küçük 20)
- kısa pencerelerin içerik kadar açılması

## C. Sanat ve son aşama (proje sahibinin sırasına göre en sonda)

- **Bina modelleri:** 12 binanın modeli yok, haritada yer tutucuyla görünüyorlar (REQUESTS #28, #45).
- **Bina resimleri:** `art/empire_ui` klasöründe hiç `bld_*` resmi yok; 3B küçük resimlerle idare ediliyor.
- **Araştırma simgeleri:** Bütün teknolojiler için `tech_*` simgeleri gerekli. Bir kısmı var, tam liste #45'te.
- **Kahraman portreleri:** Kahramanlar ekranı yenilenirken tutarlılık ve eksik portreler kontrol edilmeli.
- **Kural:** Bu aşamada eski emoji ya da geçici simge kalmamalı.

## D. Doğrulanamayanlar (başarılı gösterilmemeli)

- **Gerçek cihaz:** Hiçbir Android cihazda test edilmedi. 320×640, 360×800 ve 390×844 yalnızca ekran oranı olarak denendi.
- **Performans:** FPS ve bellek ölçülmedi.
- **İmzalı APK:** Kalıcı test imzası için `DEBUG_KEYSTORE_BASE64` sırrının proje sahibince eklenmesi gerekiyor (`docs/TEST_SIGNING.md`).
- **Ekonomi dengesi:** 1'den 30'a dengeyi yalnızca simülasyon botu doğruluyor. Gerçek oyuncu dengesi bilinmiyor.

## Önerilen iş bölümü

1. **ChatGPT:** A1 öğretici adımları, A2 bildirim önceliği, A4 sözleşmelerin sabitlenmesi.
2. **Claude, aynı anda:** B tablosu, sırasıyla Kahramanlar → Araştırma → Ordu → İttifak/Dünya/Arena → Pencere denetimi.
3. **Sonra birlikte:** A3 çevrimiçi istemci ve C sanat aşaması.

Dosya sınırları değişmiyor: ChatGPT `empire/`, `tools/server/`, `net/`, `art/`, `scenes/`, `ui/`; Claude `app/empire/` ve kendi test dosyaları.
