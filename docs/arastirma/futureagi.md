# Future AGI izleme araştırması

Bütün sayfalar 23 Aralık 2026'da okundu. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN.

## Paketler

| Paket | Sürüm | Kullanım | Etiket |
|---|---|---|---|
| `fi-instrumentation-otel` | 1.5.2 (Python >=3.10, <3.16) | `register`, `FITracer`. Kuruldu; tek gereken bu. | ÇALIŞTIRILDI: `runs/stage0/pip_freeze.txt` |
| `futureagi` | 0.9.0 | `fi.Client` ile iz okuma. Kurulmadı: pandas ve scipy getiriyor, aynı REST ucu `requests` ile okunuyor. | OKUNDU |
| `traceAI-openai`, `traceAI-google-genai` | 0.1.16, 0.1.5 | SDK'ları otomatik izler. Kurulmadı; span'leri elle açıyoruz. | OKUNDU |

Kaynak: https://pypi.org/project/fi-instrumentation-otel/ , https://pypi.org/project/futureagi/

## Anahtarlar

- `FI_API_KEY` ve `FI_SECRET_KEY`. OKUNDU: https://docs.futureagi.com/docs/get-started/send-your-first-trace
- Alınacak yer: https://app.futureagi.com/dashboard/keys (BUILD → Keys → Create API key). İkisi yalnız bir kez gösterilir. OKUNDU: https://docs.futureagi.com/docs/admin-settings/api-keys
- `FI_BASE_URL` ve `FI_TRACES_URL` bulutta boş kalır. Yerel kurulumda ikisi de gerekir (8000 ve 4318). Ayrıntı: `futureagi_yerel.md`.

## Ücretsiz plan (Developer) — OKUNDU

Kaynak: https://docs.futureagi.com/docs/billing/reference/pricing ve https://futureagi.com/pricing

- 0 $, "no credit card", ücretsiz paylarda sert durur.
- İz alımı ayda 1 GB (günlüklerle ortak), saklama 14 gün. **24 Aralık izleri 7 Ocak 2027 civarında silinir; teslim 6 Ocak.** Ham kopyalar `runs/` altında tutulmalı.
- Kayıtta 10 $'lık tek seferlik kredi var. İkinci 10 $ kart doğrulaması ister; YAPMA.
- Kota dolunca toplayıcı 429 döner: https://docs.futureagi.com/docs/observe/troubleshooting/no-traces-appearing
- 45 LLM'li koşunun 1 GB altında kalması beklenir. TAHMİN; araç çıktıları büyükse ölçülmeli.

## Elle span

`src/llm/tracing.py`: `start_tracing`, `traced_chat` (LLM), `traced_tool` (TOOL). Koşunun kök span'i `FiSpanKindValues.AGENT` ile açılır. `register` içinde `ProjectType.OBSERVE` verilmeli; varsayılan EXPERIMENT. Kaynak: https://docs.futureagi.com/docs/sdk/tracing/fitracer

## İzin gerçekten ulaştığını doğrulama

- `force_flush()` kanıt değildir; dışa aktarma hatası programı durdurmaz.
- `GET {FI_BASE_URL}/tracer/trace/{trace_id}/` (bulutta `https://api.futureagi.com`), `X-Api-Key` ve `X-Secret-Key` başlıklarıyla. SDK karşılığı `client.traces.get(id)`; yanıtta `observation_spans` var. OKUNDU: https://docs.futureagi.com/docs/sdk/reference/traces
- `confirm_trace` bu ucu en çok 90 saniye yoklar. Beklenen bütün span adları sunucudan dönmeden `confirmed: true` demez.
- Anahtarsız GET bu uçta 401 döndü; uç var ve kimlik istiyor. ÇALIŞTIRILDI: `runs/stage0/futureagi_keyless_get.txt`

### Belirsiz
- Kimlik biçimi: açık kaynak sunucu 32 haneli hex'i UUID'ye kendisi çeviriyor, ikisi de olur. OKUNDU: `vendor/future-agi/futureagi/tracer/views/trace.py`
- Yanıt yapısı (`observation_spans`, `observation_span.name`, `children`) sunucu kodunda da böyle. OKUNDU: `trace_detail.py`. Gerçek yanıt henüz görülmedi; bulutun aynı kodu çalıştırdığı TAHMİN.

## Duman testi

`.venv/bin/python scripts/smoke_trace.py` (tek LLM çağrısı, tek araç çağrısı). `--roundtrip` ikinci çağrıyla araç sonucunu modele geri verir; gerçek ajandan önce bir kez koşulmalı.

- Anahtarsız: açık mesaj, çıkış kodu 2. ÇALIŞTIRILDI (`.env` olmayan kopyada): `runs/stage0/no_key_exit.txt`
- Sahte sunucuyla: gerçek OTLP dışa aktarma, geri okuma, kayıp iz (çıkış 1) ve 429 (çıkış 3) denendi. Yankılanan anahtarın dışa giden iz gövdesine girmediği de denetlendi. ÇALIŞTIRILDI: `runs/stage0/test_llm.txt`
- Bulut/yerel seçimi, `--jsonl-only` ve OpenTelemetry JSONL kopyası sahte sunucuyla denendi. ÇALIŞTIRILDI: `runs/stage0/futureagi_local/test_llm.txt`
- Gerçek Gemini ve yerel Future AGI ile: API geri okumasıyla doğrulandı. ÇALIŞTIRILDI: `futureagi_yerel.md`. Future AGI bulutu 24.12.2026 17:02 TSİ: bir iz API geri okumasıyla doğrulandı. ÇALIŞTIRILDI: `runs/stage0/smoke_trace_20261224T140154Z.json`. Bulut arayüzünde kullanıcı gördüğünü bildirdi (24.12.2026, kullanıcı beyanı).
