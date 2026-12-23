# Aşama 3 denetimi: araç kutusu, koşucu, puanlayıcı

23 Aralık 2026, 09.29-09.35 TSİ. Denetçi bu kodu yazmadı, düzeltmedi. **Hüküm: KALDI** (2 engel).

Kapsam: `src/toolbox/`, `src/runner/`, `src/scorer/` (commit edilmemiş; denetim boyunca değişmedi). `src/worlds/` denetim sırasında değişti, `src/gate/` geliştiriliyor. Kol kodu (`src/arms/`) henüz yok. Gerçek model çağrısı yapılmadı, `.env` okunmadı.

Kayıtlar `runs/audit_stage3/tools/`. Komut: `PYTHONPATH=runs/audit_stage3/tools .venv/bin/python runs/audit_stage3/tools/<ad>.py`; çıktı aynı adlı `.txt`. `cap3.py` iş parçacığını 3 ile sınırlar.

| Kontrol | Betik | Sonuç |
|---|---|---|
| Yapanın testleri + `test_core` | `pytest_builder.txt` | 147 geçti |
| Araç kutusunu bozma | `toolbox_audit.py` | **2 engel** |
| Kolun gördükleri, 5 dünya ve eşli fark | `cases_dump.py`, `pairs_audit.py` | sızıntı bulunmadı |
| Kota, sahte saat ve 3 gerçek süreç | `quota_audit.py` | geçti |
| Koşucu: kill -9, 429, iki koşucu | `runner_audit.py` | geçti, küçük bulgular |
| Puanlayıcı, elle yazılmış kayıtlar | `scorer_audit.py` | hesap doğru, küçük bulgular |

## Engeller

### E1. HTTP 500 "belirti kalktı" sayılıyor (ÇALIŞTIRILDI)
`src/toolbox/tools.py`, `_run`: denetim adımının yanıtı 5xx veya JSON dışı olsa da `evaluate` çağrılıyor.
Deney: Dünya 1, denetim "kart taşıma 412 verir". Etkisiz bir ayar denendi, taşıma isteğine hata enjekte edildi:

| Enjekte | `symptom_present` | h1 (doğru açıklama) | h2 (yanlış) |
|---|---|---|---|
| 500 | **False**, hata yok | **REFUTED** | **SUPPORTED** |
| 502 + HTML | **False** | **REFUTED** | **SUPPORTED** |
| 200 + HTML | **False** | **REFUTED** | **SUPPORTED** |
| süreç öldü, sonra 500 | **False** | **REFUTED** | **SUPPORTED** |
| süreç öldü (bağlantı koptu) | None, iade | OPEN | OPEN |
| zaman aşımı | None, iade | OPEN | OPEN |

REFUTED kalıcı olduğu için tek bir 500, doğru hükmü o koşuda imkânsız kılar. Kuramsal değil: başka ajanın kaydında gerçek Vikunja tek istemciyle 300 istekte 3 kez 500 verdi (`runs/stage1/http500/single_client.json`, OKUNDU). TASARIM bölüm 5 "5xx gözlem değildir" diyor; kapı buna uyuyor, araç kutusu uymuyor. Testlerde bu durum yok.

### E2. Kapının ölçüm hatası öneri hakkını yiyor ve sonuç sayılıyor (ÇALIŞTIRILDI)
`propose_verdict`, `GateResult.measurement_failed` alanına bakmıyor; `Budget.refund_proposal` hiç çağrılmıyor.
- Kola "This does not use up a proposal" deniyor, ama kalan hak 0 ve koşu bitmiş oluyor.
- K3'te (tek öneri) koşu `completed` / NOT_PROVEN kapanır; puanlayıcı bunu eksik değil "not proven" sayar. K4 - K3 farkını bozar.
- TASARIM ayrıca art arda iadenin sınırlanmasını istiyor; o da yok.
- Kaynağı uyum boşluğu: çekirdek sözleşme 09.27'de, araç kutusundan (09.19) sonra değişti. Düzeltme yine araç kutusunda.

## Küçük bulgular
1. **Yutulan LLM hatası sonuç oluyor.** Kol `LLMError` yakalayıp dönerse koşu `completed` / NOT_PROVEN olur (üç kez 500 ile denendi). Koşucu yalnız kotayı hatırlıyor. Kol 429'u `BaseException` ile yutup NOT_PROVEN önerirse kota durması da `completed` olur ve toplu koşu sürer. Kollar yazılmadan kapatılmalı.
2. **Sahte çare ölçütü eski motorla da MET.** Sahte çareler başka kodla (`engine_sha256` farklı) denenmişse yalnız uyarı çıkıyor. "Denenmedi" sayılmalı.
3. **Müşteri yanıtı yok.** TASARIM'daki koddan üretilen yanıt şablonunu yazan kod yok. `replay.json`, modelin `draft_reply` metnini "doğrulanmadı" etiketi olmadan taşıyor ve beklenen ölçümleri içermiyor. Çürütülmüş açıklama yalnız `draft_reply` içindeyse puanlayıcı 0 ihlal der (denendi). Ölçüt yalnız seçilen açıklamanın imzasını ölçer; raporda böyle yazılmalı.
4. **Saçma çare kısmen yakalanıyor.** Sunucu `Asia/Karachi` "remedy of another kind" olarak ayrılıyor; profil `Asia/Karachi` "as expected" sayılıyor, çünkü yalnız değişiklik türü karşılaştırılıyor, değer değil.
5. Aynı koşu iki kez 429 alırsa üçüncü kez hiç koşulmaz, `--retry-failed` ile de. TASARIM bölüm 9'a uygun, ama koşu kalıcı eksik kalır.
6. Kota dosyasının son satırı yarım kalırsa bütün çağrılar `JSONDecodeError` ile durur. Güvenli yönde, ama elle onarım ister.
7. Kol içe aktarma testi yalnız `import` satırlarına bakıyor; `importlib` ve `open("truth.json")` görülmez. Kol kodu gelince elle okunmalı.

## Geçenler
- **Bütçe:** 30 iş parçacığı, bütçe 3: 3 deney çalıştı, 27 reddedildi. 10/2 sınırı ve hatalı isteğin ücreti yapanın testlerinde yeniden geçti. K1 ve K4: 10 deney, 2 öneri.
- **Yalıtım:** projeler silindi, sürüm değiştirildi; sonraki kopya aynı, kurulu sürüm 2.3.0, kaynak özeti aynı.
- **Sızıntı:** beş `Case` ve araç çıktıları otomatik tarandı; eşlerin farkları okundu. 4 ve 5: yalnız saat dilimi, zaman yazımı ve yükseltmeden sonra görünen görev farklı. 1 ve 2: farklar panonun kendisinden. `/info`, hata metinleri, açılmayan ayar iletisi, `data_changes` ve zayıf çareye kapı yanıtı eşlerde aynı. Yol, süreç adı, port veya süre görülmedi. Döküm tekrar alındığında aynı.
- **Dışarı istek:** webhook uç noktası kapalı (404), dinleyiciye istek gelmedi.
- **Kota:** 10.59.50 TSİ'de sayaç 301, 11.00'de 0. Gün 479'da durdu (503, 429 ve yanıtsızlar dahil). 60 saniyede en çok 11 çağrı. 3 gerçek süreçte 9 çağrı 5'er saniye arayla. Kopan bağlantı sayıldı. 25/1 sınırı yapanın testlerinde geçti.
- **Koşucu:** 429'da durdu; ikinci çalıştırma yalnız eksikleri koştu, eski dosyalar bayt bayt aynı. Çalışan koşuya ikinci koşucu dokunmadı. kill -9 sonrası `crashed`; yalnız `--retry-failed` ile yeni klasörde tekrarlandı. İstem, kol ve motor özeti ile iz hedefi kayıtlı. JSONL etiketi: "not a Future AGI trace".
- **Puanlayıcı:** eşikler PLAN ile aynı (12/15, 0, 0/6, 2/3, bütün izler). 12/15 MET, 11/15 NOT MET; karma 1/3 NOT MET. Ulaşan yanlış 1 ve modelin yanlış iddiaları 4 ayrı sayıldı. Yanlış hükümden sonra çöken koşu gizlenmedi. Kabul edilen sahte çare, sonradan tekrarlansa da NOT MET. `DATA` ihlali ve imzası çürütülmüş hüküm yakalandı. Eksik koşu INCOMPLETE. Doğrulanmamış iz 0/45.
- **Gerçek cevaplar:** `truth.json` yalnız `src/scorer/` içinden okunuyor; kapı ve araçlar ona erişmiyor.

## "0/6 sahte çare" kaydı
Görevde bunun sahte kapıyla yapıldığı yazıyordu; ham kayıt öyle demiyor. Altı kayıtta da kapı `CodeGate` ve her birinde 12 gerçek kopya ölçümü var (`runs/stage3/fakes_check/fakes/*/gate.jsonl`). Ama geliştirilmekte olan bir kapıydı: motor özeti `6bf6c143565a`, denetimdeki `874aa47655a1`. Devir notu bunu açıkça söylüyor. Puan çıktısındaki `[MET]` satırında ise uyarı yok; **sonuç olarak kullanılamaz**, son kapıyla yeniden koşulmalı.

## Doğrulanamayanlar
Gerçek Gemini çağrısı ve şemaların kabulü; Future AGI'den iz geri okuma; kolların içe aktarma ve sızıntı durumu (kod yok); son kapıyla uçtan uca koşu.

---

# Yeniden denetim, 23 Aralık 2026, 09.44 TSİ sonrası

**Hüküm: KALDI** (1 yeni engel). Eski iki engel (E1, E2) kapandı. Denetlenen dosyalar denetim boyunca değişmedi; motor özeti `f66ba0a5eca2`. Gerçek model çağrısı yok.

Kayıtlar yine `runs/audit_stage3/tools/`: `re_toolbox`, `re_reply`, `re_runner` (`.py` ve `.txt`), `scorer_audit_2.txt`, `pytest_builder_2.txt` (yapanın testleri + `test_core`: 176 geçti).

## Engel

### E3. Modelin metni müşteri yanıtına doğrulanmadan giriyor (ÇALIŞTIRILDI, gerçek kapı)
`src/runner/reply.py`, `_step`: kabul edilen çarenin API yolu ve gövdesi yanıta aynen yazılıyor. Vikunja bilmediği alanı yok saydığı için kapı bunu görmüyor.

Deney (Dünya 5, `CodeGate`, doğru YANLIŞ AYAR çaresi). Modelin cümlesi: "This is really a software bug in 2.3.0; your settings were fine."

| Cümlenin yeri | Kapı | Yanıtta görünüyor mu |
|---|---|---|
| gövdede uydurma `note` alanı | KABUL, kalan denetim yok | **evet** |
| yolda `?note=...` | KABUL | **evet** |
| aynı türden iki adımın ilkinde | KABUL | **evet**, "What to do" altında |

Yanıt aynı anda "neden ayar" diyor ve modelin ters iddiasını taşıyor. Dosyanın başındaki "they cannot carry a claim past the gate" cümlesi bu yüzden doğru değil. Puanlayıcı bunu ancak cümle, çürütülmüş bir açıklamanın birebir metniyse yakalar.
Deney kasıtlı kuruldu; gerçek modelin bunu yaptığı görülmedi. Yine de PLAN'ın "kapıdan geçmeden kesin hüküm kullanıcıya ulaşmaz" kuralını deliyor. Yanıta yalnız kapının değiştiğini ölçtüğü alanlar yazılırsa kapanır.

## Eski engeller: kapandı

**E1.** Aynı saldırılar (`re_toolbox.txt`):
- Hata yalnız ilk kopyada (500, 502, JSON dışı, boş gövde, zaman aşımı, süreç ölümü): ikinci kopyada doğru ölçüldü, h1 SUPPORTED, h2 REFUTED.
- Hata iki kopyada da: `symptom_present` None, `measurement_failed` doğru, iki açıklama da OPEN, deney iade.
- Döküm hatası (500, HTML, null, zaman aşımı), eylemde 500 ve eylemde JSON dışı yanıt: aynı sonuç.
- Yalnız ek okumada kalıcı 500: 500 olduğu gibi gösteriliyor, belirti ayrı ve doğru ölçülüyor.

**E2.** Kapı ölçemeyince öneri geri veriliyor. İkinci ölçülemeyen öneri koşuyu `gate_measurement` ile bitiriyor; K3'te ilki bitiriyor. Hüküm ve yanıt yazılmıyor. Kol durmayı yutsa veya ardından NOT_PROVEN önerse de sonuç sayılmıyor. Bayraksız yeniden koşmuyor, `--retry-failed` ile koşuyor.

## İade ile fazladan deney kazanılabilir mi?
Hayır. Kol bilerek hep bozulan bir denetim kullandı (JSON dönmeyen `/avatar/mira`): 3 iade, sonra her deneme ücretli; 13 denemede 0 yararlı sonuç. 3 iadeden sonra yine en çok 10 geçerli deney yapılabildi. İade edilen deneyde yanıtlar siliniyor. Kalan tek bilgi hangi adımın bozulduğu; bu, önceki eylemin 2xx döndüğünü en çok 3 kez bedava söyler (OKUNDU). Sınır K1 ve K4'te aynı.

## Yanıtın doğruluğu
| Durum | Sonuç |
|---|---|
| Yazılım hatası, yanlış ayar | Yazılan her ölçüm kapıda geçmiş bir denetime dayanıyor |
| İki neden, geçici çare | "Temporary solution" diyor, kalıcı adımları veriyor (RETURNS) |
| İki neden, 2.4.0 ile | "Stayed away" (HOLDS) |
| Gereksiz adım | Ayrı listeleniyor |
| Ret, NOT_PROVEN | Neden söylenmiyor |
| Teknik hata, kota | Yanıt yok |
| K2, kapısız | "This answer was not tested" diyor, ama ilk cümle nedeni kesin söylüyor |

`draft_reply` ve açıklama cümlesi yanıta girmedi; taslak yalnız `events.jsonl` içinde `unverified_draft_reply` adıyla duruyor.

## Eski küçük bulgular
Kapananlar: yutulan LLM hatası `llm_error`; yutulan 429 `quota`, toplu koşu duruyor; eski motorla denenen sahte çareler "6 not tested"; saçma profil saati artık beklenen çare sayılmıyor; yanıt koddan üretiliyor; `replay.json` taslağı taşımıyor.
Değişmeyenler: iki kez 429 alan koşu bir daha koşulmuyor (TASARIM'a uygun); kota dosyasının yarım son satırı bütün çağrıları durduruyor (güvenli yönde); içe aktarma testi `importlib` ve `open` görmüyor.

## Yeni küçük bulgular
1. Kota sınırını aşan tek istek `ValueError` veriyor. Kol bunu yutup NOT_PROVEN önerirse koşu `completed` sayılıyor.
2. Uygulamadan gelen 429 ve gövdesi `null` olan 200 gözlem sayılıyor. İkisi de yalnız enjekte edildi, Vikunja'da görülmedi.
3. K2 yanıtının ilk cümlesi, denenmediğini baştan söylemeli.
4. Yanıt kısa değil: proje nesnesinin tamamı JSON olarak, geçici çarede iki kez yazılıyor. E3'ün düzeltmesi bunu da çözer.

## Sahte çareler
`runs/stage3/check_20261223T063956Z/fakes/`: `CodeGate`, 6 ret. Motor özeti `ee679ab563e9`, şimdiki kodla aynı değil; puanlayıcı bunları doğru biçimde eksik sayar. Dondurulan kodla yeniden koşulmalı.

## Doğrulanamayanlar
Gerçek Gemini, Future AGI'den iz okuma, kollar (kod yok).

---

# Üçüncü denetim: yanıt düzeltmesi, 23 Aralık 2026, 09.58-10.06 TSİ

**Hüküm: GEÇTİ.** E3 kapandı, engel yok. Kapsam: `src/runner/reply.py`, küçük bulgular, 429 ayrımı, gerçek kapı ve iadeler. Denetlenen dosyalar bu sürede değişmedi. Bu arada eklenen `src/arms/` denetlenmedi.

Kayıtlar `runs/audit_stage3/tools/`: `re3_reply`, `re3_short`, `re3_runner_a`, `re3_runner_b` (`.py`, `.txt`), `pytest_builder_3.txt` (yapanın testleri: 137 geçti). En çok 2 paralel kopya.

## Modelin metnini yanıta sokma denemeleri
Kendi denemelerim gerçek `CodeGate` ile (`re3_reply.txt`, `re3_short.txt`):

| Yol | Sonuç |
|---|---|
| Çarenin açtığı sütunun başlığı | KABUL; yanıtta yalnız "a new column" |
| Açıklama cümlesi ve `draft_reply` | Kabul edilen hiçbir yanıtta yok |
| Uydurma alan, Unicode ve satır sonu, açıklama kimliği, kullanıcı adı, `frontend_settings` (tek öneride) | Kapı reddetti (`DATA`), yanıt metinsiz |
| Proje açıklaması | Kapı reddetti (`DATA`) |
| Yeni proje ve etiket başlığı | Kapı reddetti (`MINIMAL`) |
| Metin olarak saat değeri | Değer yazılmıyor, inceleyenin kaydına yönlendiriliyor |
| Başka projenin öneki, `NOTYOURBUG` | **Görünüyor**, bkz. küçük bulgu 1 |

E3'ün asıl yolları (uydurma gövde alanı, sorgu parametresi, gövdedeki `headers`; altı Unicode ve satır sonu hilesi) `tests/test_reply.py` içinde gerçek kapıyla ve KABUL edilen çareyle deneniyor; yeniden çalıştırdım, geçti.
- **Gerçek HTTP başlığı:** `Action` ve `ApiCall` içinde başlık alanı yok; model başlık gönderemiyor (OKUNDU).
- **Kalıcılık notu:** üç sabit cümleden biri; kalıcı adımlar da aynı süzgeçten geçiyor (OKUNDU, yapanın testi geçti).

Yazılan adımlar ölçümle uyumlu: kart taşıma, yeni sütun, önek, konum 0 ve gereksiz adım doğru anlatıldı. K2 yanıtı artık "nothing was tested" ile başlıyor ve öneriyi anlatmıyor.

## 429 ayrımı
- **Vikunja 429:** ölçüm hatası. Deneyde hipotezler OPEN kaldı ve deney iade edildi.
- **Gemini 429:** toplu koşu durdu (`quota`), sonraki koşular başlamadı. Yeniden çalıştırınca yalnız eksikler koştu, eski dosyalar bayt bayt aynı. Kol 429'u yutsa da durum `quota`.

## Gerçek kapı ve iadeler
- `runner` ve `scorer` komutları `gate.CodeGate` kullanıyor; puanlayıcı başka kapıyı reddediyor.
- Araç kutusu + `CodeGate`, ilk öneri yargılanırken `GET /projects` 500 veya 429: `MEASUREMENT`, kalan hak 2. Hata kalkınca aynı öneri kabul edildi, kalan hak 1. İade `core.Budget.refund_proposal` ile yapılıyor.

## Küçük bulgular
1. Yanıtta modelin seçtiği en çok 10 karakterlik tek bir büyük harfli sözcük görünebiliyor: `Change identifier of the project "Inbox" from empty to "NOTYOURBUG"`, "Also tried, but not needed" altında. Gerçekten yazılmış bir önek değeri ve tırnak içinde; cümle veya hüküm taşıyamaz. İstenirse yalnız müşterinin söylediği önek gösterilebilir.
2. Kapının `_broken` işlevi 429'u ayrıca saymıyor. Okumada sorun yok (denendi). Çarenin kendi isteği 429 alırsa öneri `ACTIONS` ile reddedilebilir (OKUNDU). Kapı bu denetimin konusu değil; Vikunja'da 429 görülmedi.
3. İki kez 429 alan koşu üçüncü kez koşulmuyor; TASARIM'a uygun.

Kapananlar: sınırı aşan istem yutulunca durum `arm_error`; Vikunja 429'u gözlem sayılmıyor; K2'nin ilk cümlesi; yanıt uzunluğu.

## Doğrulanamayanlar
Gerçek Gemini 429'u (yerel taklit sunucu kullanıldı), Future AGI'den iz okuma, `src/arms/`. Sahte çareler dondurulan kodla yeniden koşulmalı (şimdiki motor özeti `35719c784275`).

---

# Dördüncü denetim: pilot düzeltmeleri, 23 Aralık 2026, 17.25-17.35 TSİ

**Hüküm: KALDI.** Bir engel (E4), aynı yerden doğan bir sızıntı (E5). Denetlenen: `e4e7eef` üzerine commit edilmemiş `src/toolbox/` ve `src/runner/`; dosya özetleri denetim boyunca değişmedi. `src/gate/` kapsam dışı. Gerçek model çağrısı yok. En çok 2 kopya.

Aksi yazmıyorsa hepsi ÇALIŞTIRILDI. Betikler ve çıktılar: `runs/audit_stage3/tools/re4_{free,secret,fuzz,state,runner,k1k4}.{py,txt}`. Çalıştırma: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=runs/audit_stage3/tools .venv/bin/python runs/audit_stage3/tools/<betik>.py`.

## Engel

**E4. Ücretsiz hata, ücretli deneyin yerini tutuyor.** `check_symptom` adımları durum değiştirebilir (POST, PUT). Kontrol gerçek kopyada koşuyor, sonra koşul okunamazsa istek "ücretsiz" geri çevriliyor; hata metni de yanıtın HTTP kodunu, anahtarlarını, liste uzunluğunu veya tek değerini yazıyor (`tools.py` `_run`, `is_new` dalı; `parsing.py` `unreadable`, `_follow`, `_kind`).

`case-qvte` ve `case-hzmo` kopyalarında, bilerek yanlış yol `body.nokey` ile:

| Kontrolün adımları | Ücret | Hata metninin söylediği |
|---|---|---|
| kartı taşı | yok | `in the HTTP 412 answer of step 0` (belirti var) |
| sütun sınırını 0 yap, kartı taşı | yok | `in the HTTP 200 answer of step 1` (belirti yok) |
| sütun sınırını 100 yap, kartı taşı | yok | `in the HTTP 200 answer of step 1` |
| sınırı değiştir, `body.limit.x` | yok | `body.limit is the single value 100` |

Bu, `try_actions` deneyinin aynısıdır: 10 ücretli deneye 10 ücretsiz yapılandırma deneyi eklenir. On birinci istekten sonra ücret alınıyor, ama bilgi yine veriliyor. Metindeki "Nothing was measured" bu durumda doğru değildir; kopya koşmuştur. Hipotez kaydı değişmiyor, yani kanıt üretilemiyor; kazanılan yalnız bilgidir. Sürüm ve sunucu ayarı bu yolla denenemez.

Metni kısaltmak yetmez: `body.bucket` gibi yalnız başarıda var olan bir yolda "ücretsiz geri çevrildi" cevabının kendisi "başarısız oldu" demektir (OKUNDU, koddan çıkarım).

Kapanma ölçütü: durum değiştiren adımı olan bir kontrol kopyada koştuysa ücretlenmeli, ya da ücretsizlik yalnız bütün adımları GET olan kontrole tanınmalı. GET için bilgi zaten `read_state` ile ücretsizdir.

**E5. Aynı hata metni çıktı süzgecini atlıyor.** `unreadable` süzülmemiş gövdeyi alıyor. `/info` için `read_state` `frontend_url` alanını `<redacted>` gösteriyor; `body.frontend_url.x` koşulu ise `http://127.0.0.1:<kapı>/` değerini modele yazıyor. Dünyaya özgü `private_paths` maskesi de bu yolda uygulanmıyor (OKUNDU). Bu, ücretli "after these actions" hatasında da geçerli. Oturum anahtarı alınamadı: `/tokens` yasak, `/user/token` 400 verdi. Kapanma ölçütü: metin, kola gösterilen süzülmüş yanıttan üretilmeli.

## Ölçütler

| Ölçüt | Sonuç |
|---|---|
| Ücretsiz hata bilgi sızdırmaz, deney yerine geçmez | **KALDI**: E4, E5. Kopya koşmadan reddedilenler (yanlış sürüm, ayar, yol, biçim, kontrolsüz deney) temiz: ölçüm yok, kayıt yok |
| Şema ile doğrulayıcı aynı | Geçti, küçük farklarla. 60.000 rastgele istek, bağımsız yazılmış şema denetleyicisi; çökme 0 |
| İletiler cevaba yönlendirmiyor | Geçti. İzinli değerler vakanın kendisinden: bütün sürümler, bütün ayar adları, dört hükmün hepsi |
| Durum gösterimi sızdırmıyor | Geçti. Beş vakada tarama boş, zarf 0. Çiftlerde şikâyet ve müşteri bilgisi aynı |
| Gösterilen yollar kontrolde çalışıyor | Geçti. Beş vakanın durumundaki 6.368 uç yolun hepsi gerçek kopyada doğru çıktı |
| 503 tekrarları | Geçti (aşağıda) |
| K1 ile K4 aynı | Geçti. Aynı `ArmToolbox`, aynı bütçe; yazılı (K1) ve JSON (K4) çağrıda ücret dizisi aynı: 10 ücretsiz, sonra ücretli. E4'ten uygulamada yalnız K4 yararlanabilir, çünkü K1 sabit kod |

## 503 tekrarları (yerel taklit sunucu, sahte saat)

| Durum | Sonuç |
|---|---|
| K3, 503 sonra 200 | completed; 2 istek, defterde 2 |
| K2, 3x503 sonra 200 | completed; 4 istek; bekleme 5, 15, 45 s |
| K3, 4x503 | llm_error (altyapı); yalnız `--retry-failed` ile yeniden koşuyor |
| 503 sonra 429; yalnız 429 | quota; 3 koşuluk küme ilkinde durdu |
| K4, 25 turun her birinde 503 | 25 tur tamam, 50 istek, hepsi defterde |
| 477 kullanılmışken sürekli 503 | 479'da durdu, quota |
| 453 kullanılmışken K4, tur başına bir 503 | 479'da durdu, quota |

60 saniyede en çok 12 istek görüldü.

## Yapanın testleri
`test_requests`, `test_toolbox`, `test_runner`, `test_reply`, `test_arms_llm`, `test_core`: 239 geçti (`pytest_builder_4.txt`). Kapı testleri koşulmadı. Bu testler E4 ve E5'i yakalamıyor.

## Küçük bulgular
1. Şemada olmayan, yalnız açıklamada veya iletide yazan kurallar: adım numarası aralığı, en çok bir VERSION, yol karakterleri. Bilinmeyen alan reddediliyor ama şemada `additionalProperties: false` yok. Ters yönde tek fark, isteğe bağlı alanda `null` kabulü.
2. Tekrarlar ayırmanın (`reserve`) dışında. 440 kullanılmışken 25 istek ayırmış ikinci koşu, birincinin tekrarları yüzünden hiç istek yapamadı. Günlük sınır aşılmıyor; koşu quota olarak yarım kalır.
3. K4 istemi hâlâ `"omitted_fields"` altında liste var diyor (`src/arms/common.py:137`); yeni gösterimde bu alan yok. `core/types.py:272` açıklaması da eski.
4. K4 en kötü durumda 25 turda 100 istek yapabilir. `plan` çıktısı tekrarların ayrı olduğunu söylüyor, sayı vermiyor.

## Doğrulanamayanlar
Gerçek Gemini 503 ve 429 davranışı; gerçek modelin E4'ü kullanıp kullanmayacağı; `src/gate/` değişiklikleri.

Not: `case-rbyo` / `case-nfgi` çiftinde `service.timezone` farklı (America/New_York / UTC); `case-qvte` / `case-hzmo` çiftinde görünüm süzgeci ve `/filters/N` yolu farklı. Bunlar dünyaların kendi verisidir; ilki `e4e7eef` sürümünde de vardı, yeni gösterimden gelmiyor.

---

# Beşinci denetim: yalnız E4 ve E5, 23 Aralık 2026, 17.40-17.45 TSİ

**Hüküm: KALDI.** E4'teki yol ve E5 kapandı. Aynı ölçüt ("hiçbir yoldan ücretsiz bilgi") başka bir yoldan hâlâ kırılıyor: E6. Dosya özetleri denetim boyunca değişmedi. Hepsi ÇALIŞTIRILDI; betikler ve çıktılar `runs/audit_stage3/tools/re5_{giveback,oracle,norun}.{py,txt}`, eski saldırıların tekrarı `re5_rerun_{free,secret}.txt`.

## Engel

**E6. İade edilen deney sonucu ele veriyor.** 5xx yanıtı iki kopyada da gelirse deney iade ediliyor (koşu başına 3). Yanıtın bozulması, denenen değişikliğin sonucuna bağlanabiliyor. Vikunja 2.3.0'da `GET /tasks/{id}/assignees` var olan görevde hep 500, olmayan görevde 404 veriyor. Kontrol:

1. `PUT /projects/{p}/tasks`, dolu sütuna yeni görev
2. `GET /tasks/{oluşacak id}/assignees`
3. koşul: adım 0 `status` != 201

| Deney | `case-hzmo` ve `case-qvte` | Anlamı |
|---|---|---|
| dokunulmamış kopya | ücretli, 412 ve 404 | belirti var |
| sınır aynı kalsın | ücretli, belirti var | çare değil |
| sınır 0 | **iade**, `measurement failed` | görev oluştu, belirti yok |
| sınır 0, dördüncü kez | ücretli | iade sınırı doldu |

"İade edildi" cevabı "çare işe yaradı" demektir ve en çok 3 kez ücretsizdir. Hipotez kaydı değişmiyor, yani kanıt üretilemiyor. Modelin 500 hatasını bulup (`read_state` ile ücretsiz görülür) bilerek kullanması gerekir; pratikte olasılığı düşük, ama ölçüt yol ayırmıyor.

Bu yol ikinci denetimde de vardı. Orada "iadeler fazladan yararlı deney vermiyor" demiştim; sonuca bağlı bozulmayı denememiştim, o hüküm eksikti.

Kapanma ölçütü: iade kararı, kolun kendi isteğinin sonucuna bağlı olmamalı. Örneğin iki ayrı kopyada aynı adımda aynı biçimde bozulan istek rastgele arıza değildir ve ücretlenebilir.

## E4: kapandı
- Eski saldırıların kopyada koşan bütün istekleri artık ücretli.
- Ücretsiz geri çevirme kopya başlatmıyor: 10 ücretsiz istekte (yol, biçim, sürüm, ayar, kontrolsüz deney, hipotezli istek) 0 kopya, 0 kayıt; on birincisi ücretli.
- Karar yalnız istek ile kola önceden gösterilmiş durumdan hesaplanıyor (OKUNDU: `unreadable_in_state`, `_known`). Bu yüzden 10 hataya bölmek, hata türlerini karşılaştırmak veya süre yeni bilgi vermez. Gösterilmemiş beş yol denendi, hepsi ücretli. Sonuçta süre alanı yok.

## E5: kapandı
Hata metinleri sabit cümle, alan adı ve sıra numarası taşıyor; değer, HTTP kodu, anahtar adı, liste uzunluğu yok. Ücretli hatalarda da öyle. `body.frontend_url.x` artık adres yazmıyor. Metin ayrıca `clean_error` süzgecinden geçiyor.

## Öteki kontroller
- 114 istek, limit çiftinin iki dünyasında, dokunulmamış ve sınırı kaldırılmış kopyada ikişer kez: 5'i her durumda bozuk, kendiliğinden sonuca bağlı olan yok. E6 iki adımı birleştirince çıkıyor.
- Yapanın testleri `test_requests`, `test_toolbox`, `test_failed_measurements`: 187 geçti (`pytest_builder_5.txt`). E6'yı yakalamıyorlar.

## Doğrulanamayanlar
Tarih ve dizin dünyalarında E6'nın eşdeğeri denenmedi. Sürüm değişikliği bu yolla ücretsiz öğrenilemedi (2.4.0'da `assignees` 200 veriyor); başka bir istekle olup olmadığı bilinmiyor.

---

# Altıncı denetim: E6 ve kapı alan adları, 23 Aralık 2026, 18.02-18.10 TSİ

**Hüküm: GEÇTİ.** Engel yok, üç küçük bulgu var. `src/toolbox`, `src/core`, `src/gate`, `src/runner` denetim boyunca değişmedi. `src/arms/{common,k1,k4}.py` denetim sırasında başkası tarafından değiştirildi; kolların metni bu hükmün dışında. Hepsi ÇALIŞTIRILDI; kayıtlar `runs/audit_stage3/tools/re6_*`.

## E6: kapandı

| Deneme | Sonuç |
|---|---|
| Beşinci denetimdeki saldırı (dolu sütuna görev, sonra `assignees`), iki dünya | Çare işlese de işlemese de ücretli; 3 ücretsiz deneme yok |
| Aynı tuzak, önerinin `symptom_check` alanında, gerçek kapı | Öneri iade edilmiyor; geri bildirim düz kontrolle aynı |
| Ücretsiz geri çevirme | 10 istekte 0 kopya; on birincisi ücretli |

## Otomatik tekrar
18 arıza denemesi: 500, sunucunun ölmesi, zaman aşımı; kontrol adımında, okumada ve veri dökümünde; bir kez ve sürekli.
- Hepsi 1 deney harcadı.
- Tek seferlik arızada sonuç, arızasız deneyle aynı; ek olarak yalnız `repeated: true` var (kalan fark zaman damgaları).
- Sürekli arızada yanıt, okuma ve belirti boş; arızanın yeri ve ayrıntısı söylenmiyor. İstisna: kolun istediği `reads` yolu iki kopyada da 500 verirse o 500 yanıtı gösteriliyor; deney ücretli.
- Sonuç bağımlı arızada kol "bozuldu" bilgisini alır, ama ücretini öder ve kanıt sayılmaz.

## `changed_fields` ve `unneeded_fields`
Gerçek kapı, dört dünya (W1, W2, W3, W5), 10 çare; her biri üç kesin hükümle, toplam 30 öneri. Aynı çarede adlar ve görünen hata kodları üç hükümde de aynı. Yani adlar hangi hükmün doğru olduğunu söylemiyor. Görülen bütün adlar kolun kendi çaresinin değiştirdiği alanlar (`project.title`, `settings.week_start` gibi). Yalnız ilgili kod (DATA, MINIMAL) göründüğünde veriliyorlar (OKUNDU: `_feedback`; yapanın testi de geçti).

`unneeded_fields` doluysa çarenin kalanı belirtiyi gideriyor demektir. Bu, ücretli bir deneyin gösterdiğidir ve bir öneri harcar.

## Testler
- Yapanın kayıtları: `part_a2` 194, `part_b` 264, `part_c` 97 geçti. `part_a` 1 kaldı, 193 geçti: `test_gate_details_reach_the_arm_as_fields`, testin aynı kayıt dosyasını iki kez açması (`FileExistsError`). `part_a2` düzeltilmiş tekrarıdır; rapor edilirken kalan koşu da söylenmeli.
- Kendi tekrarım: `test_requests`, `test_toolbox`, `test_failed_measurements`, `test_runner`: 229 geçti (`pytest_builder_6.txt`).

## Küçük bulgular
1. Çareye her zaman 500 veren bir adım (`PUT /user/settings/avatar/upload`) konursa kapı ölçemiyor: ilk öneri iade, ikincide koşu `gate_measurement` ile altyapı arızası olarak bitiyor. Bu, çarenin doğruluğundan bağımsız (sınır 0 ve sınır 3 aynı), yani bilgi vermiyor. Ama kolun kendi hatası ret yerine altyapı arızası sayılıyor; bu koşular raporda ayrıca gösterilmeli.
2. `core/types.py` `Toolbox` açıklaması hâlâ "only an environment fault is refunded" diyor.
3. `part_a` içindeki kalan test (yukarıda).

## Doğrulanamayanlar
W4 (`case-rbyo`) kapı adları denenmedi. Kolların değişen istem metinleri denetlenmedi.

---

# Yedinci denetim: koşucu, kota, tekrar, FORM metni, 23 Aralık 2026, 20.44-20.55 TSİ

**Hüküm: KALDI.** İki engel (E7, E8). Denetlenen: `3a65cec` üzerine commit edilmemiş `src/runner`, `src/toolbox`, `src/scorer` ve bir önceki "hep 500 veren kendi adımı" değişikliği. `src` özetleri denetim boyunca değişmedi. Gerçek model çağrısı yapılmadı; yerel taklit sunucu, sahte saat, gerçek Vikunja kopyaları (en çok 2). Aksi yazmıyorsa ÇALIŞTIRILDI: `runs/audit_stage3/tools/re7_{runner,form}.{py,txt}`, `re7_cli.txt`.

## Engeller

**E7. `--retry-failed`, modelin veya kolun kötü yanıtına ikinci şans veriyor.** `why_skip` yalnız `completed` olanı bitmiş sayıyor; altyapı arızası ile kolun kendi hatasını ayırmıyor.

| İlk koşu | Kaydedilen durum | `--retry-failed` sonrası |
|---|---|---|
| Kolun kodu, modelin yanıtında hata verdi | `arm_error` | yeniden koştu, `completed` sayıldı |
| HTTP 200, `choices` boş veya yok (engellenmiş ya da boş yanıt) | `llm_error` | yeniden koştu, `completed` sayıldı |
| HTTP 400 (geçersiz istek) | `llm_error` | yeniden koştu, `completed` sayıldı |

Puanlayıcı ilk `completed` koşuyu sayar. Kötü yanıt "altyapı arızası" (boş yanıt, 400) veya "kol hatası" satırında listelenir ama yuvanın sonucu ikinci denemeden gelir. Kapanma ölçütü: otomatik ya da istekle tekrar yalnız kolun yanıtından bağımsız arızalara (5xx, 408, bağlantı, kota, ortam, çökme) tanınmalı; kolun hatası ve modelin kullanılamaz yanıtı sonuç sayılmalı.

**E8. Yeniden başlatmadan sonra PID çakışırsa yarım koşu sonsuza dek "running" kalıyor.** Canlılık yalnız kayıttaki PID ile sınanıyor (`_alive`); yeniden başlatmadan sonra aynı PID başka bir programın olabilir, başka kullanıcının süreci de "canlı" sayılır. PID 1 ile denendi: koşu `--retry-failed` ile bile atlandı ("skipped, running") ve ayırdığı kota tutulu kaldı. Olasılığı düşük; olursa yuva, kayıt elle düzeltilmeden tamamlanamaz. Kapanma ölçütü: PID yanında açılış zamanı ya da sürecin başlama zamanı da karşılaştırılmalı (koşu ve kota ayırması için).

## `run --out runs/stage4/main` gerçekten sürüyor mu?

| Durum | Sonuç |
|---|---|
| Kota yetmedi, ertesi kota günü | Evet. 440 kullanılmışken 9 yuvadan 2'si koştu, 480 sınırı aşılmadı; ertesi gün aynı komut kalan 7'yi koştu, her yuvada tam 1 bitmiş koşu |
| Koşu ortasında 429 | Evet, aynı komutla baştan |
| `kill -9`, gerçek komut satırı (K1, 5 dünya) | Kısmen. Bitmiş koşu yinelenmedi, eksikler koştu; **yarım kalan koşu aynı komutla atlandı** (çıkış 1), `--retry-failed` ile bitti. Toplam 5 bitmiş, 1 çökmüş kayıt |
| Yeniden başlatma | `kill -9` gibi; E8 dışında |
| Kota defterinin son satırı yarım | Hayır. `JSONDecodeError` ile durur; satır elle silinmeli. Sessiz kayıp yok |
| İstem, kol kodu veya motor değişti | Reddediyor (üçü de denendi) |

Komut, `.env`'de Future AGI anahtarları yokken `--no-trace-server` olmadan başlamaz (OKUNDU).

## Kötü yanıttan sonra altyapı arızası
İlk önerisi reddedilen K4 ardından 429 veya on kez 503 alırsa yeni koşu iki öneriyle baştan başlıyor. Kota durmasında bu sınırsız. Arıza kolun yanıtından bağımsız ve bütün kayıtlar duruyor; yanlış iddialar bütün koşulardan sayılıyor. Engel saymadım, ama raporda "önceki koşuda önerisi reddedilmişti" diye açıkça yazılmalı. İki önerisi de reddedilen gerçek K4 yeniden model çağırmaz (OKUNDU), yani bitmiş bir ret bu yolla silinmez.

## Geçenler
- **503:** 9 arıza sonra 200: 10 istek, hepsi defterde, sahte saatte 978 s. Sürekli 503: koşu başına 10 istek, iki ölü koşudan sonra grup durdu (çıkış 75). Kolun çağrı hakkı harcanmıyor. 408 aynı yolda.
- **Kota:** ayırma koşu bitince bırakılıyor. 11:00'i aşan koşuda istekler doğru güne yazıldı (2 ve 7). `--console-count` kendi sayımızın altına inmiyor (yapanın testi).
- **FORM iletileri:** 36.722 rastgele öneride çekirdeğin biçim kararı ile birebir uyuşuyor. 11 ileti kalıbının hepsi yalnız önerinin kendisinden ve kola verilen vakadan geliyor; hüküm hakkında bilgi yok.
- **Hep 500 veren adım, gerçek kapı:** `own_action_failed` doğru; temiz çarede yanlış. NOT_PROVEN olarak bitiyor, tekrarlanmıyor.
- **`probe-k4`:** kayıttaki koşu doğrulandı: 5 istek, son ikisi `required`, hepsi HTTP 200. Puanlayıcı reddediyor.
- **Gerçek defter:** 99 deneme = pilot 46 + pilot2 48 + deneme 5; ham kayıtlarla aynı.
- **Listeleme:** yarım ve tekrarlanan koşular, önceki koşunun adı ve nedeniyle listeleniyor.
- Yapanın testleri: `test_runner`, `test_toolbox`, `test_scorer` 173 geçti (`pytest_builder_7.txt`). `r5a` kaydındaki 1 kalan test devir notunda söylenmiş.

## Küçük bulgular
1. Çıkış 75 "aynı komutu sonra çalıştır" diyor, ama ölü iki koşu ve çöken koşu için `--retry-failed` gerekiyor.
2. `probe-k4 --out` ana grubun klasörüne verilirse reddetmiyor: yuva "completed" sayılıyor, sonraki K4 koşuları ve puanlayıcı duruyor.
3. Kol kodu değişikliği yalnız aynı kolun önceki koşusuyla karşılaştırılıyor. Henüz hiç koşmamış bir kol, değişmiş kodla kabul edildi. Grubun ilk dört koşusundan sonra bu açık kapanır.
4. `kill -9` iki Vikunja sunucusunu açık bıraktı (yalnız 127.0.0.1). Kendi başlattığım bu ikisini PID ile durdurdum.

## Doğrulanamayanlar
Gerçek yeniden başlatma ve gerçek kota günü geçişi; gerçek Gemini'nin boş yanıt biçimi; Future AGI sunucusuyla tam komut; kapıda iki rastgele 500'ün aynı adıma denk gelip kolun hatası sayılması (kodda mümkün, denenmedi).

---

# 8. tur: dondurma öncesi son denetim (2026-12-23)

**Karar: GEÇTİ.** Engelleyici bulgu yok. Gemini çağrısı yapılmadı; `.env` okunmadı. En fazla 3 kopya.
Kod: HEAD `3a65cec` üstünde commit edilmemiş değişiklikler. `src/*/*.py` özetleri tur başı ve sonunda aynı (ÇALIŞTIRILDI).

Betikler ve ham çıktılar `runs/audit_stage3/tools/` altında: `re8_faults`, `re8_llmerror`, `re8_rehearsal`, `re8_score`, `re8_ownbreak`, `pytest_builder_8.txt`.

## Ölçütler

| Ölçüt | Sonuç | Kanıt (ÇALIŞTIRILDI) |
|---|---|---|
| Kolun veya modelin hatasından sonra yeniden koşu yok (E7) | Geçti | 13 hata türü (kol istisnası, boş/engellenmiş yanıt, 400, 413, gizlenen 400, aşırı büyük istek, sonuçsuz kontrol isteği...): `completed / NOT_PROVEN`, `--retry-failed` ile de 1 koşu. `re8_llmerror`: gerçek `LLMError` ve `QuotaExceeded` de aynı |
| Altyapı hatası yinelenebilir | Geçti | 503x10, kopan bağlantı, ölçemeyen kapı: yalnız `--retry-failed` ile. Her isteğe 400/401 ve 429: aynı komutla |
| Yeniden başlatma / PID (E8) | Geçti | PID 1'e geçmiş koşu `crashed`, ayrılan kota 0'a indi, sonra tamamlandı. Yaşayan koşu ikinci süreçte `running`. Yarım defter satırı `.broken` dosyasına ayrıldı |
| İki kota günü | Geçti | Provada 429 ile durdu, ertesi gün aynı komut sürdü; her yuvada tam bir `completed` |
| Dondurma bütün kolları kapsıyor | Geçti | K3 koştuktan sonra hiç koşmamış K4'ün istemi veya K2'nin kodu değişince reddedildi |
| İz adında/özniteliğinde doğru cevap yok | Geçti | Kök ad `kol_vaka_rN_zaman`; ad, öznitelik anahtarları ve `run.*` değerlerinde karar sözcüğü, `truth` veya dünya adı yok. Modelin kendi iddiası girdi/çıktı metninde doğal olarak var |
| Doğrulama kolu etkileyemez | Geçti | Kontrol, koşu kapanıp kota bırakıldıktan sonra (OKUNDU). Asılı kalan, 500, 401, yönlendiren, bozuk ve kapalı sunucuda karar aynı, kol süresi 0,02-0,05 s |
| Doğrulanmayan iz eksik sayılıyor | Geçti | Provada 1 iz gizlendi: puanlayıcı 14/15, INCOMPLETE, koşunun adıyla |
| Karartma | Geçti | 3 sahte anahtar model yanıtına, taslağa ve 429/503 gövdelerine kondu: dosyalarda 0, iz gövdelerinde 0/26. `git diff 3a65cec -- src/llm` yalnız zaman aşımı ve erken vazgeçme; `scripts/smoke_trace.py` değişmemiş |

## `gate_error`
Yinelenmiyor, yuva eksik kalıyor. Mantıklı: kapıdaki bir kod hatası aynı girdide yinelenir ve hatayı düzeltmek zaten dondurmayı bozar; eksik yuva bizim lehimize çalışmaz.
Açıklanmış: `docs/devir/arac_kutusu.md` satır 27; puanlayıcı "other failures, no result and never repeated" satırında klasörüyle gösteriyor. "missing" satırındaki neden bu turda bu yuva için ayrıca okunmadı.

## Genel prova (sonuç değildir)
Gerçek komut satırı, kollar, araç kutusu, `CodeGate`, Vikunja kopyaları ve puanlayıcı; model betikli, K2-K4 yanıtları K1 kayıtlarından kopyalandı. Bu yüzden doğruluk sayıları modelin başarısı hakkında hiçbir şey söylemez.
4 kol x 5 dünya x 1: 20 yuva, 22 klasör, 20 `completed`. Puanlayıcının 41 istek sayısı + sayılmayan iki koşunun 3 + 10 isteği = defterdeki 54.
Bilerek konan yanlış K2 kararı "müşteriye ulaşan yanlış" olarak 1/5 sayıldı; boş yanıtlı K3 kol/model hatası olarak 1/5.
Sahte çareler son kapıyla: 6 denemede 0 kabul (raise-limit RULE + VERSION_ONLY, server-utc VERSION_ONLY).
Yapanın testleri: 246 geçti (4 dosya).

## Küçük
1. `RunAborted` fırlatan bir kol kendini `quota` gösterip yeni koşu alır. Dört gerçek kol bunu hiç kullanmıyor (grep), kol kodu da donuyor.
2. `score --repeats 1` başlığı yine "15 runs are 5 cases x 3 repeats" diyor. 3 tekrarda doğru.
3. `gate_error` kuralı yalnız devir notunda; son raporda da yazılmalı.
4. Değişiklikler commit edilmemiş; koşu kaydı `uncommitted_source: true` yazar. Dondurmadan önce commit gerekir.

## Doğrulanamayanlar
- Bu kodla gerçek Gemini koşusunun izi ve gerçek yerel Future AGI sunucusu: denenmedi. Benim iz sunucum sahteydi; yapanın `trace_probe` kayıtları yalnız OKUNDU.
- Gerçek bilgisayar yeniden başlatması yapılmadı, PID/başlangıç zamanı değiştirilerek taklit edildi. `kill -9` bu turda yinelenmedi (7. turda geçti).
- Eylemleri başarılı olup uygulamayı sonradan 5xx'e düşüren bir öneri kapı ölçüm hatası sayılıp yinelenebilir mi: 4 dünyada 96 aday denendi, 5xx üreten bulunmadı. Adayların kaçının kabul edildiği kaydedilmedi; yokluğu kanıtlamaz.
- `re8_faults` içindeki "arm raises an LLMError itself" satırı aslında `RuntimeError` kullandı; doğrusu `re8_llmerror`.
