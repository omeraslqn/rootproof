# Future AGI'de izlere puan ekleme

Erişim: 26 Aralık 2026. Platforma hiçbir şey gönderilmedi, giriş yapılmadı, anahtar okunmadı; aşağıdaki yol **denenmedi**.
OKUNDU = belgede veya kodda yazıyor. TAHMİN = bizim yorumumuz.
KOD = `vendor/future-agi` (commit `9b929de`, 22 Aralık). Bulutun aynı sürümü çalıştırdığı TAHMİN.
BELGE = https://docs.futureagi.com/docs

## Öneri
1. **Ana yol:** kendi kod puanlarımızı "Annotation Scores" API'siyle var olan 10 ize ekle. Belgede ayrı bir ücret kalemi yok, model çağırmaz.
2. **Yanına bir tane yerel "Code Eval":** 17 `tool-propose_verdict` span'i üzerinde. Tanıtım hakkından yaklaşık 0,0085 $ harcar. Jüri "Evals" ekranında da sonuç görür.
3. LLM hakemi kullanma: gerek yok, kredi harcar.
4. **k4 qvte hatasını şu hâliyle "izle bulundu" diye sunma** (bölüm 4).

## 1. Ücretsiz planda hangi değerlendirmeler çalışır?

| Tür | Ücret | Model |
|---|---|---|
| SDK ile kendi makinemizde | 0 $ | gerekmez (yerel ölçütlerde) |
| Bulutta Code Eval (kural/kod) | 1.000 koşu 0,50 $ | yok |
| Bulutta LLM hakemi veya Turing Flash | 1.000 koşu 1,00 $ | Future AGI modeli; dış model seçilirse model ücreti de eklenir |
| Turing Small / Large | 2 katı / 5 katı | Future AGI modeli |
| Kendi model anahtarımızla hakem | yalnız koşu ücreti | bizim kotamız kullanılır (TAHMİN: Gemini kotamızı yer) |

Kaynak: BELGE/billing/reference/pricing ve BELGE/billing/concepts/what-you-are-billed-for. OKUNDU

- **Bulut değerlendirmesi için aylık ücretsiz pay yazmıyor.** Ücretsiz pay sütununda yalnız yerel SDK değerlendirmesi var. OKUNDU
- Developer planında kayıtta tek seferlik 10 kredi (10 $) var; bulut değerlendirmesi bundan düşer. **Kart gerekmez.** İkinci 10 kredi kart ister: YAPMA. OKUNDU
- Hak bitince kullanım durur, karttan para çekilmez. OKUNDU. Bizim hesapta kaç kredi kaldığı bilinmiyor; kullanıcı Settings → Usage Summary'de bakabilir.
- Code Eval sınırları: 30 saniye (en çok 60), 1 MB çıktı, ağ kapalı. BELGE/evaluation/guides/code-evals OKUNDU
- **Risk:** aynı sayfa, bulutta özel kodun geçici olarak durdurulabildiğini yazıyor (`CUSTOM_CODE_EVALS_PAUSED`). Şu an açık mı, bilinmiyor.
- Ajan tipi değerlendirme, Turing ve Instant eval bulutta plana bağlı (BELGE/billing/reference/capabilities). Developer planında açık olup olmadığı belgede net değil; önerilen yol bunlara dayanmıyor.

## 2. Kendi puanımızı yükleyebilir miyiz?

**Evet, var olan ize.** OKUNDU
- `POST /model-hub/scores/bulk/`: bir ize birden çok puan. `source_type: "trace"`, `source_id`, `scores[]` (`label_id`, `value`, `notes`, `score_source: "api"`). BELGE/api/annotations/scores/bulk-create-scores ve KOD `api_contracts/openapi/swagger.json`
- Önce etiket gerekir: `POST /model-hub/annotations-labels/` (`thumbs_up_down`, `numeric`, `categorical`, `text`, `star`). BELGE/api/annotations/labels/create-label
- `score_source` verilmezse "human" yazılır. **Mutlaka `api` verilmeli**, yoksa kod puanı insan puanı gibi görünür.
- Aynı etiket, aynı kuyruk ve aynı hesapla ikinci yazım yeni kayıt açmaz, eskisini günceller. BELGE/annotations/concepts/scores
- Okuma: `GET /model-hub/scores/for-source/?source_type=trace&source_id=...`; sonuç `runs/` altına yazılabilir.
- Puan projenin varsayılan kuyruğuna bağlanır; kuyruk yoksa sunucu açar (KOD `model_hub/views/scores.py`, `annotation_queue_helpers.py`). Kuyruk sayısı plana bağlı (BELGE/annotations/reference/queue-settings-and-limits); ücretsiz sınır sayısı bulunamadı. Bu yolun sınıra takılmaması beklenir: TAHMİN.

**Ayrım:** bunlar platformda "Annotations" başlığında durur, "Evals" sonucu değildir. "Future AGI ölçtü" denmez; "kendi kod puanlayıcımızın puanları, Future AGI'de ize bağlı" denir.

Diğer yollar:
- Puanı span özelliği olarak yazmak: belge bunun yerel Evals satırı olmadığını söylüyor ve span kapanmadan yazılıyor; bitmiş pilot izlerine uymaz. BELGE/cookbook/quickstart/inline-evals-tracing OKUNDU
- Veri kümesine satır ve sütun olarak yüklemek mümkün (BELGE/api/datasets), ama ize bağlı görünmez; gerek yok. TAHMİN

## 3. On pilot izi için en küçük yol

İzler: `runs/stageB/pilot1/batch/*/trace_checks.jsonl`; 10/10 bulutta doğrulanmış. OKUNDU

### Ölçüler (hepsi kodla, modelsiz)

| Etiket | Tür | Tanım | Kaynak | Pilotta beklenen |
|---|---|---|---|---|
| `verdict_correct` | evet/hayır | Son hüküm ve çare doğru mu | `src/scorer`, `truth.json` | yalnız hüküm adıyla k3b 3/5, k4 4/5; çareyi puanlayıcı ayrıca bakmalı |
| `first_claim_passed_gate` | evet/hayır | İlk öneri kapıdan geçti mi (kanıt iddiayı taşıyor mu) | ilk `gate_feedback` | k3b 3/5, k4 1/5 |
| `check_notices_fix` | evet / hayır / ölçülmedi | Kullanılan denetim, doğru çareden sonra "yok" dedi mi | `experiment`, `gate` | k4 qvte: hayır (e5). Diğerleri hesaplanmadı |
| `proposal_form_valid` | evet/hayır | Bütün önerilerin biçimi geçerli mi | `proposal`, `FORM` | 9/10; k3b wkdu hayır |
| `requests_turned_back` | sayı | Geri çevrilen deney isteği | `result.json`, `counts.turned_back` | k3b 0; k4 toplam 8 (`NOTES.md` 9 diyor, ölçülemeyenleri de sayıyor) |

"Beklenen" sütunu `events.jsonl`, `facts.txt` ve `NOTES.md` kayıtlarından elle okundu; puanlayıcı çıktısı değildir. OKUNDU

- `check_notices_fix` kör denetimi ölçer. Doğru çare hiç denenmediyse "ölçülmedi" yazılır, "evet" değil.
- `first_claim_passed_gate` hükmün doğruluğu değildir; KANITLANMADI önerisi de "kabul" alır. Kesin iddia sayısı ayrıca verilmeli.
- Her nota ham kaydın yolu ve satırı yazılır.

### Adımlar
1. Tanımları yaz ve dondur; sonra 10 koşudan yerel `scores.json` üret. Denetçi elle birkaçını doğrular.
2. Beş etiketi oluştur, varsayılan kuyruğa ekle (`get-or-create-default`, `add-label`), kimlikleri kaydet. Kuyruk kurma reddedilirse yalnız etiket ve puan dene.
3. **Önce tek ize** gönder, API'den oku, kullanıcı arayüzde baksın. Sonra kalan dokuzu.
4. On izi geri oku, yerel puanla karşılaştır, yanıtları `runs/stageB/pilot1/fagi_scores/` altına yaz.
5. Code Eval (isteğe bağlı): `POST /model-hub/eval-templates/create-v2/`, `eval_type: "code"`. Girdi span'in `output.value` alanı, kural `accepted == true`. Geçmişe dönük görev yalnız `tool-propose_verdict` span'leriyle, `spans_limit` 17. BELGE/observe/guides/setup-evals

Yeni paket gerekmez; `requests` ve `tracing.py` içindeki `TraceTarget.headers` yeter. TAHMİN
Code Eval 17 koşu x 0,0005 $ = 0,0085 $. Yanlış span seçilirse sayı artar; süzgeç önce arayüzde sınanmalı.
Yeni dünyaların koşularına, doğru sayıları açılmadan puan veya cevap konmaz (`docs/ASAMA_B_PROTOKOL.md` bölüm 8).

## 4. "İz veya puanla bulundu" nasıl dürüstçe gösterilir?

Rehber şunu istiyor: bir iz veya değerlendirme yanlış olduğunu gösterdiği için düzeltilen bir şey (`docs/arastirma/yarisma_kurallari.md`). OKUNDU

**Şu anki aday (k4 qvte, kör denetim) uygun değil.** `NOTES.md` hem "from the records only" diyor hem de düzeltilirse izin "found by a trace" kaydı olacağını yazıyor. Bunlar çelişiyor; protokol bölüm 8 ham kayıttan bulunan eski hatanın böyle sunulmasını yasaklıyor. Sonradan puan yüklemek bulunuş sırasını değiştirmez.

Bu hata için söylenebilecek doğru cümle: "Pilotta yanlış sonucu gördük, nedenini yerel koşu kaydından çıkardık; aynı adımlar Future AGI izinde de görülüyor; düzeltmeyi oradaki puanla izledik." Bonusu karşılayıp karşılamadığına jüri karar verir.

Gerçekten "bulundu" demek için:
1. Puan tanımları önce commit edilir.
2. İkinci pilotun izleri gelir; yerel kayda bakılmadan **önce** puanlar ve bulut izi incelenir.
3. İlk görülen sorun saat, iz kimliği, puan ve ekran görüntüsüyle yazılır.
4. Ayrı bir commit ile düzeltilir; aynı dünya yeniden koşulur; yeni iz ve puan yazılır. Kötüleşirse o da yazılır.
5. Yeni hata çıkmazsa bu kanıt iddia edilmez.

Tek tekrarla iyileşme rastlantı olabilir; sayı küçükse açıkça söylenir. Eski dünyalardaki sonuç başarı kanıtı sayılmaz.

## 5. Jüri ne görür?

- İz ayrıntısında adım adım model ve araç çağrıları; "Annotations" sekmesinde beş puan ve notları. BELGE/annotations/guides/annotate-without-a-queue OKUNDU
- İz listesinde puana göre süzme. BELGE/observe/guides/explore-dashboard/filters OKUNDU
- Code Eval yapılırsa Evals sonucu ve gerekçesi.
- Herkese açık, salt okunur iz bağlantısı oluşturulabilir. BELGE/observe/guides/share-a-trace OKUNDU. Puanların bu görünümde çıktığı doğrulanmadı. Bağlantı açmak dışarıya yayımlamaktır: önce kullanıcıya sorulur.
- **Süre sorunu:** ücretsiz planda izler 14 gün saklanır (OKUNDU). 26 Aralık izleri 9 Ocak civarında silinir; 1. tur 9-10 Ocak, final 16 Ocak. Finalde canlı gösterilecek iz 3 Ocak veya sonrasında üretilmeli. TAHMİN (gün hesabı)
- Bu yüzden ekran görüntüsü, video ve API yanıtları hemen `runs/` altına alınmalı.

## Belirsiz kalanlar
- Hesapta kalan kredi; bulutta Code Eval'in şu an açık olup olmadığı.
- Ücretsiz planda kuyruk sayısı sınırı.
- Paylaşılan izde puanların görünüp görünmediği.
- API ile yazılan puanın bulut arayüzünde beklendiği gibi göründüğü. İlk tek izlik deneme bunu gösterir.
