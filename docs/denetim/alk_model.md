# Gemini denemesi: ilk model isteğinden önce denetim

30 Aralık 2026, 09.00-09.15. Denetlenen: `alk_env/gemini_agent.py`, `alk_env/tests/test_gemini.py`, `alk_env/MODEL_TRIAL.md` (commit'siz). **Model çağrısı yapılmadı** (sayaç hâlâ 0; `runner quota --status`), `.env` açılmadı, `--check` çalıştırılmadı, kod ve plan değiştirilmedi. Ham çıktılar: `runs/audit_alk/model/`.

**Özet: adil, ücretsiz sınır içinde, anahtar sızmıyor. Ama hizmet hatası bazı yollarda yanlış cevap sayılıyor, bozuk model cevabı da bazı yollarda "ölçülmedi" diye mazur görülüyor. Planın kuralı burada kendisiyle de çelişiyor.**

## 1. Adillik ve sızıntı

- Modele giden: ortamın talimatı + `FORMAT`, vaka, sınırlar, araçlar, sonuçlar (ÇALIŞTIRILDI: istek gövdesi alanları `messages, model, reasoning_effort, tool_choice, tools`). `FORMAT` ipucu vermiyor.
- Üç görevin ilk isteklerinden sonuncusuna kadar arandı: depo ve kullanıcı adı, dünya adları, issue numaraları, `alk_env` yok (ÇALIŞTIRILDI, `commands.txt`). Kayıt klasörü adı yalnız zaman ve modele gitmiyor.
- Bağdaştırıcı seçmiyor, düzeltmiyor. Tek dokunuş: metin cevapta satır sonu boşluk oluyor; çok satırlı JSON bu sayede okunur. Dosyanın başında yazıyor. Eksik `arguments` alanını ürünün istemcisi `{}` yapıyor (OKUNDU).

## 2. Hata ile yanlış cevabın karışması

Sahte hizmetle saldırı (ÇALIŞTIRILDI): `attack.py`, çıktı `attack.txt`; süreç denemesi `process.py`, `process.txt`.

| Durum | Yazdığı | Doğrusu |
|---|---|---|
| 429; sürekli 503; zaman aşımı; her isteğe 401 | ölçülmedi | doğru |
| 400, sonra zararsız istek 429, 503 veya kopma alıyor | `refused_request`, **ölçüldü** | ölçülmedi: hizmetin zararsız isteği kabul ettiği görülmedi |
| 400 tam 35. istekte, zararsız istek atılamıyor | `refused_request`, **ölçüldü** | ölçülmedi |
| 35 isteğin çoğu 503 tekrarı, model yalnız 7 cevap verebilmiş | `request_cap`, **ölçüldü** | ölçülmedi |
| Geç cevap, ortam vazgeçtikten sonraki 2 saniyede geliyor | `environment`, **ölçüldü**; ortam "no answer in time" diyor | ölçülmedi |
| Model bozuk cevap veriyor: boş `message`, adsız çağrı, nesne olarak `arguments`, çok derin JSON, yarım Unicode, liste olarak `content` | `adapter_error`, **ölçülmedi** | ölçüldü, kaldı |
| 35 iyi cevap, sonuç yok; hep boş cevap; çok uzun konuşma; zararsızı kabul edilen 400 | ölçüldü | doğru |

HTTP 200 ile web sayfası gelirse `unusable_answer`, ölçüldü sayılıyor. Plan bunu önceden söylüyor, ürün de böyle yapıyor; not.

## 3. Kota ve ücret

- Ürünün ortak sayacı kullanılıyor (`state/quota/gemini-3.5-flash-lite.jsonl`). 444 kullanılmışken görev başlıyor ve 479'da bitiyor; 445'te hiç istek atmadan duruyor (ÇALIŞTIRILDI).
- 35 sınırı gerçek: tekrarlar ve zararsız istek dahil (34 cevap/deneme + 1 zararsız = 35).
- Tek adres Google'ın Gemini adresi. İzleme kodu yalnız içe aktarılıyor, çağrılmıyor; içe aktarma dışarı bağlantı açmıyor. Future AGI'ye giden yol yok (ÇALIŞTIRILDI + OKUNDU). Kitin telemetrisi kapalı.
- DOĞRULANAMADI: anahtarın faturasız projeye ait olduğu.
- En büyük istek zor görevde yaklaşık 74.000 belirteç tahmini; 200.000 sınırının altında, hız sınırı bekletir ama durdurmaz.

## 4. Anahtar

Uydurma anahtarla, hizmetin hata metni anahtarı geri söylediğinde bile: `requests.jsonl`, `end.json`, stderr, ortamın klasörü ve stdout temiz (ÇALIŞTIRILDI). Anahtar ortamın sürecine hiç girmiyor; bağdaştırıcı kendisi okuyor.

## 5. Kapatma ve öldürme

Goodbye, SIGKILL ve dışarıdan öldürme sonrası: ayrılmış istek 0, açık süreç yok (ÇALIŞTIRILDI). Sonraki görev engellenmiyor. Ardı ardına 503'ten sonra ortak duraklama en çok yaklaşık 144 saniye sürer; sonraki görevin 170 saniyesine sığar (OKUNDU, hesap).

## 6. MODEL_TRIAL.md

- Sayılar kayıtlarla aynı (ÇALIŞTIRILDI): 9, 4, 4 / 11, 16, 11 / 20, 14, 15; toplam 104, tur başına 35; en çok 105 + 315 = 420. 3/3, 3/3, 2/3 doğru.
- Komutlar `$PWD` ile sahte modelle çalıştı: alıştırma 3/3, "Passed: yes"; 429 denemesi 9 görevin hepsinde `fail (policy raised: the agent has ended)`, bağdaştırıcı `"measured": false` (`commands.txt`).
- Kural açıkları: "bağdaştırıcı bozulursa" bir yerde ölçülmedi, bir yerde kaldı; alıştırma kötü çıkarsa denemenin yine yapılacağı ve yarıda kesilen denemenin yinelenmeyeceği yazmıyor.

## 7. Donmuş dosyalar ve testler (ÇALIŞTIRILDI)

- `frozen.sha256` içindeki 10 dosya aynı; `src/` `9904c05`'ten beri değişmemiş.
- `test_rules.py` 99, `test_with_copies.py` 9, `test_gemini.py` 18 geçti. Sızıntı testleri 19/19.
- `test_gemini.py` denetim sırasında 08.59.58'de değişti (`import gemini` adı düzeltildi); sonuç yeni sürümündür. Benim ilk koşum `local_only.sb` içindeydi ve orada 15 + 2 test kaldı: sandbox `/bin/ps` komutunu yasaklıyor. Koruyucu olarak ağ ve `.env` engelleyen `guard.py` ile yeniden koştum. `test_with_copies` sandbox içinde geçti.

## Zorunlu düzeltmeler

**A. `gemini_agent.py`.** Aynen bu fark (`runs/audit_alk/model/proposed_fix.diff`). Düzeltilmiş kopyada saldırıların hepsi doğru sınıfa düştü, 200'lü web sayfası dışında (`attack_with_fix.txt`), `test_gemini.py` 18/18 (`test_gemini_with_fix.txt`). `test_repeated_requests_count_towards_the_35` içinde `== 33 + 1` yerine `== 33` olmalı: eski `replies` sayısı cevapsız kalan son isteği de sayıyordu. Tabloda kalan durumlar için test eklenmeli.

```diff
--- alk_env/gemini_agent.py
+++ alk_env/gemini_agent.py
@@ -42,6 +42,7 @@
 above, and the answer comes back as its result.
 """
 MAX_REQUESTS = 35  # per task, repeated ones included
+FAIR_REPLIES = 25  # what our product agent may use (runner.policy, k4)
 # The environment waits 300 s for an answer and 1800 s for a task. One request may take 120 s, so
 # none starts later than this.
 ANSWER_START_S, TASK_START_S = 170, 1660
@@ -89,7 +90,7 @@
     def __init__(self, client: Client, lines: Any, out: Any) -> None:
         self.client, self.lines, self.out = client, lines, out
         self.started, self.tools = time.monotonic(), None
-        self.counts = {"steps": 0, "replies_with_several_calls": 0, "replies_without_call": 0}
+        self.counts = {"replies": 0, "steps": 0, "replies_with_several_calls": 0, "replies_without_call": 0}
 
     def receive(self) -> dict[str, Any]:
         line = self.lines.readline()
@@ -112,6 +113,7 @@
                     {"role": "user", "content": compact(task)}]
         while True:
             reply = self.client.chat(messages, tools=self.tools, tool_choice=TOOL_CHOICE)
+            self.counts["replies"] += 1
             messages.append(reply.message)  # unchanged: may carry signatures
             self.counts["replies_with_several_calls"] += len(reply.tool_calls) > 1
             for call in reply.tool_calls:
@@ -124,29 +126,30 @@
                 messages.append({"role": "user", "content": self.step(reply.text)})
 
 
-def why(error: Exception, client: Client | None, tools: Any) -> tuple[str, bool]:
-    """(reason, measured). Not measured: only what the model cannot have caused, judged as in the
-    product (`runner.llm.ArmLLM._status_of`)."""
+def why(error: Exception, client: Client | None, player: Player | None) -> tuple[str, bool]:
+    """(reason, measured). Measured: only what the model caused. See MODEL_TRIAL.md."""
     if isinstance(error, Over):
         return "environment", True
-    if isinstance(error, CallCapReached):
-        return "request_cap", True
+    if isinstance(error, CallCapReached):  # repeated requests may have used up the model's share
+        return "request_cap", player.counts["replies"] >= FAIR_REPLIES
     if isinstance(error, RequestTooLarge):
         return "conversation_too_long", True
     if isinstance(error, (DailyLimit, QuotaExceeded)):
         return "quota", False
     if isinstance(error, NotMeasured):
         return "service", False
-    if isinstance(error, LLMError) and client:
+    if isinstance(error, OSError):  # the environment is gone, or the disk is full
+        return "adapter_error", False
+    if isinstance(error, LLMError) and client and client.last_status != 200:
         if client.gave_up:
             return "service", False
-        if client.last_status == 200:
-            return "unusable_answer", True
-        try:  # does the service refuse a harmless request too?
-            refuses_all = client.refuses_everything(tools, TOOL_CHOICE)
+        try:  # the model is to blame only if the service takes a harmless request
+            client.refuses_everything(player.tools, TOOL_CHOICE)
         except (NotMeasured, CallCapReached):
-            refuses_all = False
-        return ("service", False) if refuses_all else ("refused_request", True)
+            return "unclear_refusal", False
+        return ("refused_request", True) if client.last_status == 200 else ("service", False)
+    if isinstance(error, UnicodeError) or client and client.last_status == 200:
+        return "unusable_answer", True  # there was a reply, but it cannot be read or passed on
     return "adapter_error", False
 
 
@@ -169,11 +172,11 @@
         client.ledger.reserve(client.run, MAX_REQUESTS)  # refuses if the day's rest is too small
         player.play()
     except Exception as error:
-        reason, measured = why(error, client, player and player.tools)
+        reason, measured = why(error, client, player)
         end = {"stopped_by": reason, "measured": measured,
                "detail": f"{type(error).__name__}: {error}", "record": folder.name}
         if player:
-            end |= {**player.counts, "model": client.model, "replies": client.turns,
+            end |= {**player.counts, "model": client.model,
                     "http_requests": client.calls, "tokens": client.total_tokens}
         print(write(end), file=sys.stderr, flush=True)
         if player:
```

**B. MODEL_TRIAL.md, "Not measured is not a wrong answer" paragrafının ikinci cümlesinden sonraki paragrafın sonuna kadar.** `If the quota runs out ... It is not repeated.` ve `These count as a **fail** ... harmless one.` yerine:

> If the quota runs out, the service fails, the time runs out while waiting for it, or the adapter itself breaks, the adapter ends without an answer. The environment then writes `fail` with the reason "the agent has ended" or "no answer in time", and its `Passed: no` does not know the difference. The adapter's record does: `"measured": false`. A task with the reason "no answer in time" is not measured, whatever the adapter's record says. Such a task is reported as **not measured**, and its round as incomplete. It is not repeated.
>
> These count as a **fail**, because the model caused them (`"measured": true`): the 35 requests are used up and the model gave at least 25 replies (the limit of our product agent); the conversation is too long for one request; a reply that cannot be read or passed on; a request that the service refuses although it accepts a harmless one. If the 35 requests are used up with fewer than 25 replies, or if the harmless request gets no clear answer, the task is not measured.

**C. MODEL_TRIAL.md, "Order", 3. maddenin sonuna:**

> It follows whatever the result of the practice is, unless the connection cannot be repaired; then that is reported. If the trial is interrupted, it is not started again: finished tasks are reported, the others are not measured.

## Notlar (engel değil)

1. Yalnız yavaş cevaplar yüzünden 1660 saniye dolarsa da "ölçülmedi" yazılır, "waiting for a free slot" nedeniyle; neden cümlesi yanıltıcı, sınıf plana uygun.
2. `runs/alk_env/gemini/` `.gitignore` içinde değil ve `pack.py` onu paketlemiyor. Sahte turda 12 görev 5,3 MB tuttu; gerçekte daha büyük olur.
3. İlk gerçek turdan sonra README, BASVURU ve FORM'daki "No agent with a model has played yet" yanlış olur.
4. `runs/alk_env/dev/20261230T060700467142Z` ve `20261230T060731044691Z` benim **sahte model** kayıtlarımdır, Gemini sonucu değildir; adları `outside` olduğu için karıştırılmamalı. `dev.tar.xz` içinde yoklar. Paket yenilenirse bu cümle yanında durmalı.

KALDI

## 2. tur (30 Aralık 2026)

Yalnız değişenlere bakıldı. Model çağrısı yok, `.env` açılmadı, sayaç 0. Hepsi ÇALIŞTIRILDI, aksi yazılmadıysa.

- **Sapma doğru.** 35. istek yinelenirken sınır dolarsa neden artık `request_cap`; hüküm cevap sayısına göre: 34 ve 25 cevapta ölçüldü, 24 cevapta ölçülmedi. Bu, B metniyle aynı kural. Benim farkım 34 cevapta "ölçülmedi" derdi ve kendi metnimle çelişirdi.
- **Saldırı** (`attack.py`, üç sınır durumu eklendi; `attack_round2.txt`): bir satır dışında hepsi doğru sınıfta. Kalan satır HTTP 200 ile web sayfası; planda "a reply that cannot be read" olarak önceden kaldı sayılıyor, 1. turda da nottu.
- **Kod ile plan (OKUNDU):** çelişki yok. B ve C aynen girmiş. "No answer in time" kuralını kod bilemez; plan ortamın nedenine bakılmasını söylüyor, bunun testi de var.
- **Yeni testler:** 1. turda yanlış sınıflanan bütün satır türlerini kapsıyor. `function: null` ayrı denenmemiş; boş `message` ile aynı koldan geçiyor ve saldırıda doğru çıktı.
- **Not 1** kapandı: süre dolunca neden artık "last trouble: none" diyor. `.gitignore` ve `pack.py` `runs/alk_env/gemini/` klasörünü kapsıyor (OKUNDU; paketleme denenmedi).
- **Donmuş 10 dosya ve `src/`** değişmemiş. Testler: 99 + 9 + 34 geçti; sızıntı 19/19.

Not: `pack.py` yeniden koşulursa `dev.tar.xz` 1. turdaki iki sahte model kaydımı da alır; Gemini sonucu olmadıkları yazılmalı.

GEÇTİ
