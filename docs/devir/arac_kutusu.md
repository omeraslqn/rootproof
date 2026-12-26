# Devir: araç kutusu, koşucu, puanlayıcı

## Aşama B düzeltmeleri (24-25 Aralık 2026)
Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Gemini çağrılmadı, `.env` okunmadı. `src/arms/k1.py`, kapı, dünyalar, puanlayıcı değişmedi.

**1. Hep aynı cevabı veren denetim** (`src/toolbox/evidence.py`, `parsing.py` `_wrong_kind`)
- Farklı türleri karşılaştıran koşul (nesne listesinde metin, sayıya karşı metin, listeye karşı metin) reddedilir. Yanıt daha önce gösterildiyse ücretsiz; gösterilmediyse denetim koşar ve ücretlidir. Boş liste ve null tür söylemez, reddedilmez.
- Bir denetimin sonuçları, dokunulmamış kopyada "var" ve bir deneyde "yok" dediğinde sayılır. O ana kadar sonuçlar saklanır, durum OPEN kalır, neden `check_note` alanındadır. "Yok" gelince önceki sonuçlar da sayılır; ek deney gerekmez.
- "Var" için yalnız sorgu dizesi farklı denetimler tek biçim sayılır; "yok" denetimin kendisinden gelmelidir (aşağıda "Denetim sonrası"). Gerekçe: sayfa, ayar düzelince başka sorgu gönderebilir; K1 bunu kullanıyor (`test_wrong_user_zone_only`, bu istisna olmadan kaldı).
- Sınır: "yok" diyebilen ama yanlış şeyi ölçen denetimi kod yakalamaz (oynatmada qvte böyle). Son sözü kapının kendi ölçümü söyler.

**2. Çürütme denetime bağlı** (`CheckedLedger`)
- Durum yalnız kullanılan denetimin sonuçlarından hesaplanır; açıklama metnini veya koşul sırasını değiştirmek yeni denetim sayılmaz.
- Denetim değişince eski ıska OPEN olur ve `to_test_again` içinde deney numarasıyla durur. Silinmesi için **aynı eylemler** yeni denetimle yeniden koşulmalıdır (1 deney). Dokunulmamış kopyada belirtiyi bulmayan denetim ıskayı silemez. Eski denetime dönmek eski desteği geri getirmez.
- Seçilen açıklama son denetimle SUPPORTED olmalıdır. Rakip için herhangi bir denetimle denenmiş olmak yeter (eskisi gibi).
- HYPOTHESIS reddi artık nedenini söyler; yalnız kolun kendi kaydından.
- Kaçınılmaz sınır: model yanlış tahmin yazarsa doğru açıklama o denetimle yine çürür (oynatmada nfgi r2).

**3. Boş gövde**
| İddia | Durum |
|---|---|
| Bizim ayrıştırma silmedi; ham yanıtta da `{}` | KANITLI (ÇALIŞTIRILDI, `runs/stage4/main/k[23]_*/llm.jsonl`; OKUNDU) |
| POST/PUT gövdeleri: `required` ile 18'in 18'i boş/eksik (aşama 4: 17, K4 denemesi: 1); `auto` ile 229'da 0 (171 + 2 + pilotlar 56) | KANITLI (ÇALIŞTIRILDI) |
| `auto` altında zorunlu alan eksik kaldı (açıklama içeren 147 çağrının 19'u), `required` altında hiç (29 çağrı) | KANITLI (ÇALIŞTIRILDI); `required`ın şemaya zorladığını düşündürür |
| Neden: `required` + alanı tanımsız `body` nesnesi | TAHMİN, eminlik yüksek. Kol ile kip birlikte değişti |
| Google belgesi `required` veya alansız nesne için bir şey söylemiyor; okunan kısımda ANY yalnız "çağrı zorunlu" diye geçiyor | OKUNDU (aistudio.google.com/docs/function-calling, /openai, /structured-output; ilki sonuna kadar okunmadı) |

- Bütün kollar `tool_choice="auto"` kullanır (`common.TOOL_CHOICE`). Kayıtlarda `auto` ile 254 yanıtın hiçbiri araçsız değildi.
- POST, PUT, PATCH gövdesiz veya boşsa hiçbir şey koşmadan reddedilir; ileti alanı adıyla söyler. Denetim adımları ve öneriler dahil.
- **Canlı deneme (ÇALIŞTIRILDI, 25 Aralık, `runs/stageB/probe_bodies/`, 2 HTTP isteği, tekrar yok):** Eski dünyadan kayıtlı bir K3 isteğinin (wkdu r1) aynı iletileriyle: `required` + eski açık şema → `POST /projects/2` gövdesi yine `{}`; `auto` + bugünkü şema → gövde dolu (6 alan). Bugünkü ayar korunur.
  - **Her ayar için tek istek çok az şey kanıtlar.** Eski kayıtlarla (18/18 boş, 0/229 boş) aynı yönde. Kip ve şema birlikte değişti; hangisinin neden olduğu ayrılmadı. Biçim teşhisidir, puan değildir.

**Denetim sonrası düzeltmeler (25 Aralık 2026, `docs/denetim/asamaB_kollar.md` KALDI; yeniden denetlenmedi)**
- **B1, tahmini ters çevirme:** Eski ıskayı yalnız **aynı tahminle** yapılan ve tutan yineleme siler. Ek olarak genel kural: her açıklama, kendi tam çaresinin belirtiyi kaldıracağını söylemiş sayılır. Belirti kaldıysa kol ne yazarsa yazsın, açıklama sonradan kaydedilse bile ıskadır.
- Seçilen açıklama için son denetim, **tam olarak onun çaresinden sonra** "yok" demiş olmalıdır. Yoksa HYPOTHESIS reddi nedeni söyler. K4 isteminde yazılı. Bedeli: bunu hiç denememiş kol 1 deney daha harcar.
- Ölçüm hiç yapılmadan "duruyor" sayılamadığı için sıra ne olursa olsun kural geçerli: 1500 rastgele dizi, uydurma uygulama (`test_random_sequences_...`). Denetçinin saldırısı ve benzerleri `test_evidence.py`; gerçek kopyada `test_the_audits_attack_...`.
- Yanlış denetim doğru çareyi hâlâ kalıcı kilitlemez: yeni denetimle aynı deney tutunca açılır.
- **K1, tür değişmesi:** Tür uyuşmazlığı dokunulmamış kopyada reddedilir. Değişiklikten sonra başarılı (2xx) yanıtın türü değişmişse karşılaştırma geçerlidir. Hata yanıtı hâlâ ölçüm sayılmaz.
- **K2, kör denetim:** Başka sorgunun "yok"u kör denetimi açmaz. Kalan sınır: dokunulmamış kopyada zaten "yok" diyen sorgu değişkeninin kendi sonuçları, kardeşi "var" dediyse sayılır; K1 buna dayanır. Kod bunu kör bir değişkenden ayıramaz, son sözü kapı söyler.
- **K3, eksik alan:** API notundaki uçlarda sunucunun onsuz reddettiği alan (ör. `title`, `task_id`, `filters`) yoksa veya null ise istek koşmadan `call.body.<alan>: missing` ile reddedilir. Alanlar gerçek kopyada ölçüldü: `runs/stageB/tests/required_fields.txt`. Sunucunun kabul edip sıfırladığı alanlar (ör. konumda `project_view_id`) reddedilmez; `/user/settings/general` ölçülmedi.
- **K4, eşitlenen farklar:** metin olarak yazılan KANITLANMADI iki kolu da bitirir; kapı ölçemezse iki kol da öneriyi geri alır, ikincisinde altyapı hatasıyla biter. İletiler ortak.
- **K4 ile k3b arasında kalması gereken farklar:** (1) K4 kayıtlı açıklamayı ve denetimi kimlikten doldurur; k3b'nin deneyi ve kaydı yok, hepsini yazar. (2) HYPOTHESIS reddi yalnız K4'te var, çünkü deney kaydı yalnız onda. (3) Bütçe: 10 deney/25 çağrı ile 0/6. (4) K4'te deney sırası, "az çağrı kaldı" uyarısı ve geçmiş kısaltma var. (5) Hiç öneri kalmadan çağrı biterse k3b KANITLANMADI ile kapanır, K4 çağrı sınırıyla biter; koşucu ikisini de KANITLANMADI yazar (OKUNDU).
- **K5:** Vaka dökümündeki saniye farkı olmasın diye k3b ve k4 aynı komutta koşulmalıdır. Kod değişmedi.

- **Kanıt (ÇALIŞTIRILDI, 25 Aralık):** testler `runs/stageB/tests/{a,b}_20261225*.txt` (`run2.sh`; ilk b'de 1 kalan, sahte kapının hatasıydı, düzeltildi). K1 ve yönlendirici, beş eski dünya 5/5: `runs/stageB/tests/k1_check3.txt`. Denetçinin saldırıları yeni kodla: `runs/stageB/audit_fix/` (üç yolda da HYPOTHESIS reddi). Ham yanıtlar yeniden: `runs/stageB/replay2/`; nfgi r3 hâlâ kabul, 17/17 boş gövde. qvte r1 ve hzmo r1'de `title` eksik diye erken ret var; kayıtlı yanıtlar bu iletiyi görmediği için devamı anlamlı değil. Yeni puan değildir.
- **K6, adım sırası (düzeltildi, yeniden denetlenmedi):** Aynı adımların başka sırayla denenmesi bir çare için ne ıska ne başarıdır; doğru sıra kilitlenmez. Ters çevrilen çare de kendi sırasıyla "yok" görülmeden önerilemez, başka deneylerdeki ıskalar iki sıraya da sayılır. Sürüm adımı hep sonda sayılır. Bu yüzden aynı `signature` değerli iki açıklamanın durumu farklı olabilir. Kanıt: `runs/stageB/audit_fix/order/` (denetçinin bütün saldırıları; yalnız E satırları değişti, 6000 dizide çürütülüp ayakta kalan 0; K1 5/5), testler `runs/stageB/tests/order_20261225.txt`.
  - **Puanlayıcıda kalan iş (OKUNDU):** `score.py` (satır 125-129, 173-177) durumu kimlik yerine `signature` ile tutuyor. Bir koşuda aynı adımların iki sırası da kayıtlıysa biri ötekinin durumunu ezer ve yanlış "çürütülmüş açıklama" ihlali çıkabilir. Durum açıklama `id`siyle tutulmalı.
- **K4'ün kimlikten doldurması kaldırılmadı (bilinçli):** Kapı, K4'ün açıklamasını kayıtla birebir karşılaştırır; k3b'de böyle bir karşılaştırma yok. Doldurma kalkarsa K4 bir sözcük farkı için içerik reddi alır ve öneri harcar. Yani davranış eşitlenmez, K4'e yeni bir ceza gelir; gerçek modelle denenmeden güvenli değil. Ü - C yorumunda bu kolaylık yazılmalı.
- **Yankı denetimi (26 Aralık 2026, ilk canlı pilottan sonra; denetlenmedi, commit edilmedi).**
  - **Kök neden (OKUNDU, `runs/stageB/pilot1/batch/k4_case-qvte*`):** Denetim, eylemin kendi yazdığı alanı okuyordu. Eylem alanı yazınca denetim "yok" dedi, kod bunu "denetim iyileşmeyi görebiliyor" saydı ve önceki deney doğru açıklamayı REFUTED yaptı.
  - **Kural (`evidence.echoed`):** "Yok" yanıtında, eylemin yazdığı ve gerçekten değişen değerlerin yerine eski değerler konur. Denetim o zaman "var" diyorsa "yok" yalnız yankıdır. Yankıdan başka "yok"u olmayan denetim kimseyi REFUTED yapmaz: sonuç kararsız, durum OPEN, neden `check_note` içinde (yalnız genel cümle). Başka nedenle "yok" gelirse bekleyen sonuçlar sayılır. Yalnız kolun zaten gördüğü bilgi kullanılır: kendi eylemi, `data_changes`, denetim yanıtı.
  - **Sağlıklı örnek neden kullanılmadı:** kol sağlıklı örneğin hangisi olduğunu bilmiyor; söylemek ipucu olurdu.
  - **Kaçış açılmadı:** kararsız sonucu olan açıklama yine önerilemez. Kanıtlı bir denetimin ıskasını yankı silemez. 600 rastgele dizi kuralla ve kuralsız koşuldu: yeni önerilebilen açıklama 0 (`test_the_echo_rule_lets_nothing_new_be_proposed`).
  - **Bilinçli:** yankı SUPPORTED verebilir, çünkü şikâyet o alanın kendisi olabilir. Yanlışsa kapı reddeder.
  - **Kalan sınırlar:** (1) Belirtiyle ilgisiz başka bir etki de "yok" dedirtip zayıf denetimi kanıtlı sayabilir; kod belirtinin anlamını bilmez. (2) Sunucu ayarı başka adla okunursa yankı tanınmaz. (3) Kanıtlı ama yanlış denetim bir çareyi çürüttüyse ve şikâyet tam yazılan alansa, yankı onu açamaz.
  - **C etkilenmez:** k3b'nin deneyi ve defteri yok; istemi ve gördüğü araç şeması değişmedi. Kusur yalnız Ü'nün aleyhineydi. K4 isteminde bir cümle ve `check_symptom` açıklaması değişti; bu yüzden pilot yinelenmeli.
  - **Oynatma, modelsiz (`runs/stageB/echo/`, puan değildir):** beş K4 koşusundan yalnız qvte değişti: e6 ve e7'de doğru açıklama REFUTED yerine OPEN. hzmo, wkdu, rbyo, nfgi durumları aynı. Kayıtlı yanıtlar aynı kaldığı için qvte'nin sonu da aynıdır (KANITLANMADI); modelin denetimi düzelteceği gösterilmedi.
  - **Kanıt (ÇALIŞTIRILDI):** testler `runs/stageB/tests/echo_{a,b}.txt` (409 + 191 geçti); denetçinin saldırıları `runs/stageB/echo/attacks/` (kapı üç yolda yine HYPOTHESIS ile reddetti; durum orada artık OPEN, çünkü o denetim de yankı); K1 beş eski dünyada 5/5 (`runs/stageB/k1_check5/`). k3b istemi ve `propose_verdict` şeması HEAD ile aynı özet.
  - **Kaza:** Geçici klasördeki eski bir betik yanlışlıkla çalıştı ve `tests/test_arms_llm.py` dosyasını eski sürümle ezdi. Diskteki dosyanın tam o betiğin çıktısı olduğu doğrulandı, dosya HEAD'den geri alındı, testler yeniden geçti (`echo_arms_rerun.txt`).
- **İkinci pilotun iz bulguları (26 Aralık 2026; denetlenmedi, commit edilmedi).** Ayrıntı: `runs/stageB/pilot2/TRIAGE.md`.
  - **Çürütmenin nedeni yazılıyor:** sonuçta `refuted_by` (ör. `e4: expected present, was absent`), HYPOTHESIS iletisinde de deney adı ve "bu denetimle, aynı hüküm ve aynı sırada aynı adımlar yeni kimlikle de çürüktür" cümlesi. Durum kuralı değişmedi: yanlış yan tahmin doğru açıklamayı hâlâ çürütür.
  - **Eksik anahtar adıyla söyleniyor;** yanıtta hiç bulunmayan alanın boş olduğu sınanamaz diye yazıyor. Var olan anahtarlar listelenmez.
  - **Çare bir alanı ortadan kaldırırsa** (`evidence.decided_part`): değişiklikten sonra bütün yanıtlar 2xx ise ve okunabilen koşullardan biri yanlışsa sonuç "yok"tur. Dokunulmamış kopyada bütün koşullar yine okunabilmelidir. Yankı kuralı okunabilen koşullara uygulanır. Ücretlendirme değişmedi.
  - **`data_changes` içinde sıra değişikliği** kapının kullandığı adı da taşır (`stored_as`: `project.position`).
  - **C etkilenmez** (istem ve şema özeti aynı). Dört düzeltme de yalnız deney yapan kollara yarar; Ü - C yanında yazılmalı.
  - **İzler (yalnız kayıt, bütün kollar için aynı, `src/llm/tracing.py`):** çıktı jetonu düşünmeyi de içerir; araç adımında `tool.outcome` ve gerekirse ERROR var; model adımında araç şemaları ve istek ayarları var. Kapının reddi hata sayılmaz. Modele giden istek gövdeleri 20/20 koşuda bayt bayt aynı (ÇALIŞTIRILDI, `runs/stageB/triage/spans/`). Önceki pilotların platform maliyetiyle karşılaştırılamaz.
- **DENENMEDİ:** gerçek modelin yeni kurallarla davranışı; puanlayıcı testleri (dosyası düzenleniyor).

**4. K3b** (`src/arms/k3b.py`, protokolde C'nin model aşaması): 0 deney, 2 öneri, en çok 6 çağrı. Şema, kip, vaka metni ve ret iletileri K4 ile ortak.

**Biçim hatası kuralı, K3b ve K4'te aynı** (yönetici kararı; `Policy.form_repairs=4`, metinler `common.py`: `FORM_RULE`, `MALFORMED`, `REJECTED`)
- Yalnız biçimi hatalı, hiçbir şey ölçülmeden reddedilen öneri 1 model çağrısı harcar, öneri harcamaz; koşu başına en çok 4 kez. Sonrakiler öneri harcar.
- Kapının içerik reddi (HYPOTHESIS dahil) her zaman öneri harcar.
- Eşitlik için K4'ten iki ayrı davranış kalktı: `draft_reply` eksik NOT_PROVEN artık geri çevrilmez; metin olarak yazılmış, hükmü geçersiz öneri artık araca gider ve sayılır.
- Eşitlik testi, gerçek araç kutusu ve sahte modelle: `test_k3b_and_k4_account_for_the_same_proposals_in_the_same_way`.

**5. Yönlendirici** (`batch.py`, `runner run --router on|off`, varsayılan `on`)
- k1 her dünya ve tekrar için bir kez koşar; k3b ve k4 onu paylaşır. Kapı kesin hükmü kabul ettiyse yuva `decided_by: playbook` ile, model çağrısı olmadan biter. Yoksa model aşaması kendi bütçesi ve taze kopyalarla başlar; devir yalnız kayıtta (`start.route`), kola söylenmez.
- k1'in altyapı hatası devir değildir: yuva bekler, `--retry-failed` ister. Kip gruba dondurulur. Pilot: `--router off`.

**Puanlayıcı için kayıt alanları** (`start`, `end`, `gate_feedback`: `events.jsonl` olaylarının `data` içeriği; `end` alanları `result.json` içinde de var)
| Ne | Alan |
|---|---|
| K3b koşusu | `start.arm == "k3b"`; klasör `k3b_<vaka>_r<tekrar>_<zaman>` |
| Yönlendiricili grup | `frozen.json` → `router: true`. Yalnız `true` grupta k3b/k4 koşusunda `start.route` doludur; k1'de ve `--router off` ile `null` |
| Tablo karar verdi, model başlamadı | `start.route.playbook_decided == true` ve `end.decided_by == "playbook"`; `end.verdict` tablonun hükmü. Olaylar yalnız `start`, `end`: `proposal` ve `gate` yok |
| Devir, model aşaması koştu | `start.route.playbook_decided == false` ve `end.decided_by == "arm"`. `end.decided_by == "arm"` tek başına yetmez: k1'de ve yönlendiricisiz koşularda da öyle |
| Paylaşılan tablo koşusu | `start.route.playbook_run`: aynı gruptaki k1 klasörünün adı. Karar tablonunsa `end.playbook_run` aynı ad. k3b ve k4 aynı adı gösterir; **maliyeti bir kez say** |
| Tablonun maliyeti | Yalnız k1 koşusunun kaydında. Tablonun karar verdiği yuvada `counts`, `llm`, `gate_copies`, `seconds` sıfırdır |
| Model çağrısı | `end.llm.model_calls` (eski ad `calls`); üst sınır `end.llm.cap` |
| HTTP isteği | `end.llm.http_requests` (eski ad `http_attempts`; model koşmadıysa eski ad yazılmaz) |
| Geri verilen öneri | `gate_feedback.refunded == true`. Biçim: `feedback.failed == ["FORM"]`, `gate` olayı yok, toplam `end.counts.form_repairs`. Kapı ölçemedi: `["MEASUREMENT"]`, toplam `end.counts.unjudged_proposals` |
| Öneri numarası | Geri verilen öneriden sonra aynı `number` yeniden kullanılır; sıra numarası benzersiz değildir |
| Açıklama durumu | `experiment.result.hypothesis_status`, `check_note`, `to_test_again` |

- **Puanlayıcı düzeltilmeli:** `score.py` durumu olaylardan "bir ıska = kalıcı REFUTED" diye yeniden hesaplıyor (satır 95-127). Yeni kural başka: son `experiment.result.hypothesis_status` kullanılmalı. Yoksa haklı bir öneri "çürütülmüş açıklama" ihlali sayılabilir (OKUNDU).

**6. Adlar:** `llm.model_calls` (kolun çağrısı) ve `llm.http_requests` (tekrarlar dahil, kotadan düşen). Eski `calls` ve `http_attempts` puanlayıcı için aynı değerle duruyor.

**7. Ad: RootProof.** `pyproject.toml`, izleme projesi (`batch.py` `PROJECT`), izleyici adı (`tracing.py`) `rootproof`; `scripts/smoke_trace.py` `rootproof-smoke`. Eski kayıtlar değişmedi. Eski izlerin yeniden denetimi proje adını kullanmaz: `check_trace` ve `confirm_trace` yalnız iz kimliği ve span adlarıyla arar (OKUNDU; canlı sunucuya sorulmadı).

**Kanıt (ÇALIŞTIRILDI)**
- Testler: `runs/stageB/tests/{a,b,c,d}_*.txt` (`run.sh`).
- K1, yeni araçlar, gerçek kapı ve yönlendirici: beş eski dünyada 5/5 kabul, model aşaması hiç başlamadı (`runs/stageB/tests/k1_check2.txt`). İlk deneme koşucu hatasıyla durdu, düzeltildi (`k1_check_failed_no_client.txt`).
- Ham yanıtların oynatılması (`runs/stageB/replay/`): 17 boş gövdenin 17'si adıyla reddedildi; nfgi r2, r3, rbyo r3'teki kör denetim ilk istekte reddedildi; hzmo r2 ve nfgi r3'te çürütme kilidi kalktı, öneri kapının ölçümüne ulaştı (biri MINIMAL reddi, biri kabul). **Bu yalnız kusurun gittiğini gösterir; yeni puan değildir**, çünkü model yeni iletilere başka cevap verirdi.

**Çürütme metinleri düzeltildi:** `core/types.py`, `core/logic.py` (yalnız açıklama metni) ve `docs/TASARIM.md` (tarihli not). Mantıkta kalan fark: `core.HypothesisLedger` denetim bilmez, tek başına kullanılırsa çürütme hâlâ kalıcıdır. Araçlar ve kapı `CheckedLedger` alır, bu yüzden ürün etkilenmez.

**Bilinen sınır (karar: böyle kalır):** Yanlış şeyi ölçen ama iki cevabı da verebilen denetim kabul edilir; bu kolun kendi sorumluluğudur.

**DENENMEDİ:** gerçek modelle `auto` altında k3b/K3, yeni istemler, yeni iletiler.

## Önceki kayıtlar

23 Aralık 2026. Kod `src/toolbox/`, `src/runner/`, `src/scorer/` içinde; kullanım o dosyaların başındaki açıklamalarda. Commit edilmedi. Üçüncü denetim GEÇTİ (koordinatör bildirdi); aşağıdaki birleştirme değişiklikleri ondan sonra yapıldı, denetlenmedi. Yanıt artık yalnız sabit cümleler, ölçülen değişiklikler ve kurulumdaki adlardan oluşur (`src/runner/reply.py`). 429 da başarısız ölçüm sayılır; 200 ve `null` gövde gözlem sayılmaya devam eder, çünkü ayrım denenmedi.

Birleştirme:
- Kol testleri artık depodan koşar: `tests/arm_support/`. Case dosyası eksikse test kalır. Dosyalar gerçek araç kutusundan yeniden yazıldı; eskilerden farkı yalnız `created`/`updated` damgalarında bir saniyeydi. `test_toolbox` her koşuda gerçekle karşılaştırır.
- Bozuk veya geç gelen her öneri, okunabilen hükmüyle (`claimed_verdict`) kaydedilir; puanlayıcı yanlış olanları ayrı satırda sayar.
- Koşu başına en çok 100 okuma (`MAX_READS`); sonrası modele araç hatası döner. Betikli modelle, her yanıtta 40 okumaya kadar istek sınırın altında kaldı; hatayı dinlemeyip her yanıtta 60 okuma isteyen model yine sınırı aşar.
- Yerelde 429 beklenmez: hız sınırı varsayılan kapalı, kollar bu ayarı değiştiremez, iki sürümde 1500'er yazmada görülmedi.

Beşinci denetim KALDI (E6: iade edilen deney sonucu ele veriyordu); düzeltildi, yeniden denetlenmedi:
- Deney iadesi yok. Başarısız ölçüm yeni bir kopyada bir kez kendiliğinden, ücretsiz tekrarlanır (`repeated`). O da başarısızsa `measurement_failed` doğru, `charged` doğru, hipotez değişmez. `charged` yalnız hiçbir şey koşmadan geri çevrilen istekte yanlıştır.
- Hiç açılmayan kopya (iki denemede) koşuyu altyapı arızasıyla bitirir (`environment_fault`, `--retry-failed`). Eylemden sonra çöken kopya ücretli başarısız ölçümdür. Kapının MEASUREMENT öneri iadesi aynı kaldı.
- Kapının alan adları `ToolFeedback.changed_fields` ve `unneeded_fields` ile de verilir. Çekirdekteki `GateFeedback` bunları yalnız `messages` içinde taşıyordu; kollar alan olarak okuyor.
- Kol metinlerinde gerçekle uyuşmayanlar (sahibi değiştirecek): `common.py` gereksiz *eylemin* de adının verildiğini söylüyor, kapı yalnız alan adı verir; değerlendirilemeyen her kontrolün ücretsiz olduğunu söylüyor, oysa koştuktan sonra değerlendirilemeyen ücretlidir; CASE_TEMPLATE'teki "fields left out" notu case durumunda hiç görünmüyor. `k4.py` 5. adım "environment failed" diyor, neden kolun kendi isteği de olabilir.
- Testler: `runs/stage3/tests/part_{a2,b,c}_20261223T144740Z.txt`; K1 beş dünya: `runs/stage3/check_20261223T144740Z/`; E6 saldırısı: `runs/stage3/tests/re5_oracle_20261223T144740Z.txt`.

Altıncı denetim (araçlar) GEÇTİ. Sonrasında (denetlenmedi):
- Kapı, önerinin kendi API adımı iki kopyada da aynı yerde bozulduğu için ölçemezse koşu `completed` / NOT_PROVEN biter (`own_action_failed`), tekrarlanmaz. Başka her arıza altyapıdır. Karar `gate.jsonl` kaydından verilir (`runner/batch.py`), kapı değişmedi.
- Puanlayıcı tekrarlanan her koşuyu, önceki koşunun adı ve nedeniyle listeler; önceki kayıt silinmişse uyarır.
- İkinci pilot hazır, KOŞULMADI: `zsh runs/stage3/pilot2.sh`. Önce tek çağrılık şema denemesi (`runner probe`; sunucu 5xx verirse en çok 4 istek).
- Testler: `runs/stage3/tests/last2_20261223T151108Z.txt`.

Yedinci denetim KALDI (E7, E8); düzeltildi, yeniden denetlenmedi, commit edilmedi:
- Yalnız altyapı arızası tekrarlanır (`INFRASTRUCTURE`, `src/runner/batch.py`): 10 denemede yanıtsız servis, kota, çökme veya elle durdurma, açılmayan kopya, kolun eylemi dışında ölçemeyen kapı. Kol kodunun hatası, boş/bozuk model yanıtı, fazla büyük istek ve kolun isteğinden gelen HTTP 4xx sonuçtur: `completed`, NOT_PROVEN, neden `arm_failure` alanında; bütün kollarda aynı.
- Reddedilen istekten sonra aynı araçlarla zararsız bir kontrol isteği atılır (1 istek, kotadan düşer). O da reddedilirse anahtar veya şema bozuktur: `llm_refused`, grup durur, aynı komutla sürer. Kontrol sonuçsuzsa ilk ret kolun sayılır.
- Kapı kodunun kendi hatası (`gate_error`) sonuç sayılmaz ama tekrarlanmaz; yuva eksik kalır.
- Süren koşu ve kota ayırması PID + süreç başlama zamanıyla tanınır (`is_alive`).
- Yarım defter satırı `.broken` dosyasına ayrılır, uyarı basılır. Deneme ve gerçek koşu aynı klasöre yazamaz. İlk koşu bütün kolları `frozen.json` ile dondurur.
- Testler: `runs/stage3/tests/e7{b,c}_20261223T175404Z.txt`; `e7a` düzeltilmeden önceki 1 kalan test.

Yerel Future AGI izi (denetlenmedi, commit edilmedi):
- Kök span'ın adı koşu klasörünün adı; öznitelikler `run.arm`, `run.case_id`, `run.repeat`, `run.batch`, `run.target`.
- İz, kök ile bütün model ve araç span'ları sayıca sunucudaysa doğrulanmış sayılır. Bakma, koşu kaydı kapandıktan sonradır; bekleme `trace_checks.jsonl` içinde `waited_s`, gönderme süresi `end.trace.sending_s`; ikisi de `seconds` dışında.
- Doğrulanmayan iz ekrana ve puanlayıcının iz satırına yazılır; koşu geçerli kalır, ölçüt onu eksik (INCOMPLETE) sayar. Sonradan bakmak için `runner traces --out KLASÖR`; hiçbir şey koşmaz.
- Gerçek yerel sunucuyla, betikli modelle denendi (Gemini yok): `runs/stage3/trace_probe/{up,down}.txt`. Gerçek model koşusunun izi bu kodla DENENMEDİ.
- Duman testinin 2 Gemini çağrısı deftere eklendi (`stage0/smoke_trace_20261223T174552Z`).
- Testler: `runs/stage3/tests/tr_20261223T180251Z.txt`.

İkinci pilottan sonra (yalnız protokol ve altyapı, denetlenmedi, commit edilmedi):
- 5xx, 408, zaman aşımı, kopan bağlantı: çağrı başına en çok 10 deneme, ara 5/15/30/60/120/180... s, ±%20 sapma. Üçüncü arızadan sonra ara bütün gruba uygulanır (defterde `pause`, her süreç bekler). Arm'ın çağrı hakkı ve geçmişi değişmez; denemeler ve aralar `llm` olayında `failed_attempts`. 429 hemen durdurur. Art arda 2 koşu yanıtsız ölürse grup durur (çıkış 75).
- Kota: koşu başında çağrı sınırı + 5 ayrılır (K4 30, K2/K3 6). Her deneme sayılır, her istekten önce sınır yeniden bakılır. Koşu ortasında 480'e gelinirse koşu `quota` durumuyla kalır, ertesi kota günü aynı komutla baştan koşulur; bu, tekrar hakkından düşmez ve puanlayıcı nedenini listeler.
- FORM reddi alanı ve izin verileni söyler, `messages` içinde, bütün kollarda aynı metin (`form_problems`). Yalnız önerinin kendisinden ve kola gösterilen case'ten hesaplanır. Kural değişmedi: FORM reddi bir öneri harcar (K1 ve K4'te 2 öneri, K3'te 1); yalnız MEASUREMENT iade edilir.
- `runner probe-k4`: K4'ü 5 çağrı sınırıyla koşar, zorunlu son turları gösterir. Hükmü ekrana yazmaz, puanlayıcı reddeder. KOŞULMADI.
- Koşu sürerken `caffeinate -i -s` açık. Kapak kapanırsa Mac yine uyur.
- Testler (sahte sunucu, sahte saat): `runs/stage3/tests/r5{b,c}_20261223T173512Z.txt`; `r5a` test hatası yüzünden kalan ilk deneme.

Pilot düzeltmeleri (yalnız protokol ve altyapı, denetlenmedi):
- Dördüncü denetim KALDI (E4, E5); düzeltildi, yeniden denetlenmedi. İstek yalnız hiçbir şey koşmadan reddedilirse ücretsizdir: biçim hatası veya koşul yolunun, arm'a zaten gösterilmiş dokunulmamış durumda bulunmaması. Koşan her şey ücretlidir, ölçüm arızası dahil. Koşu başına en çok 10 ücretsiz hata. Hata metni değer, HTTP kodu veya gövde taşımaz ve çıktı süzgecinden geçer. Bozuk öneri hâlâ öneri harcar.
- Zarf yok: arm'ın gördüğü gövde, kontrolün gördüğüyle aynı biçimde; açıklamalar yanıtın `notes` alanında (`ShownResponse`).
- Şema aynı zamanda doğrulayıcıdır (`parsing.py`). Yeni anahtarlar `anyOf`, `minItems`, `minimum`, `pattern`: Gemini belgesinde var (OKUNDU, https://aistudio.google.com/api-reference/caching), OpenAI uyumlu uçta DENENMEDİ.
- Sunucu hatasında çağrı başına 4 deneme, 5/15/45 s ara; günlük kotadan düşer, 25/1 sınırından düşmez. Ayırma çağrı başına 4 deneme sayar: K4 100 istek ayırır, yani sayaç 380'e gelince yeni K4 koşusu başlamaz.
- Pilotun K4 çağrıları yeniden oynatıldı: `runs/stage3/tests/pilot_replay_20261223T143541Z.txt`. 11 ölçümsüz istekten 9'u ücretsiz; ikisi, durumu önce okunmamış bir yolu sınadığı için ücretli.
- Testler: `runs/stage3/tests/suite_{a,b}_20261223T143541Z.txt`; K1 beş dünya: `runs/stage3/check_20261223T143541Z/`. Kapı testleri koşulmadı (kapı o sırada düzenleniyordu).
- Artık yanlış olan metinler (sahibi değiştirecek): `src/arms/common.py` CASE_TEMPLATE, "Fields listed under "omitted_fields" exist but are not shown."; `src/core/types.py` `Case.state` açıklaması.

ÇALIŞTIRILDI:
- Testler: `runs/stage3/tests/suite_{a4,b,c}_20261223T073412Z.txt` (bütün takım, üç parça; `suite_a`, `a2`, `a3` test hatası yüzünden kalan eski denemeler). `test_reply` ve bir koşucu testi gerçek kapıyı kullanır; öteki koşucu testlerinde kapı sahte, hepsinde model sahte.
- Betikli deneme kolu (beş dünya) ve iki sahte çare x 3, o anki kodla: `runs/stage3/check_20261223T065643Z/`. Kolun hükümleri sonuç değildir. Kod o günden beri değişti; puanlayıcı bu sahte çareleri eksik sayar, dondurulan kodla yeniden koşulmalı.
- Eski, artık kullanılmayan denemeler: `runs/stage3/dummy/`, `runs/stage3/fakes_check/`, `runs/stage3/check_20261223T063956Z/`.
- Kota sayacı: 26 Aralık 2026'ya kadar `runs/stage3/quota/`, ilk gün payı 14. Canlı sayaç artık git dışındaki `state/quota/` içinde.

DENENMEDİ: gerçek Gemini çağrısı, araç şemalarının Gemini'de kabulü, Future AGI sunucusunda iz doğrulama.
