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
