# Devir: araç kutusu, koşucu, puanlayıcı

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
- Kota sayacı: `runs/stage3/quota/`, ilk gün payı 14.

DENENMEDİ: gerçek Gemini çağrısı, araç şemalarının Gemini'de kabulü, Future AGI sunucusunda iz doğrulama.
