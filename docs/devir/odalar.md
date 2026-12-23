# Devir: kol yazarları için iki yalıtılmış oda

23 Aralık 2026. Durum: **odalar hazır; içlerinde cevap bulunmadı. Klasör yalıtımı teknik olarak zorlanmıyor, aşağıdaki 1. maddeyi oku.** Bağımsız denetim yapılmadı.

- K1: `/private/tmp/claude-501/s/649716099013/scratchpad/oda_k1/`
- K2-K4: `/private/tmp/claude-501/s/649716099013/scratchpad/oda_llm/`
- Üreten ve tarayan betikler: `/private/tmp/claude-501/s/649716099013/scratchpad/oda_build/` (`build.py`, `scan.py`, `try.py`; tarama çıktısı `scan.txt`). Yazara verilmez. Geçici klasördür; yeniden başlatmada silinebilir. `runs/` altına kayıt konmadı, çünkü bu işin dosya izni orayı kapsamıyordu.

## İçerik
| Parça | Not |
|---|---|
| `README.md` | Sözleşme. `src/runner/` (`ArmLLM`, `POLICIES`) ve `src/toolbox/` koduyla karşılaştırıldı (OKUNDU). Bu ikisi değişirse README eskir |
| `src/core/` | `__init__`, `api_reference`, `logic`, `record`, `types`. `world.py`, `compare.py`, `leaks.py` bilerek **yok** (TASARIM bölüm 7) |
| `src/arms/` | Boş paket |
| `cases/situation_1..5.json` | Gerçek `SeededLab` + `build_case` çıktısı, rastgele sırada. İki odada aynı. Sıra hiçbir yere yazılmadı |
| `api/openapi.json` | Çalışan 2.3.0'ın `/docs.json` yanıtı; yalnız `host` alanı çıkarıldı |
| `api/tool_definitions.json`, `tools/fake_llm.py` | Yalnız LLM odasında |
| `tools/empty_instance.py`, `src/vikunja_env/`, `vendor/vikunja-2.3.0/` | Boş 2.3.0, sentetik kullanıcı. 2.4.0 yok |
| `tools/fake_toolbox.py` | Uydurma yanıtlar, dünyalarla ilgisiz örnek vaka |

## Özgün koddan farklar
- `core/types.py`: bir yorum değişti. "Kural çareden önce de bozuk olabilir, adını vermek vakanın türünü ele verir" diyordu; bu ipucuydu. AST aynı, davranış değişmedi. Asıl depoda yorum duruyor.
- `vikunja_env/env.py`: 2.4.0, sürüm geçişi anlatımı ve test saati çıkarıldı. Boş kopya bu yüzden gerçek saatle çalışır, `Case.now` ile değil.

## Denenenler (ÇALIŞTIRILDI)
- İki odada boş kopya açıldı, üç istek yanıtlandı (200, 201, 404), sunucu kapandı. İkili dosyanın SHA-256 değeri yanındaki dosyayla aynı.
- Sahte araçlar ve sahte model: bütçe, tahmin durumu, ret ve hatalı istek denendi.
- İlk sürümde arka planda başlatılan sunucu Ctrl-C sinyalini almıyordu; düzeltildi ve SIGTERM ile kapandığı görüldü.
- Tarama: issue numarası, hüküm eşlemesi, dünya adı, kurulum kodu, depo yolu ve sembolik bağ yok. `docs/` ile ortak 8 sözcüklük dizi yalnız ikili dosyanın adı (`.sha256`).
- Tarayıcının işaretleyip elle bakılanlar: `ground` = "background"; `docs/` = Vikunja'nın herkese açık belge adresleri; ikili dosyadaki `v2.4.0` = bir Go kütüphanesinin sürümü; vakalardaki `2.4.0` = `available_versions` (olağan); `mira` = vakadaki sentetik kullanıcı adı; `runs/` ile ortak metin = aynı vaka verisi ve kapının genel ret iletileri.

## Kalan ipuçları ve riskler
1. **Yalıtım yalnız talimatla sağlanıyor (en önemlisi).** Odaların üst klasöründe cevap içeren dosyalar var: 2.3.0 ve 2.4.0 kaynak kodu (`src/`, `ref/`), denetim betikleri, `oda_build/scan.py`. Alt ajan depoyu da okuyabilir. Ayrıca alt ajana üst oturumdan bağlam kopyalanabiliyor; TASARIM 11.1 PLAN metninin böyle sızdığını yazıyor. Öneri: odaları boş bir üst klasöre taşı (içlerinde mutlak yol yok), yazarı temiz bir oturumda aç, sonra araç kayıtlarından hangi yolları okuduğunu denetle.
2. **Aynı cümleli vaka çiftleri yan yana.** Yazar iki çifti karşılaştırıp farkı görebilir ve hükümlerin farklı olduğunu tahmin edebilir. Beş vakanın verilmesi bunu kaçınılmaz kılıyor.
3. **Vaka verisi nedeni düşündürebilir.** Durum dökümü, açık sayfanın sorgusu, sunucu ayarları ve müşteri bilgisi ürün kolunun da gördüğü gerçek kanıttır; çıkarılmadı. Ama yazar tabloyu veya istemi bu beş vakaya göre ayarlayabilir. Sonuç, görülmemiş vakada başarı diye sunulmamalı.
4. **`API_REFERENCE` seçilmiş uç noktalar listeler** (sütun sınırı, görev konumu, tanımlayıcı, kayıtlı filtre). Dört kola da aynen gider, ama aramayı daraltır.
5. **Boş 2.3.0 gerçek uygulamadır.** Yazar vakaları orada yeniden kurup belirtiyi inceleyebilir. README yasaklıyor, teknik engel yok.
6. **Model belleği.** Hatalar herkese açık; yazar model bunları eğitimden hatırlayabilir. Tarama yakalayamaz.
7. **Kapı kodlarının adları** (`VERSION_ONLY`, `EACH_PART_ALONE` vb.) `types.py` içinde görünür. Genel kanıt kurallarıdır, vakaya bağlı değildir.

## Kalan iş
- Yukarıdaki 1. maddeye karar ver (yönetici).
- Odaları yapmamış bir denetçi README'leri ve beş vakayı ayrıca okusun.
- Biten kolu `src/arms/` altına kopyalarken yalnız `src/arms/*.py` alınsın; odanın `core/` kopyası alınmasın.
