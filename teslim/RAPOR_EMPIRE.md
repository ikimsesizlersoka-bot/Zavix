# Zero Empire — Master Şartname uygulama raporu (§62)

Dal: `claude/empire` → `test/v28` (main'e alınmadı). Canlı sunucu, veritabanı ve oyuncu kayıtlarına dokunulmadı;
`WriteGuard.LIVE_WRITES_UNLOCKED = false`. Yeni oyun yalnızca cihazdaki kayda yazar (`user://empire_save.json`).

## 1. Commit'ler
| Commit | İçerik |
|---|---|
| 3dd92c2 | Merkezi ilerleme motoru, 17 yönetici modül, 1–30 simülasyon botu |
| 93bce50 | §60 birim testleri, 1–30 tam ilerleme testi, özellik başlangıç paketleri |
| cb17552 | Oyun arayüzü: HUD, bina panelleri, ekranlar, ad katmanı; 17 ekran aracı; UI testleri; CI'da SCRIPT ERROR denetimi |
| 84699c0 | `docs/EMPIRE.md`, `docs/REQUESTS.md` #28 (eksik modeller/portreler) |
| (birleştirme) | `test/v28`'e gelen V29/V30 commit'leri (proje sahibi hesabı) ile birleştirildi, çakışma yok |
| 3f45421 | Web adres parametresiyle ekran seçimi (`?ekran=v30`, `v27`, `empire`) |
| 1612194 | Gece vatandaşların çoğu dinlenir (§55, görünüm) |

## 2. Değişen / eklenen dosyalar (37)
- Motor (yeni): `empire/` → admin, build, citizens, combat, economy, empire_data, empire_state, engine, equipment, heroes,
  military, power, quests, research, save, sim_bot, unlock, world (18 dosya)
- Arayüz (yeni): `app/empire/` → building_panel, empire_game(.gd/.tscn), empire_view, hud, overlay, panels, screens, test_panel, ui_kit
- Değişen: `app/boot.gd` (varsayılan ekran yeni oyun), `.github/workflows/ci.yml` (SCRIPT ERROR = başarısız)
- Test/araç: `tests/unit/test_empire_core.gd`, `tests/unit/test_empire_ui.gd`, `tools/shots/empire_shots.gd`, `tools/sim/empire_sim.gd`
- Belge: `docs/EMPIRE.md`, `docs/REQUESTS.md`, `docs/WEB_TEST.md`
- Dokunulmayan: `core/state.gd` (canlı kurallar), `art/`, `scenes/`, `ui/`, `upstream/`, `data/`, eski depo, Render servisleri.

## 3. Eklenen sistemler (bölüm → durum)
Durum anahtarı: **T** tasarlandı · **K** kodlandı · **D** derlendi · **O** otomatik testle doğrulandı · **G** ekran görüntüsüyle doğrulandı.
"Elle oynanarak doğrulandı" hiçbir madde için iddia edilmiyor: oynama, üretim kodunu kullanan bot ve UI testleriyle yapıldı.

| § | Sistem | Durum | Not |
|---|---|---|---|
| 3 | Merkezi ilerleme motoru (`act`/`advance`/olaylar) | T K D O | Bütün sistemler tek `_after` adımına bağlı |
| 4, 25 | Açılım/bağımlılık motoru, döngü denetimi | T K D O | 5 durum (gizli/kilitli/açık/inşaat/etkin); "Git" yönlendirmesi |
| 5 | İlk giriş, harabe şehir, rehber | T K D O G | Ekran 01–02 |
| 6, 11 | Konak 0–30, iç panel (Genel/Yükselt/Açılımlar/Şehir) | T K D O G | Ekran 03 |
| 7, 8, 9, 10 | HUD, buton standardı, iç panel/sekme, bağlam menüsü | T K D O G | Geri/✕/Android geri |
| 12, 13 | Halk konutları, bina içi ekipman | T K D O G | Ekran 05 |
| 14–17 | Oduncu/Taş/Demir, Çiftlik/Değirmen, Yemekhane, Klinik | T K D O G | Ekran 04 |
| 18, 19 | Vatandaş yönetimi ve kabul | T K D O G | Ekran 06–07 |
| 20–22 | Ekonomi, tıkanma önleme (acil gıda, paketler), Ambar | T K D O G | Ekran 08 |
| 23, 24 | İnşaat kuyruğu, iptal, hızlandırma paneli | T K D O | |
| 26–28 | Görev motoru, görev paneli, 30 bölüm | T K D O G | Ekran 09 |
| 29, 30 | Kahraman Salonu, kahramanlar ve detay | T K D O G | Ekran 10–11 |
| 31 | Fetih (aşamalar, ilk ödül bir kez) | T K D O | |
| 32–34 | Kışla/Okçu alanı/süvari, Komuta Merkezi, Görevlendirme Ofisi | T K D O G | Ekran 12 |
| 35–39 | Akademi, Adliye, Öneri Kutusu, Bekçi Kulesi, Muhafız | T K D O | |
| 40, 41 | Savunma kuleleri, surlar, barikatlar, bölge açılımı | T K D O G | Ekran 13–14 |
| 42 | Elçilik ve ittifak | T K D (kısmi) | **Çok oyunculu yok**: panel "çevrimiçi gerekli" kilidi gösterir |
| 43 | Arena | T K D O | Rakipler yapay zekâ, yerel |
| 44–46 | Anıt, Fatihler Kampı, Pazar | T K D O | |
| 47–49 | Çanta, Profil/Güç, Posta | T K D O | |
| 50 | Dünya haritası | T K D O | 2B düğüm haritası, yerel; gerçek oyuncu yok |
| 51 | Mağaza | T K D O | **Gerçek ödeme yok**; yalnızca oyun içi para |
| 52, 53 | Fiziksel düzen, seviyeye göre görsel dönüşüm | K D G | Mevcut harita ve modeller; modeli olmayan binalar yer tutucu |
| 54 | Kamera hareketinde bina adları, sabitte temiz görünüm | T K D O G | Ekran 15–16; 0.15 sn giriş, 0.7 sn bekleme, 0.25 sn çıkış |
| 55 | Oyun saati, gün/gece ışığı, gece dinlenme | T K D G (kısmi) | Bina gece ışıkları yok |
| 56 | Kayıt, yedek, sürüm göçü, çevrimdışı ilerleme | T K D O | En çok 8 saat; saat geri alınırsa 0 |
| 57 | Mobil performans | K (kısmi) | Olay tabanlı HUD, 1 sn tik; **cihazda ölçülmedi** |
| 59 | Tam entegrasyon senaryosu | O | 1→30 tam ilerleme testi (bot) |
| 60 | Otomatik testler | O | Aşağıda |

## 4. Testler
- Yerel (Godot 4.7, headless): **Betik denetimi 92 betik, 0 hatalı · 120 test çalıştı, 0 başarısız, 39 692 denetim · 0 SCRIPT ERROR.**
  Yeni testler: `test_empire_core` (19) + `test_empire_ui` (4). Diğer 97 test mevcut projeye ait; hepsi geçti.
- Simülasyon: bot Konak 30'a ~6,3 oyun gününde ulaşıyor (Konak 10: 2,3 sa, Konak 20: 21,6 sa).
- GitHub CI (`test/v28` @ 1612194): Godot testleri + uçtan uca API, JS vektörleri, alan sınırı, harita görüntüleri, web yayını: **hepsi başarılı**.
  `claude/empire` dalındaki CI'da yalnızca "alan sınırı" adımı başarısız: `main` ile karşılaştırınca, `test/v28`'den birleşen ChatGPT dosyaları (`ui/`, `scenes/`) görünüyor. Bu commit'lerin hiçbiri o alanlara dokunmuyor.
- Android APK derlemesi: başarılı.

## 5. Düzeltilen hatalar
1. Konak 23'te kilitlenme (sur özelliği ↔ Konak 24 koşulu döngüsü). Döngü denetimi artık özellik koşullarını da kapsıyor.
2. Konak 10→11'in 51,8 saat sürmesi (bot gıdayı eğitime harcıyordu). Önce inşa, artık kaynakla eğitim.
3. Bölüm 11 kilitlenmesi (anahtarlar yalnızca bölüm ödülünden geliyordu). Özellik açılınca başlangıç paketi postası.
4. HUD/panel boyutları (`set_anchors_preset` eski ölçüyü koruyordu). Bütün kodla oluşturulan denetimlerde düzeltildi.
5. Yükseltme panelinde eksik koşulun ✓ görünmesi ve aynı eksiğin iki kez yazılması.
6. Görev takipçisi başlığının görünmemesi (otomatik satır kırma ile yükseklik 0).
7. Çok sayıda alan adı uyuşmazlığı (UI ↔ motor). `test_menus_tabs_and_screens` her bina × sekme ve ekran × sekmeyi açarak yakalıyor.

## 6. Eksikler ve sınırlar (gizlenmeden)
- Çok oyunculu yok: ittifak, sohbet, gerçek PvP, gerçek dünya haritası yok. Arena ve dünya yereldir.
- Gerçek ödeme yok.
- Hile koruması yalnızca yerel saat denetimi (sunucu doğrulaması yok).
- FPS, bellek ve dokunma gecikmesi gerçek Android cihazda ölçülmedi.
- Modeli olmayan binalar beyaz yer tutucu ile görünür (Yemekhane, Değirmen, Kahraman Salonu, Barikatlar, Adliye, Bekçi Kulesi,
  Muhafız, Arena, Anıt, Komuta, Görevlendirme Ofisi, Fatihler Kampı, Öneri Kutusu). Kahraman portresi yok: Demir Han, Yıldız, Bora
  (baş harf). Ayrı süvari ahırı yok; süvari Kışla'da eğitilir. Talep: `docs/REQUESTS.md` #28.
- Gece bina ışıkları ve meslek animasyonlarının gündüz/gece bağlantısı yok (yalnızca yürüyen vatandaşlar gece çekilir).
- Görüntüler gerçek oyun çıktısıdır, ancak masaüstü yazılım çizimiyle (xvfb, OpenGL) alındı; telefon ekranı değil.
- Yeni oyun canlı sunucudaki hesaplara bağlı değildir; eski kurallarla oynanan hesap verisi taşınmaz.

## 7. Bağlantılar
- Web test: https://zero-empire-web-test.onrender.com (parola daha önce gönderilen dosyada). `?ekran=v30` ile V30 ekranı açılır.
- APK (hata ayıklama, test imzalı): https://github.com/ikimsesizlersoka-bot/zero-empire-godot/releases/download/test-empire-2/zero-empire-1612194-26-debug.apk
