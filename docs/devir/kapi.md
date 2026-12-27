# Devir: kod kapısı

Kurallar `docs/TASARIM.md` bölüm 5'te, kod `src/gate/gate.py` ve `src/core/compare.py` içinde. Kabul/ret matrisi: `scripts/verify_gate.py`; ham kayıt `runs/stage2/`. Bu dosya 25 Aralık'ta yazılan **müşteri gerçekleri** denetimini anlatır (`docs/denetim/kapi_genel_bosluk.md`).

## Tasarım
- YANLIŞ AYAR ve İKİ NEDEN için yeni gizli denetim `FACTS`; kol yalnız `VERDICT` görür. YAZILIM HATASI etkilenmez.
- Dünya `World.facts(refs)` ile gerçekleri bildirir: `{anahtar: değer bu gerçeğe uyuyor mu}`. Hüküm, çare veya "doğru değer şudur" listesi değildir.
- Kapı ölçülen farka bakar: çarenin değiştirdiği her ayarın kurulu değeri gerçekle **çelişmeli**, yeni değeri ona **uymalı**. Hem bütün çarede hem her ayar parçasında aranır; her parçada en az bir böyle düzeltme olmalı.
- Gerçeği bildirilmemiş ayar değişirse **ret**. İşlev hata verirse de ret.
- Yeni açılan nesnenin kurulu değeri yoktur: tek başına düzeltme sayılmaz, düzeltmeye eşlik edebilir.

## Dünya yazarı: gerçekleri nasıl bildirirsin
`World(..., facts=facts)`; `facts(refs)` bir sözlük döndürür. Örnekler: `src/worlds/limit_worlds.py` (`facts`), `src/worlds/index_date_adapter.py` (`_index_facts`, `_date_facts`).

| Anahtar | İşleve verilen | Örnek |
|---|---|---|
| `dump` anahtarı, ör. `user.settings.timezone`, `project[2].identifier` | alanın değeri | `lambda v: v == "WRF"` |
| `server.<ayar adı>`, ör. `server.service.timezone` | ayarın değeri (metin); kurulu değer `Case.server_settings` içinden gelir | aynı biçim |
| `....cards` (sütundaki kartlar) | **tek kart** numarası: bu kart buraya ait mi | `lambda card: card in refs["cards"]` |
| `....shown` (liste) | listenin **tamamı** | yinelenen görev yok |

1. Müşteri hakkında doğru olanı yaz ("New York'ta yaşıyor"), neyin yanlış olduğunu veya ne yapılacağını yazma. Gerçek, hükmü bilmeden de yazılabilmeli; eşli dünyalar **aynı** işlevi kullanmalı.
2. Değer listesi yerine anlamı ölç: saat dilimi yalnız bugün değil bütün yıl New York saatini göstermeli. Bogota bu yüzden uymaz, Toronto uyar.
3. Yalnız müşterinin sözünden, `customer_facts` bilgisinden veya kurulum verisinden çıkanı bildir. Bilmiyorsan **bildirme**; kapı o ayara dayanan kesin hükmü reddeder. Çare geçsin diye gerçek ekleme.
4. Kurulu değer gerçeğe zaten uyuyorsa yine bildir (sınır dünyalarındaki `limit` gibi).
5. Gerçekleri `complaint`, `customer_facts`, `probe` ayrıntısı veya hata metnine kopyalama. `World.facts` alanını yalnız `src/gate/` okur (testli).

**Gerçeğe bağlı olmayan ayar:** kural ret. Tarih dünyalarında sunucu saati böyledir: sunucunun ve öteki kullanıcıların nerede olduğu bilinmiyor.

**Panama tek başına: ret doğrudur.** Karar yalnız genel kuraldan çıkıyor, Panama'ya özel kod yok. Gerçek "müşteri New York'ta yaşıyor"; uyan değer, yıl boyunca her saatte New York saatini gösterendir. Panama ve Bogota yaz saati uygulamaz, mart-kasım arasında bir saat geri kalır; yani yeni değer gerçeğe uymaz ve müşteri yazın aynı şikâyetle dönerdi. Toronto ve Detroit uyar, kabul edilir. "Önce Panama, sonra New York" kabul edilir, çünkü ayar New York'ta kalır; "önce New York, sonra Panama" rettir. Önceki denetimlerde Panama'nın kabulü, kapının yalnız kış gününü ölçmesindendi.

**Gerçekler okunamazsa:** `facts` hata verirse kapı reddeder; kayda hatanın yalnız türü yazılır, metni yazılmaz.

**Yerleşim** (kart taşıma gibi `dump` alanı değiştirmeyen adım): kart, ancak oraya ait olmadığını söyleyen bir gerçek varsa bir sütundan çıkabilir; bir sütuna ancak böyle bir yerden çıktıysa girebilir. Değişen `.shown` listesi için gerçek zorunludur.

## Sınırlar
- Kartın **gittiği** sütunun doğruluğu sorulmaz (To-Do veya Done ikisi de geçer).
- Düzeltmeye eşlik eden yeni nesne gerçekle sınanmaz; yalnız `MINIMAL` sınar.
- Yanlış veya hükme göre yazılmış gerçek kapıyı yanıltır; ayrı denetçi okumalı.
- Rakip çareye `FACTS` uygulanmaz: telafi eden bir rakip `RIVAL_SUFFICIENT` ile doğru bir İKİ NEDEN'i düşürebilir (güvenli taraf).

## Durum (25 Aralık, 15.50): bitti, ayrı denetçi bakmadı, commit yok
ÇALIŞTIRILDI, hepsi son kapı koduyla (`runs/stage2/code_sha256.txt`):
- **Matris**, 3 tur, `runs/stage2/matrix/20261225T120845Z/`: 128 karar (84 farklı); 34/34 doğru kabul, 94/94 ret, beklenmeyen 0. En uzun karar 48,9 sn.
- **Gerçek sürümle:** sunucu GMT ve profil Honolulu (Dünya 4) ret: `VERSION_ONLY` + `FACTS`. Profil Bogota ve Panama (Dünya 5) ret: yalnız `FACTS`.
- **Yeni sürüm kusuru gidermiyormuş gibi** (`tests/test_gate_worlds.py`; sürüm adımı 2.3.0'ı yeniden başlatır): GMT, Honolulu, Bogota yalnız `FACTS` ile ret; profil New York kabul.
- **Bütün testler**, `runs/stage2/pytest_output.txt`: 903 geçti, 1 kaldı. Kalan `test_index_date_worlds.py::test_world[date_a]`: Vikunja bir kez 500 döndürdü, testte yineleme yok. Dosya yeniden koşuldu, 11/11 geçti (`runs/stage2/pytest_index_date_rerun.txt`).
- **Denetçinin saldırıları**, `runs/stage2/attacks/`: `attack3` 25/25 zararlı ve 14/14 yanlış ret, 8/8 alışılmadık doğru kabul. `attack` 60 yanlış ve 4 zararlı ret; "doğru" sayılan 15'in 4'ü ret: Panama (yukarıdaki kural), iki gereksiz adım (`MINIMAL`), bir geçersiz gövde.
- **Kola sızma yok** (`test_no_fact_reaches_an_arm`): dünya gerçek bildirse, bildirmese veya işlevi hata verse de vaka dökümü, araç yanıtı ve hata metni harfi harfine aynı; `events` ve `raw` kayıtlarında iz yok. `World.facts` alanını yalnız `src/gate/` okur. İstem ve izler vakadan, araç yanıtından ve model çağrısından üretilir (OKUNDU, `src/runner/batch.py`); gerçek model izi yeniden gönderilmedi.
- **Aşama 4 raporu:** kayıtlardan üretilen metin, bu değişiklikten önceki kodla aynı; `test_the_stage_4_report_keeps_its_numbers` geçti. 23 Aralık çıktısından farkı puanlayıcının sonradan eklenen satır ve etiketleridir. Aşama 4'te kabul edilen 11 farklı öneri yeni kapıda da kabul (`runs/stage2/facts/`).

Kalan: ayrı denetçi; yeni dünyaların `facts` bildirimi.

Not: matriste `FACTS` başka bir retle birlikte kalırsa `only` karşılaştırması onu saymaz (`scripts/verify_gate.py`, `judge`). Kabul beklenen denemelerde sayılır.

## 27 Aralık: karşılaştırmada iki açık kapatıldı (`src/core/compare.py`, `src/gate/gate.py`)
Dış denetim buldu; kullanıcı onayladı. Sınanmış sürüm `dondurma-2` olarak kalır. Eşik, hüküm kuralı ve denetim kodu değişmedi. Ham kayıt `runs/compare_fix/`. Commit yok, ayrı denetçi bakmadı.

**Düzeltme**
1. **Zamana benzeyen metin.** Yalnız adı bilinen alanlar zaman sayılır (`TIME_FIELDS`: created, updated, done_at, due_date, start_date, end_date, reminder). Öteki her metin harfi harfine karşılaştırılır. Geçersiz zaman hata vermez, metin olarak kalır. Listede olmayan zaman alanı "değişti" görünür (katı taraf).
2. **`<absent>` metni.** `ABSENT` artık tek bir nesnedir ve `is` ile sınanır; var/yok kararını anahtarın varlığı verir. Kayıtta aynı metin yazılır, eski kayıtlar ve arayüz uyumludur.
3. **Aynı türden, yanında kapatılanlar.** İç içe `updated` yalnız gerçekten zamansa atlanır. `frontend_settings` müşterinin serbest verisidir, olduğu gibi karşılaştırılır. `true` ile `1` artık farklıdır.

**Kanıt (ÇALIŞTIRILDI)**
- Yeni testler gerçek `CodeGate` + sahte laboratuvarla. Aynı testler eski kodda: 5 kaldı, 113 geçti (`old_code_test_gate.txt`).
- Gerçek Vikunja: zamana benzeyen proje adının değişmesi eski kodda **kabul** ediliyordu, yenide `DATA` ile ret (`old_code_test_gate_worlds.txt`). Açıklaması `<absent>` olan proje eski kodda da ret alıyordu (başka kural yakalıyordu); bu test açığın kanıtı değil, bekçisidir. `<absent>` açığı yalnız sahte laboratuvarda gösterildi.
- **Matris**, 3 tur, `runs/stage2/matrix/20261227T100202Z/`: 128 karar (84 farklı); 34/34 kabul, 94/94 ret, beklenmeyen 0.
- **Kapı ve dünya testleri:** 400 geçti, 1 kaldı; kalan `test_index_date_worlds.py::test_world[date_b]`, Vikunja görev eklerken HTTP 500 döndürdü, testte yineleme yok. Dosya yeniden koşuldu: 11 geçti in 22.46s (`pytest_index_date_rerun.txt`) (`pytest_output.txt`). Bütün test takımı koşulmadı.
- **Zaman alanları:** 534 ham dosyada yanıtlardaki zamanlar; gerçek kopyada ayrıca `reminder` ve `deletion_scheduled_at` (`time_fields.txt`). Sonuncusu yalnız `/user` kökündedir, dökümlere girmez; listeye konmadı. Sunucu saati değişince dökümde yanlış fark çıkmadı (yalnız üç `.shown` listesi, beklenen).

**Kayıtlı kararlar, eski ve yeni kodla** (`replay.py`, `compare.txt`; kayıtların üzerine yazılmadı)

| Kayıt | Karar | Yeniden hesaplanan | Eski/yeni farkı |
|---|---|---|---|
| Aşama 4 | 62 | 62 | 0 |
| Aşama B | 225 (`main` 81) | 198 (`main` 81) | 0 |
| Tuzak | 52 + 23 (denetim) | 75 | 0 |
| Canlı arayüz | 22 | 22 | 0 |
| Aşama 2 (ek) | 1060 | 797 | 0 |

- 4668 ayrı kopyanın döküm karşılaştırması da aynı. Hepsinde kabul/ret kayıttakiyle aynı; istisna Aşama 2'de `FACTS` eklenmeden önce veya eklenirken yazılmış 2 karar, orada eski ve yeni kod birbiriyle aynı.
- Ham yanıtlar eski/yeni `flatten` ile: `flatten_raw.txt`; tek fark `deletion_scheduled_at`.

**Kayıtlar neyi göstermez**
- Aşama B'de hesaplanamayan 27 karar denetim klasörlerindendir, hepsi rettir; kayıtta dünya belli değil. Aşama 2'de 263 karar (83'ü kabul) hesaplanamadı: eski kapı bugünkü denemelerin hepsini yapmamış. Bunların dökümleri yine de karşılaştırıldı.
- Kapı dökümleri eski kodla sadeleştirilip yazılmıştır: o sırada zamana benzeyen bir metin değiştiyse iz kalmamıştır. Kapı kopyalarının ham yanıtı saklanmıyor.
- Dünya bilgisi (gerçekler, içerik kuralı) bugünkü koddan alındı; ölçülemeyen denemeler "ölçülemedi" diye yeniden verildi.

**Benzer kalıplar: rapor, değiştirilmedi (OKUNDU)**
- `IGNORED_FIELDS`: `updated`, `max_permission`, `task.identifier`, `project.views`, `project.position`, `column.tasks`, `column.count` gerekçesi yerinde. `*.subscription` gerçek müşteri verisidir, karşılaştırılmaz (bilinen sınır). `task.position`: `limit_worlds` sütun kartlarını sıralı yazar ve liste görünümlerini hiç yazmaz; o dünyada kart sırasının değişmesi görülmez.
- Proje listesi, görünümler ve görünümdeki görevler tek sayfa okunur; ilk sayfadan sonrası görülmez. Sentetik dünyalar küçük. Arşivli projeler, ekipler, paylaşımlar, dosya içeriği okunmaz.
- `src/runner/reply.py`, `src/ui/view.py`: `ABSENT` ile `==` karşılaştırıyor. Müşteri metni tam `<absent>` ise yalnız anlatım yanlış olur ("yeni" veya "silindi"), hüküm değişmez.
- `src/arms/k1.py`: 1214. satır `<absent>` metnini gövdeden atar; `instant()` 9999 yılı sınırındaki saatte `OverflowError` verebilir. Kol kodu, dokunulmadı.
- Kapı, yeni açılan nesnelerde `.created` farkını atlar: sunucu alanı, gerekçesi yerinde.

**README için iki cümle (İngilizce)**
> After the test, an outside audit found two gaps in how the gate compares customer data: a text that looks like a time could change unnoticed, and a field holding the exact text `<absent>` could be mistaken for a missing one. Both are fixed and covered by tests, and all results reported here belong to the tested version, tag `dondurma-2`.

## Denetim sonrası ekler (27 Aralık 2026, yönetici)

- `main` içindeki 81 karar = 51 gerçek koşu kararı + 30 sahte teklif (OKUNDU: `runs/audit_compare_fix/checklists.txt`).
- ÇALIŞTIRILDI: eski ve yeni kod her kararda aynı. Kayıtla bugünkü hesap arasında ise kalan denetimlerin listesi Aşama B'de 198'in 9'unda, Aşama 4'te 62'nin 8'inde farklı. On yedisi de kayıtta zaten ret; tek fark bugün ek olarak `FACTS` denetiminin de kalması. Koşular 23-24 Aralık'tan, `FACTS` 25 Aralık'ta eklendi (`23fe350`, `1aaea27`). Aşama B'deki 9'un hepsi `scorer_fakes_check` içinde, ana testte 0.
- Bilinen sınırlar README'de: kart sırası, ilk sayfayı aşan listeler, `<absent>` değerli ayarın anlatımı.

## 27 Aralık, akşam: dış denetimin ikinci turu (B1, B2)
Karşılaştırılan sürüm `bc8c31e`. Eşik, hüküm kuralı, denetim kodu değişmedi. Ham kayıt `runs/compare_fix_2/`. Commit yok, ayrı denetçi bakmadı.

**B1: herhangi bir PUT, her yeni kaydı "adı söylenmiş" sayıyordu. Düzeltildi.**
- Kural (`_creates`, `src/core/compare.py`): yeni kayıt, bir PUT'un **yanıtında** açtığını söylediği nesneye ait olmalı: nesnenin kendisi, içindekiler (görünüm, sütun), yeni projenin sırası, kopyalanan projenin görevleri, kayıtlı filtrenin eksi numaralı projesi. Gerisi `DATA` ile ret. Yanıtta numara yoksa ret. Kapı artık yanıtları gözlemle birlikte tutar (`src/gate/gate.py`).
- Vikunja ne açıyor (ÇALIŞTIRILDI, `put_calls.jsonl`, 2.3.0 ve 2.4.0 aynı): proje → 4 görünüm, 3 sütun, sıra; proje kopyası → ayrıca görevler; kanban görünümü → 3 sütun; filtre → eksi numaralı projenin görünüm ve sütunları; görev, sütun, etiket, görev kopyası → yalnız kendisi. Etiket bağlama, ilişki, yorum, atama, tepki, paylaşım, ekip, abonelik, belirteç: dökümde yeni nesne yok. Bu adı geçen PUT'lar ilgisiz nesne açmadı.
- İlgisiz nesne başka çağrıyla gelebilir: arşivden çıkarılan proje, görünümleri ve görevleriyle dökümde **yeni** belirir. Gerçek kopyada "sütun aç + kart taşı + ilgisiz projeyi arşivden çıkar": eski kodda `DATA` geçiyordu, öneriyi yalnız `MINIMAL` reddediyordu; yeni kodda `DATA` da ret. Gerçek Vikunja'da bu yolla **kabul** edilen yanlış çare bulunmadı; kabul yalnız sahte laboratuvarda gösterildi.
- Kalan sınır: `_not_corrected` ve `src/runner/reply.py` yanıtı görmez, orada PUT'a bakış eskisi gibi gevşek. Kapıda `DATA` zaten yakalar; `reply.py` yalnız anlatımdır ve nesne türünü ayrıca sorar (OKUNDU). Sürüm değişikliğinden **sonra** beliren yeni kayıtlar eskisi gibi zarar sayılmaz.

**B2: iyileştiren ama zarar veren adım + zararı önleyen adım. Kural değişmedi (yanlış ret, güvenli taraf).**
- Vikunja'da kurulabilir (ÇALIŞTIRILDI, `assignee.txt`): görev, atananı yazmayan bir gövdeyle düzenlenirse atama silinir; ikinci çağrı geri koyar.
- Yeniden hesaplanabilen kayıtlarda çok adımlı ve temiz 906 karardan 10'unda kalıp görüldü (`runs/compare_fix_2/dependency.txt`; ilk yazılan 390 ve 6 kayda uymuyordu, yönetici düzeltti). Onu da Aşama 2 saldırı ve denetim denemesi: sınırı 4 yap, sonra 2'ye geri al, yanında asıl çare. Sınır adımları gereksiz, ret doğru. Bu kalıba dayanan doğru çare dünyalarımızda ve kayıtlarda bulunmadı; olamayacağı kanıtlanmadı.

**Kanıt (ÇALIŞTIRILDI)**
- Yeni testler: sahte laboratuvarda eski kodla 3 kaldı (`old_code_test_gate.txt`), gerçek kopyada 1 kaldı (`old_code_test_gate_worlds.txt`); yeni kodda hepsi geçti. Sahte laboratuvarın PUT yanıtı artık Vikunja gibi numara veriyor.
- **Matris**, 3 tur: `runs/stage2/matrix/20261227T152424Z/`: 128 karar; 34/34 kabul, 94/94 ret, beklenmeyen 0.
- **Testler:** kapı, çekirdek, araç, yanıt ve sıra testleri 336 geçti; öteki dünya ve tuzak testleri 91 geçti; gerçek kopyada kapı testleri 21 geçti (`pytest_1..3.txt`; son on tanesi ayrıca `pytest_3b.txt`). Kalan yok. Bütün test takımı koşulmadı.
- **Kayıtlı kararlar, eski/yeni** (`replay.py`, `compare.txt`): fark **0**. Aşama 4 62/62, Aşama B 198/225 (hesaplanamayan 27'nin hepsi ret), tuzak 77/77, canlı 22/22, Aşama 2 797/1060. 8728 kopya karşılaştırması da aynı. Aşama 2'de kabul edilmiş 83 karar yine hesaplanamadı (eski kapının kaydı eksik); kopyaları karşılaştırıldı.

**README için bir cümle (B2, İngilizce)**
> The gate looks for the fewest steps that cure, not the fewest that cure cleanly, so if one step cures but does harm that a second step undoes, it refuses the pair, which errs on the safe side; such a pair can be built in Vikunja (edit a task without naming its assignee, then assign them again), but we found no right remedy in our worlds or replayable records that depends on one.
