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
