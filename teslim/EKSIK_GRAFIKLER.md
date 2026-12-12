# Zero Empire — Onaylı tasarım için eksik grafikler (ChatGPT görev listesi)

Bu liste, proje sahibinin onayladığı 6 tasarım görseline (Görevler, Ordu, Araştırma, Vatandaş & İşçi Yönetimi,
Kahramanlar, İttifak) göre kodlanan arayüzün **hangi görselleri beklediğini** gösterir.
Arayüz parçaları (çerçeveler, düğmeler, sekmeler, şeritler, çubuklar, plakalar) kodla çizilir; görseller
tek parça arka plan olarak **kullanılmaz**. Aşağıdaki dosyalar yalnızca resim yuvalarına (simge, portre, küçük resim, afiş) girer.

## Teslim kuralı

* Yol: `res://art/empire_ui/<anahtar>.png` (ya da `.webp`). Kod değişmez; dosya eklenince oyun onu kullanır.
* Arama sırası (`ZEmpUI.art_tex`): `art/empire_ui/<anahtar>` → `app/empire/thumbs/<anahtar>.png` (onaylı 3B modellerden üretilen bina küçük resimleri) → mevcut `art/ui_premium_v2` yedeği → yer tutucu.
* Yer tutucu: büyük yuvalarda koyu lacivert kutu + "◇", küçük simgelerde altın "◆". Hepsi `missing_art` işareti taşır; eksik listesi `tools/shots/empire_design_shots.gd` görüntülerinden ve bu belgeden izlenir.
* Simgeler şeffaf arka planlı, 3B görünümlü (referanstaki gibi ışık + gölge), kare tuval. Afişler geniş tuval; kenarlarda önemli ayrıntı olmasın (kırpılır).
* Renk dili: koyu lacivert, altın, bronz, parşömen (referans görseller).

## 1. Şu an tamamen eksik (oyunda yer tutucu görünüyor)

| Anahtar | Nerede | Boyut (önerilen) | Açıklama |
|---|---|---|---|
| `bld_yemekhane` | Görevler, Binalar, Vatandaş atama satırı | 320×220 | Yemekhane küçük resmi (3B modeli de yok) |
| `bld_degirmen` | aynı | 320×220 | Değirmen |
| `bld_kahraman_salonu` | aynı | 320×220 | Kahraman Salonu |
| `bld_barikatlar` | aynı | 320×220 | Barikatlar |
| `bld_adliye` | aynı | 320×220 | Adliye |
| `bld_bekci_kulesi` | aynı | 320×220 | Bekçi Kulesi |
| `bld_ahir` | aynı + Ordu | 320×220 | **Süvari Ahırı** |
| `bld_muhafiz` | aynı | 320×220 | Muhafız İstasyonu |
| `bld_arena` | aynı | 320×220 | Arena |
| `bld_anit` | aynı | 320×220 | Anıt |
| `bld_komuta` | aynı | 320×220 | Komuta Merkezi |
| `bld_gorev_ofisi` | aynı | 320×220 | Görevlendirme Ofisi |
| `bld_fatihler_kampi` | aynı | 320×220 | Fatihler Kampı |
| `bld_oneri_kutusu` | Binalar | 320×220 | Öneri Kutusu |
| `bld_surlar` | Binalar, Görevler | 320×220 | Şehir Surları |
| `unit_siege` | Ordu › Eğitim (IV. kart) | 400×300 | Kuşatma birliği resmi. **Kuşatma oyunda yok**; kart kilitli ve "yakında değil" yazar. Resim gelse de kural eklenmeden açılmaz |
| `stat_def` | Ordu birim kartı | 64×64 | Savunma simgesi (kalkan) |
| `stat_speed` | Ordu birim kartı | 64×64 | Hız simgesi (çizme/ok) |
| `ic_happy` | Vatandaş › Memnuniyet kartı | 96×96 | Gülen yüz simgesi |

### 3B model eksikleri (haritada beyaz blok yer tutucu) — 13 bina + Ahır

`mess` (Yemekhane), `mill` (Değirmen), `herohall` (Kahraman Salonu), `court` (Adliye), `watch` (Bekçi Kulesi),
`guard` (Muhafız İstasyonu), `arena`, `monument` (Anıt), `command` (Komuta Merkezi), `office` (Görevlendirme Ofisi),
`conquest` (Fatihler Kampı), `wall`/barikat hattı (Barikatlar), `city:suggestion_box` (Öneri Kutusu) ve **`building:stable`** (Süvari Ahırı).
`art/buildings/stable/` dosyaları depoda var ama `art/manifest.json`'da anahtarı yok (REQUESTS #18: onay bekliyor); onay gelince yalnızca manifest anahtarı yeterli, kod değişmez (`ZEmpView._stable`).

### Kahraman portreleri eksik

`demir` (Demir Han), `yildiz` (Yıldız), `bora` (Bora — "Boran" değil). Yol: `res://art/premium_v26/portraits/<id>.webp` (mevcut Toprak/Lale/Aras ile aynı biçim, kare 512×512). Şu an baş harfli yer tutucu.

## 2. Mevcut premium simgelerle geçici olarak karşılanan (referansla birebir olması için özel çizim gerekli)

Bunlar oyunda boş görünmez; ama referanstaki çizimlerle aynı değildir.

| Anahtar | Şu an kullanılan | İstenen |
|---|---|---|
| `logo` | yazı (ZERO EMPIRE) | Taçlı arma logosu (referans sol üst), 220×110 |
| `avatar_ruler`, `chapter_ruler` | `icons/avatar` | Hükümdar portresi (taçlı, kürklü), 512×512 |
| `chapter_banner` | `illustrations/quest_banner` | Lacivert kartallı sancak, 200×460 |
| `chest` | `illustrations/chest` | Altın sandık (ışıltılı), 300×220 |
| `banner_quests`, `banner_army`, `banner_research`, `banner_citizens`, `banner_heroes`, `banner_alliance`, `banner_buildings`, `banner_events`, `banner_achievements`, `banner_world`, `banner_bag`, `banner_shop`, `banner_mail`, `banner_profile`, `banner_settings`, `banner_vip`, `banner_default` | `illustrations/*` | Üst afişler (kale, ordu kampı, kütüphane, köy halkı, salon, ittifak sancakları), 1440×480 |
| `unit_inf`, `unit_arc`, `unit_cav` | `illustrations/infantry|archer|cavalry` | Referanstaki boyalı birlik portreleri (mavi-altın zırh), 400×420 |
| `nav_city`, `nav_buildings`, `nav_quests`, `nav_heroes`, `nav_army`, `nav_research`, `nav_alliance`, `nav_bag` | `icons/nav_*`, `build`, `technology`, `treasury` | Alt menü 3B simgeleri (kale, çekiç, parşömen, miğfer, kılıçlar, kitap, sancak, kese), 128×128 |
| `ic_mail`, `ic_trophy`, `ic_settings`, `ic_power` | `icons/mail`, `power`, `settings`, `war` | Üst çubuk yuvarlak düğme simgeleri (zarf, kupa, dişli, çapraz kılıç), 96×96 |
| `res_food`, `res_wood`, `res_stone`, `res_iron`, `res_gems` | `icons/food` … `gold` | Kaynak simgeleri (buğday/altın külçe, kütük, taş, demir külçe, mor mücevher), 96×96 |
| `tab_*` (quests, daily, side, achievements, train, troops, upgrade, formation, garrison, economy, military, city, growth, citizens, workers, assign, training, heroes, skills, gear, bond, overview, members, war, tech, help, shop, all) | çeşitli `icons/*` | Sekme simgeleri, 64×64 |
| `tech_<araştırma>` (r_wood, r_food, r_stone, r_iron, r_store, r_build, r_work, r_train, r_inf_atk, r_arc_atk, r_cav_hp, r_cap, r_tower, r_wall, r_repair) | kaynak/genel simgeler | Altıgen çerçeveye girecek araştırma simgeleri, 128×128 |
| `tech_scene_economy`, `tech_scene_military`, `tech_scene_defense`, `tech_scene_growth` | `illustrations/*` | Araştırma ayrıntı resmi (değirmenli köy vb.), 660×240 |
| `citizens_art` | — | Vatandaş topluluğu resmi (referans Vatandaşlar sekmesi), 1400×420 |
| `alliance_flag` | `illustrations/alliance_banner` | İttifak sancağı (aslanlı), 500×660 |
| `al_help`, `al_gift`, `al_daily`, `al_events`, `al_donate`, `al_territory` | `icons/*` | İttifak eylem simgeleri (el sıkışma, hediye, takvim, sancaklar, altın kese, kale), 128×128 |
| `stat_atk`, `stat_hp`, `stat_lead` | `icons/war`, `people`, `members` | İstatistik simgeleri (kılıç, kalp, asker grubu), 64×64 |
| `skill_<beceri>` | — (yalnızca "Lv.n") | Kahraman beceri simgeleri, 128×128 (beceri kimlikleri `empire/empire_data.gd` HEROES) |
| `gear_<yuva>` | — | Ekipman yuvası simgeleri (silah, zırh, miğfer, çizme), 128×128 |
| `ic_time`, `ic_train`, `ic_people`, `ic_workers`, `ic_house`, `ic_vip`, `ic_events`, `ic_shop`, `ic_world`, `ic_conquest`, `ic_help`, `ic_build`, `ic_quests`, `ic_heroes`, `ic_research`, `ic_alliance`, `ic_bag` | `icons/*` | Genel simgeler, 96×96 |

## 3. Bilerek eklenmeyenler

* Referanslardaki **örnek sayılar** (2.840.650 güç, 14.000 vatandaş, ittifak üyeleri, sıralama #12 vb.) kullanılmadı; her değer motordan gelir.
* **İttifak** sayfası çevrimiçi sunucu gerektirir; bu sürümde yok. Sayfa düzeni referanstaki gibi ama eylemler kilitli ve gerekçe yazılı; sahte üye/güç/sıralama gösterilmez.
* **Kuşatma** birliği, **Özel** araştırma sekmesi ve kahraman **Bağ** sistemi oyun kurallarında yok: kart/sekme kilitli ve açıklamalı.
* **VIP** satın alınmaz; oyun içi ilerlemeden (bölüm, görev, sandık, başarım, etkinlik) hesaplanır.

## Ek (Hükümet Konağı / Çanta / ikon sayfası sonrası)
- **ChatGPT V31 dokuları çok küçük**: `art/empire_ui/` içindeki logo 128×64, simgeler 64×64, avatar 96×96. En az 256×256 (logo 512 genişlik) gerekli. Kullanıcının ikon sayfasından kesilen yüksek çözünürlüklü sürümler şimdilik `app/empire/ui_art/` içinde.
- **Rozetsiz** posta ve zil simgeleri (rozet kodla çiziliyor), **yazısız** VIP rozeti, **yazısız** hükümdar avatarı.
- Çanta eşya simgeleri: `item_res_pack_s/m/l`, `item_speed_5m/15m/1h`, `item_speed_research`, `item_speed_train`, `item_book`, `item_key`, `item_research_note`, `item_gear_mat`.
- `konak_art`: Hükümet Konağı büyük sahne çizimi (kart için, ~600×400).
- Sayfa afişleri: `banner_konak`, `banner_bag` (referanstaki kale manzarası tarzı, 720×260).

## Ek 2 (referans kesimi sonrası hâlâ gereken çizimler)
- **Yemekhane:** bina resmi referans stilinde.
- **Görev satırı bina resimleri:** ev, kule ve diğer binalar (referansta olmayanlar).
- **Kahraman portreleri:** oyundaki gerçek kahraman kadrosunun portreleri, referans stilinde.
- **Araştırma simgeleri:** Depolama, askeri ve savunma sekmeleri için, referans stilinde.
- **Konak aşama işaretleri:** kalkan şeklinde.
- **Ordu birim kartı:** aslanlı sancak süsü.

## Ek 3
Güncel ve tam liste `zero-empire-godot/docs/REQUESTS.md` #34'te.
- **Resmi hiç olmayan binalar (12):** Yemekhane, Kahraman Salonu, Adliye, Bekçi Kulesi, Öneri Kutusu, Ahır, Muhafız, Arena, Anıt, Komuta Merkezi, Görev Ofisi, Fatihler Kampı.
- **3B render küçük resimle geçici karşılananlar:** Evler 1–4, dört kule, Klinik, Pazar, Kışla, Elçilik, Okçu Alanı, Akademi, Ambar.
