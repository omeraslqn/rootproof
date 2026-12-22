# Denetim: Aşama 0, model ve izleme

Tarih: 23.12.2026. Denetçi işi yapmadı ve düzeltmedi. Ham çıktı: `runs/audit_stage0/llm/`. Yalnız sahte anahtar ve 127.0.0.1 sahte sunucu kullanıldı; `.env` okunmadı.

## Karar: KALDI
Gemini anahtarı, hata iletisi veya model metni içinde geri gelirse Future AGI izine açık yazılıyor.

## Zorunlu düzeltmeler
1. **Anahtar ize sızabiliyor** (ÇALIŞTIRILDI, `audit_llm.jsonl`). Sahte sunucu anahtarı yanıtta geri verdi; üç durumda da anahtar dışarı giden OTLP gövdesinde bulundu: 400 hata iletisi, 429 hata iletisi, model metni.
   - Neden: `LLMClient._redact` yalnız JSONL kaydını ve ağ hatasını temizliyor. `LLMError` / `QuotaExceeded` iletisi temizlenmeden span istisnasına, `reply.message` de span çıktısına yazılıyor.
   - Yerel dosyalara ve ekrana sızıntı olmadı. Gerçek Gemini'nin anahtarı geri verdiği görülmedi; bu koşullu bir açık. Yine de dış servise gider ve geri alınamaz.
   - Beklenen: istisna iletileri ve ize yazılan her metin temizlensin, dışa giden iz gövdesini denetleyen test eklensin. Mevcut testler yalnız dosyalara bakıyor.
2. **Beklenmeyen 429 gövdesi `QuotaExceeded` vermiyor** (ÇALIŞTIRILDI). `details` içinde metin varsa `AttributeError`, `retryDelay` "1.2.3s" gibi bozuksa `ValueError`. Yeniden deneme yok ve koşu yine duruyor, ama kota durumu genel hata (çıkış 1) sayılır. Ayrıştırma hatası 429'u gizlememeli.
3. **Ham kaydı olmayan ÇALIŞTIRILDI iddiaları**: makine/disk ve yerel model araçları (`model.md`), anahtarsız çıkış 2 ve anahtarsız GET 401 (`futureagi.md`). Son ikisi denetimde doğrulandı ve denetim kaydına bağlanabilir. Makine satırlarını denetlemedim; kayıt eklenmeli.

## Geçenler (ÇALIŞTIRILDI)
| Kontrol | Sonuç |
|---|---|
| `tests/test_llm.py` | 11/11 (`tests.txt`) |
| 429 | Tek HTTP isteği, tekrar yok, duman testinde çıkış 3 |
| 503 sonra 429 | 2 istek, `QuotaExceeded` |
| Sürekli 503 | 3 istekte durdu |
| 403 | Tek istek, `LLMError` |
| Ücretli yedek | Kodda yok; sağlayıcı bir kez seçiliyor, yerel sağlayıcı yalnız bu makineyi kabul ediyor |
| Eksik, boş veya kısmi anahtar | Açık mesaj, çıkış 2, sıfır ağ isteği |
| `.env` olmayan temiz kopyada gerçek betik | Çıkış 2; kabuktaki anahtar kullanılmadı |
| İz sunucuda bulunamaz veya 401 dönerse | "Doğrulandı" denmiyor, çıkış 1 |
| Kaynakta gerçek anahtar biçimi | Bulunmadı |

Kod, anahtarın ait olduğu projede faturalandırmanın kapalı olduğunu denetleyemez; `model.md` bunu dürüstçe yazıyor. Kullanıcı AI Studio'da "Free" yazdığını görmeli.

## Resmî sayfalarla karşılaştırma (OKUNDU, 23.12.2026)
| İddia | Sonuç | Sayfa |
|---|---|---|
| `gemini-3.5-flash-lite` kararlı; function calling ve thinking var; 1.048.576 / 65.536 token | Doğru | ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite |
| Ücretsiz katmanda giriş ve çıkış "Free of charge" | Doğru | .../docs/pricing |
| 3.8 Flash-Lite yalnız TTS | Doğru | .../docs/models |
| Varsayılan `minimal`; araçlı ajana `medium` / `high`; `temperature` kalkıyor | Doğru | .../docs/whats-new-gemini-3.6 |
| Proje başına sınır, Pasifik gece yarısı, AI Studio'ya yönlendirme | Doğru | .../docs/rate-limits |
| 10.000.000 satırının Batch tablosu olduğu | Doğru, "Batch API rate limits" bölümünde | .../docs/rate-limits |
| Google SDK 429'da kendiliğinden yeniden dener | Doğru | .../docs/troubleshooting |
| Future AGI Developer: 0 $, "no credit card", sert sınır, 1 GB/ay, 14 gün | Doğru | futureagi.com/pricing, docs.futureagi.com/docs/billing/reference/pricing |
| İkinci 10 $ kredi kart doğrulaması ister | Doğru | aynı |
| `/tracer/trace/{id}/` ucu | Belgede var; anahtarsız GET 401 | docs.futureagi.com/docs/sdk/reference/traces |

Denetlenmeyen: Ollama / Qwen satırları, veri koşulları, telefon doğrulaması, Gemini 4 ücretsiz katmanı.

## Henüz denetlenemeyen
Gerçek Gemini çağrısı, gerçek kota ve gerçek Future AGI izi: anahtar yok. Aşama 0'ın "bir araç çağrısı ve bir iz" ölçütü bu yüzden AÇIK; sahte sunucu testleri onun yerine geçmez.

---

# Yeniden denetim (23.12.2026)

## Karar: GEÇTİ
Engelleyici sorun yok. Önceki üç madde kapandı. Sahte anahtarlar kullanıldı; kontrol, sahte toplayıcıya gerçekten ulaşan OTLP gövdesinde arama yapılarak yapıldı.

| Önceki madde | Sonuç | Kanıt (`runs/audit_stage0/llm/`) |
|---|---|---|
| 1. İze anahtar sızması | Kapandı: 400, 429 ve model metni durumlarında gövdede anahtar yok | `audit_llm_reaudit.jsonl`, `audit_leaks.jsonl` |
| 2. 429 biçimleri | Kapandı: 12 bozuk biçimin hepsi tek istekle `QuotaExceeded` | `audit_leaks.jsonl`, "shape" satırları |
| 3. Eksik ham kayıtlar | Kapandı: makine, anahtarsız çıkış 2, anahtarsız GET 401; belgedeki değerlerle aynı | `runs/stage0/machine.txt`, `no_key_exit.txt`, `futureagi_keyless_get.txt` |

Testler: 31/31 (`tests_reaudit.txt`).

## Ek sızıntı denemeleri (ÇALIŞTIRILDI)
Üç anahtar birden denendi (içlerinde `+ / = " \` olan örnekler var).

- **Dışa giden izde anahtar yok:** JSON olmayan hata gövdesi, yanıt başlıkları, yönlendirme adresi, araç argümanı (değer, alan adı, bozuk JSON), araç adı ve kimliği, araç sonucu, zincirli istisna dökümü, istem, span adı, öznitelik adı, liste, olay; JSON, çift JSON, URL, çift URL, tam yüzde ve `\uXXXX` kodlaması.
- Toplayıcının hata yanıtında geri verdiği anahtar günlüğe yazılmadı. Gemini anahtarı iz isteğinin başlıklarında yok.
- **Temizlenmeyenler:** base64 (iz ve JSONL), hex (iz ve JSONL), iki ayrı alana bölünmüş anahtar.

## Küçük konular (engellemez)
1. Base64, hex ve bölünmüş anahtar yakalanmıyor. Bilinen hiçbir akış anahtarı bu biçimde üretmiyor. Bölünmüş anahtar metin temizliğiyle güvenilir biçimde yakalanamaz. Asıl koruma, anahtarın araçlara hiç ulaşmamasıdır.
2. Gemini'ye giden istek gövdesi temizlenmiyor (ÇALIŞTIRILDI: istemdeki üç anahtar da gövdede). Şimdilik önemsiz: `.env` dosyasını yalnız `scripts/smoke_trace.py` okuyor, değerleri isteme koymuyor ve Vikunja süreci çağıranın ortamını devralmıyor. Ücretsiz katmanda içerik insan incelemesine açık olabildiği için Future AGI anahtarı oraya giderse gerçek sızıntı olur. Öneri: Aşama 3'te araç çıktısı geçmişe eklenmeden `redact` uygulansın; araçlar dosya veya ortam değişkeni okuyamasın. Kollar denetlenirken buna yeniden bakılmalı.
3. Araç içinde doğan istisnanın bellekteki metni temizlenmiyor; ize temiz gidiyor. Yakalanmazsa yerel ekrana yazılabilir.
4. Uzun ters eğik çizgi dizilerinde temizlik yavaşlıyor: 32.000 karakter 0,7 sn; 1 MB sıradan JSON 0,03 sn (`audit_redact_speed.txt`).

Not: `audit_leaks.py` ilk koşuda denetçinin sahte toplayıcısındaki hata yüzünden yavaşladı; durduruldu, düzeltildi ve baştan koşuldu. Ürün koduyla ilgisi yoktu.

## Hâlâ açık
Gerçek Gemini çağrısı, gerçek kota ve gerçek Future AGI izi. Aşama 0 bunlar olmadan tamamlanmış sayılmaz.
