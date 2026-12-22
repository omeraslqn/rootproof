# Gemini ilk gerçek ölçüm

23 Aralık 2026, `gemini-3.5-flash-lite`. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN.

Betik: `scripts/probe_gemini.py`. Ham kayıt: `runs/stage0/gemini_probe/llm_raw.jsonl` (6 satır = 6 üretim çağrısı, tavan 8). Özet ve yanıt başlıkları: aynı klasörde `probe_20261222T221216Z.json` (model listesi ve satır 1-5) ve `probe_20261222T221242Z.json` (satır 6). `--native` seçeneği ilk koşudan sonra eklendi.

Yalnız uydurma, nötr içerik gönderildi. Hiçbir yere iz gönderilmedi.

## Sonuç (ÇALIŞTIRILDI)

- Anahtar çalışıyor. Model listesinde 75 model var, `gemini-3.5-flash-lite` içinde; `thinking: true`, giriş sınırı 1.048.576, çıkış sınırı 65.536.
- Araç çağrısı geçerli: `get_temperature({"city": "Lisbon"})`. Araç sonucu geri verilince doğru yanıt geldi (17 °C).
- Düşünce imzası zorunlu: araç çağrısı imzayla geldi (`extra_content`). Aynen geri gönderilince 200, silinince `400 Function call is missing a thought_signature`. `Reply.message` geçmişe değiştirilmeden eklenmeli.
- `reasoning_effort: "medium"` kabul ediliyor ve etkili: aynı soruda medium 249 düşünme tokeni, alan gönderilmeyince 0.

| Satır | Çağrı | Durum | Giriş | Çıkış | Düşünme | Toplam | Süre (sn) |
|---|---|---|---|---|---|---|---|
| 1 | düz, medium | 200 | 31 | 11 | 249* | 291 | 1,828 |
| 2 | düz, effort yok | 200 | 31 | 12 | 0* | 43 | 4,485 |
| 3 | araç çağrısı, medium | 200 | 61 | 17 | 40* | 118 | 4,518 |
| 4 | araç sonucu, medium | 200 | 139 | 11 | 0* | 150 | 1,124 |
| 5 | satır 4, imzasız | 400 | - | - | - | - | 0,573 |
| 6 | düz, medium, yerel (native) API | 200 | 31 | 11 | 278 | 320 | 3,127 |

\* OpenAI uyumlu uç düşünmeyi ayrı vermiyor; değer `toplam - giriş - çıkış` farkıdır. Yerel API'de aynı fark tam olarak `thoughtsTokenCount` (278) çıktı.

Her durum bir kez ölçüldü. Süreler bu yüzden yalnız örnektir; satır 2'nin düşünmeden satır 1'den uzun sürmesi oynaklığı gösteriyor.

## Kota ve katman

- Hiçbir yanıtta hız sınırı veya kalan kota başlığı yok. 429 görülmedi. RPM / TPM / RPD hâlâ BİLİNMİYOR. ÇALIŞTIRILDI
- Yerel API `serviceTier: "standard"` ve `X-Gemini-Service-Tier: standard` döndürdü. ÇALIŞTIRILDI. Bu, isteğin işlenme sınıfıdır (standard / flex / priority); ücretsiz veya ücretli hesap bilgisi değildir. Alan gönderilmeyince varsayılan "standard"dır. OKUNDU: https://ai.google.dev/gemini-api/docs/optimization
- Yanıtlarda faturalandırmanın açık olduğunu düşündüren bir şey yok. Ama **faturalandırmanın kapalı olduğu API'den kanıtlanamaz.** Kullanıcı https://aistudio.google.com/rate-limit sayfasında projenin Free katmanda olduğunu ve RPM / TPM / RPD değerlerini kontrol etmeli.

## 60 koşunun token tahmini (TAHMİN)

Çağrı sayısı tasarımdan: K1 0; K2 ve K3 toplam 30 tek çağrı; K4 15 koşu x 10-25 çağrı. Toplam 180-405 çağrı.

Ölçümden alınan: medium çağrı başına çıkış + düşünme 11-289 token (300 alındı). Araç turunda giriş 78 token büyüdü; bu, 17 çıkış + 40 düşünme + kısa araç sonucuyla uyumlu, yani düşünme sonraki turda giriş olarak yeniden sayılıyor olabilir.
Ölçülmemiş varsayımlar: K4 ilk istem 3.000 token; her tur geçmişe 900 token ekler (600 araç çıktısı + 300 model); K2/K3 çağrısı 5.000 giriş + 1.000 çıkış.

| | K4 10 çağrı | K4 25 çağrı |
|---|---|---|
| K4 koşusu başına giriş | 70.500 | 345.000 |
| K4 koşusu başına çıkış + düşünme | 3.000 | 7.500 |
| 15 K4 koşusu | 1,10 milyon | 5,29 milyon |
| 30 tek çağrı | 0,18 milyon | 0,18 milyon |
| **Toplam** | **yaklaşık 1,3 milyon** | **yaklaşık 5,5 milyon** |

Sonucu en çok araç çıktısının boyu değiştirir. Deneme koşuları hariçtir. İlk gerçek K4 koşusunun kaydıyla yeniden hesaplanmalı.

## Kod için notlar

- `LLMClient.output_tokens` düşünmeyi içermez (`completion_tokens`). Düşünme dahil sayı için `total_tokens - input_tokens` kullanılmalı. `src/llm/` değiştirilmedi.
- `LLMClient` yanıt başlıklarını kaydetmiyor; bu ölçümde betik ekledi. Kota başlığı gelmediği için şimdilik kayıp yok.
