# Model araştırması

Bütün sayfalar 23 Aralık 2026'da okundu. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN.

## Seçim: `gemini-3.5-flash-lite`

| Bulgu | Etiket | Kaynak |
|---|---|---|
| Metin üreten en yeni kararlı Flash-Lite kimliği `gemini-3.5-flash-lite`. 3.8 Flash-Lite yalnız TTS. Gemini 4 ailesinde "Flash-Lite" adlı model yok. | OKUNDU | https://ai.google.dev/gemini-api/docs/models |
| Ücretsiz katmanda giriş ve çıkış "Free of charge". | OKUNDU | https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite |
| Function calling ve thinking destekli; giriş sınırı 1.048.576, çıkış sınırı 65.536 token. | OKUNDU | https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite |
| Varsayılan düşünme düzeyi `minimal`. Google, araç kullanan ajanlarda erken durmayı önlemek için `medium` veya `high` öneriyor. | OKUNDU | https://ai.google.dev/gemini-api/docs/whats-new-gemini-3.6 |
| `temperature`, `top_p`, `top_k` kullanımdan kalkıyor; istemci bunları göndermez. Koşular sıcaklıkla sabitlenemez. | OKUNDU | aynı sayfa |
| Araç çağrısıyla gelen "thought signature" sonraki turda aynen geri gönderilmeli, yoksa 400. | OKUNDU | https://ai.google.dev/gemini-api/docs/thought-signatures?generate-content=true |
| OpenAI uyumlu uç: `https://generativelanguage.googleapis.com/v1beta/openai/`. Google, OpenAI kütüphanesi kullanmayanlara yerel API'yi öneriyor. Gemini ile yerel model tek kod yolundan geçsin diye uyumlu uç seçildi. | OKUNDU | https://ai.google.dev/gemini-api/docs/openai |
| `gemini-helium` ve `gemini-4-hydrogen` da ücretsiz katmanda "Free of charge". Plan Flash-Lite dediği için seçilmedi. | OKUNDU | https://ai.google.dev/gemini-api/docs/pricing |

Model gerçek anahtarla HENÜZ ÇAĞRILMADI.

## Ücretsiz sınırlar

- Google bu model için ücretsiz RPM / TPM / RPD sayısı YAYIMLAMIYOR. Sayfa, hesabın sınırları için AI Studio'ya yönlendiriyor ve belirtilen sınırların garanti olmadığını söylüyor. OKUNDU: https://ai.google.dev/gemini-api/docs/rate-limits
- Aynı sayfadaki "Gemini 3.5 Flash-Lite 10.000.000" satırı ücretsiz günlük istek sınırı değil, Batch API kuyruk tablosundadır. OKUNDU
- Sınırlar anahtar başına değil, proje başınadır. RPD, Pasifik saatiyle gece yarısı sıfırlanır; aralıkta bu 11.00 TSİ'dir. OKUNDU (saat çevrimi hesap)
- Ücretsiz katmanda harcama temelli sınır yok (N/A). OKUNDU

### Gerçek kota nasıl görülür
1. Çağrı harcamadan: https://aistudio.google.com/rate-limit (giriş gerekir). Doğru projeyi seç, `gemini-3.5-flash-lite` satırındaki RPM / TPM / RPD değerlerini ve projenin **Free** katmanda olduğunu yaz.
2. Kotayı bilerek doldurma. 429 gelirse istemci, sunucu gönderdiyse `quotaId`, `quotaValue` ve bekleme süresini `QuotaExceeded` içine koyar. Bu alanların geleceği TAHMİN; gerçek 429 görülmedi.

### Plana yeter mi?
- İhtiyaç: 15 ajan koşusu x 10-25 çağrı + 30 tek çağrı = 180-405 çağrı. Deneme ve tekrar payı hariç.
- Sonuç: BİLİNMİYOR. AI Studio'da RPD en az 500 görünürse 405 çağrı ve küçük bir pay sığar. Daha azsa koşular 11.00 TSİ sıfırlanmasının iki yanına bölünebilir.
- RPM düşükse `LLMClient(min_interval_s=60/RPM)` kullanılır.
- Araçlı ajan geçmişi her turda yeniden gönderir; TPM de kontrol edilmeli.

## Veri ve hesap koşulları (OKUNDU)

- Ücretsiz kullanımda içerik ve yanıtlar Google ürünlerini geliştirmek için kullanılır, insan incelemesi olabilir. Hassas, gizli veya kişisel bilgi gönderilmemeli. Yalnız sentetik veri kullandığımız için uygun. https://ai.google.dev/gemini-api/terms (yürürlük 23 Mart 2026)
- API istemcisini AEA, İsviçre veya Birleşik Krallık kullanıcılarına açmak için ücretli hizmet şart. Yerel deneme bunu yapmıyor; ürün yayımlanırsa önemli. Aynı sayfa.
- Bazı ücretsiz projeler telefonla QR doğrulaması ister; hata `403 FREE_TIER_VERIFICATION_REQUIRED`. Bunu kullanıcı yapar, faturalandırma açılmaz. https://ai.google.dev/gemini-api/docs/verification
- Anahtar: https://aistudio.google.com/apikey. Faturalandırması kapalı bir projeden alınmalı; kod katmanı denetleyemiyor.

## Yedek: yerel Qwen

- Makine: Apple M5, 16 GB bellek, yaklaşık 287 GB boş disk. ÇALIŞTIRILDI: `runs/stage0/machine.txt`
- PATH'te ollama, lms ve mlx_lm yok; Uygulamalar'da Ollama veya LM Studio, ev klasöründe bunların model klasörleri yok. ÇALIŞTIRILDI: `runs/stage0/machine.txt`
- Öneri: Ollama ile `qwen3.5:9b-q4_K_M`, 6,6 GB indirme, 256K bağlam. Model sayfasında `tools` etiketi var. OKUNDU: https://ollama.com/library/qwen3.5/tags
- MLX seçeneği `qwen3.5:9b-mlx` 8,9 GB; 16 GB bellekte payı daha dar. Boyut OKUNDU, bellek yorumu TAHMİN.
- Baktığım Qwen 3.6, 3.8 ve 4 etiketlerinde 9B yok; en küçükleri 17 GB ve üstü. OKUNDU: https://ollama.com/library/qwen4/tags
- 16 GB bellekte uzun geçmişle hız ve araç çağrısı kalitesi ölçülmedi. Bağlamı sınırlamak gerekebilir. TAHMİN
- Ollama kurulumu ve model indirmesi kullanıcı onayı bekler; ikisi de yapılmadı.
- Yedeğe geçiş otomatik değildir. Gemini ile yerel model sonuçları aynı karşılaştırmada karıştırılmamalı.

## Kod

- `src/llm/client.py`: `LLMClient(provider="gemini"|"local").chat(messages, tools)`.
- 429: hemen `QuotaExceeded`, tekrar yok. 500/502/503/504: en çok 2 tekrar. Ağ hatası: `LLMError`, tekrar yok. Her HTTP denemesi sayılır ve JSONL'e yazılır; başlıklar kaydedilmez.
- 429 gövdesi ne olursa olsun (boş, HTML, liste, bozuk) `QuotaExceeded` verir; yalnız ek ayrıntı kaybolur.
- `src/llm/secrets.py`: bilinen anahtarları (URL ve JSON kodlu biçimleri dahil) gelen yanıttan, dışa giden her span'den, kayıtlardan ve Python günlüklerinden siler. Gemini'ye giden istek gövdesi değiştirilmez.
- Google SDK kullanılmadı: belgelere göre 429'da kendiliğinden yeniden deniyor. OKUNDU: https://ai.google.dev/gemini-api/docs/troubleshooting
- `reasoning_effort` varsayılanı `medium`; her çağrı kaydına yazılır. `min_interval_s` çağrılar arası en az süredir, varsayılanı 0 (kapalı).
- Sahte yerel sunucu testleri: `tests/test_llm.py`, çıktı `runs/stage0/test_llm.txt`. ÇALIŞTIRILDI
