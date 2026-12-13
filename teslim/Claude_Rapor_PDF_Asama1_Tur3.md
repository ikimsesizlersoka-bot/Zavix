# Zero Empire — PDF Aşama 1 (2D), Tur 3 raporu (Claude)

Durum: **Aşama 1 sürüyor. Görsel kabul proje sahibinde. 3D'ye geçilmedi.**
Godot commit: `7ab45ce` (`claude/empire`, `test/v28` ileri sarıldı). REQUESTS #76.

## Bu turda yapılanlar
1. **Yemekhane görseli kapatıldı.** Onaylı PDF 01 s.5 kutucuğundan kesildi (`app/empire/ui_art/bld_yemekhane.png`).
2. **11 bina görseli daha** onaylı katalog sayfalarından kesildi: Muhafız, Komuta, Fatihler Kampı, Arena, Adliye, Kahraman Salonu, Anıt, Kışla, Elçilik, Pazar (PDF 03 s.4), Bekçi Kulesi (PDF 02 s.3). Araç: `tools/ref_extract/extract_pdf_buildings.py`.
   - Süvari Ahırı küçük resmi oyunun kendi 3D modelinden mevcut araçla üretildi.
3. **Bina Yükseltme kartı** PDF 03 s.4 "Bina Yükseltme Ekranı" düzenine getirildi. Kartta şunlar var:
   - bina görseli ve "Seviye a → b";
   - seviye satırları;
   - "Gereken Kaynaklar" kutuları;
   - süre satırı;
   - altın "Yükselt" düğmesi.

   Gereksinim, kuyruk ve eksik kaynak mantığı değişmedi.
4. **Çift dokunma koruması geri geldi.** Yeni `upgrade` düğme türü altın renkte ve çift dokunmaya karşı korumalı. Konak yükseltme düğmesi önceki turda yanlışlıkla korumasız kalmıştı; bu tür ile düzeltildi.
5. **Bina adları artık kelime ortasından bölünmüyor.** Kutucuk yan boşluğu 8 px'e indirildi; örneğin "Görevlendirme Ofisi" tam görünüyor.

## Korunanlar
- Korunan adlar değişmedi: ResearchTree, ResearchDetail, ResearchAction, Node_<id>, BuildingsGrid, BuildingDetail, BuildingAction, KonakUpgrade, Selected.
- Sekme sıraları ve düğme işlevleri değişmedi.
- Motor, ekonomi ve oyun kuralları değişmedi.
- Request72 dosyaları kullanılmaya devam ediyor; hiçbir dosya silinmedi; `art/` altına dokunulmadı.
- medium/mid hatası (#73) kayıtlı duruyor; davranışına dokunulmadı.
- Canlı yazma kilidi kapalı.

## Testler (gerçekten çalıştırıldı)
| Test | Sonuç |
|---|---|
| Tam paket | 219 çalıştı, 0 başarısız (48 823 denetim) |
| HTTP | 12/12 |
| Mobil denetim | 15/15 |
| 40 tasarım görüntüsü | 0 taşma |
| Sınır denetimi | geçti |

- 2 yeni test eklendi: yükseltme kartı ve korumalı düğme; eksik bina görselleri.
- **Gerçek cihazda ölçülmedi.**

## Karşılaştırma görüntüleri (`teslim/tasarim/pdf_asama1/`)
- `s10_bina_yukseltme_referans_once_simdi.jpg`: referans / önceki tur / şimdi.
- `s10_bina_panelleri_oyun.jpg`: Yemekhane, Ahır, Oduncu ve Konak panelleri.
- `s5_yemekhane_referans_oyun.jpg`: Yemekhane kutucuğu, referans ve oyun.
- `s5_binalar_izgara_tum_gorseller.jpg`: bina ızgarası, 6 kaydırma konumu.
- `bina_gorselleri_katalog_kesim.jpg`: katalog kırpıntısı ve oyuna giren kesim.

## Açık eksikler (tamamlandı denmiyor)
- **Eksik görseller:** Öneri Kutusu ve Görevlendirme Ofisi için görsel yok; PDF'lerde de yok. ChatGPT'den istendi (#76).
- **Kaynak çözünürlüğü:** katalog kaynakları küçük (~80 px), bu yüzden kesimler büyütülünce yumuşak görünüyor. Yüksek çözünürlüklü bina görselleri gelirse aynı adlarla değiştirilir.
- **Kesim kusurları:**
  - Bekçi Kulesi kesiminde biraz yeşillik kaldı.
  - Anıt'ın kaidesi soluk çıktı.
- **Stil tutarsızlığı:** Ahır, Okçu, Akademi, Klinik ve Ambar küçük resimleri low-poly; boyalı stille uyumsuz.
- **Kart içeriği:**
  - Referanstaki "Şehir Gücü / Kaynak Kapasitesi" değerleri yalnız motor bu bilgiyi verdiğinde gösterilebilir; sahte değer eklenmedi.
  - Yükseltme kartı açık parşömen zeminde, referans koyu lacivert. Panel temasıyla tutarlılık için böyle bırakıldı; proje sahibi isterse koyuya çevrilir.
- **Ertelenen:** Dünya haritası katmanı (PDF 04 s.2) Aşama 4'e bırakıldı.
