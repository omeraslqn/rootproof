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
