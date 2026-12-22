# Denetim: Aşama 0, Vikunja ortamı ve kurulum commit'i

Tarih: 23.12.2026. Denetçi işi yapmadı ve hiçbir şeyi düzeltmedi. Ham çıktı: `runs/audit_stage0/`.

## Karar: KALDI
Kod, ortam ve Dünya 2 ölçümü geçti. `docs/arastirma/vikunja.md` içinde bir yanlış neden açıklaması ve ham kaydı olmayan ÇALIŞTIRILDI iddiaları var. Düzeltme yalnız belge ve kayıt işi; Python katmanında zorunlu düzeltme yok.

## Zorunlu düzeltmeler
1. **Yanlış neden açıklaması** (son paragraf, OKUNDU): "2.3.0 bütün sütunlardaki eşleşenleri sayar" doğru değil. 2.3.0 **sütun sayısını** sayar.
   - ÇALIŞTIRILDI: kayıtlı filtre, boş Doing, sınır 2, panoda filtreye uyan yalnız 1 görev: 412. Boş Doing, sınır 4, uyan 6 görev: 200. Eşleşen görev sayılsaydı sonuçlar tersi olurdu; pano 3 sütunlu, 3 >= 2 ve 3 < 4.
   - OKUNDU: `checkBucketLimit`, `ReadAll` sonucunun üçüncü değerini kullanır; `task_collection.go` (v2.3.0, satır 171-172) kanbanda bunu `len(tasksInBuckets)`, yani sütun sayısı olarak döndürür. 2.4.0 kaynağındaki yorum da "görev toplamı" dediği için yanıltıcıdır.
   - Önemi: `docs/PLAN.md` ile çelişir ve kapı ya da dünya tasarımını yanlış yönlendirebilir.
2. **Ham kaydı olmayan ÇALIŞTIRILDI iddiaları**: açılış süresi, SIGTERM -15 / SIGINT 0. Denetimde ikisi de doğru çıktı (`audit_signals.jsonl`), ama yapanın `runs/stage0/` kaydında yok. Kayıt eklenmeli veya bu denetim kaydına bağlanmalı. İndirme anında `com.apple.quarantine` bulunmadığı iddiası da kayıtsız ve artık geriye dönük doğrulanamaz; böyle yazılmalı.
3. **Saat kapsamı eksik yazılmış**: aşağıdaki "Saat" sınırları belgeye eklenmeli.

## Kontroller
| Kontrol | Sonuç | Kanıt |
|---|---|---|
| SHA-256, iki zip, GitHub API `digest` ile | Aynı | `binaries.txt` |
| Zip içindeki ve diskteki ikili dosya, `.sha256` ile | Aynı | `binaries.txt` |
| Testler, Python 3.9.6 ve 3.12.16 | 8/8 ve 8/8 | `tests_system_python/`, `tests_venv/` |
| Dinleme soketi, iki sürüm ve yükseltilmiş kopya | Yalnız 127.0.0.1 | `audit_probe.jsonl` |
| Kopya bağımsızlığı, yükseltme (117 -> 128 geçiş), yeniden başlatma | Geçti | test çıktıları |
| Süreç ve geçici klasör temizliği | Kalıntı yok | `cleanup` satırları, `pgrep`, `$TMPDIR` |
| Sır taraması | Bulunmadı; `.env` yok ve yok sayılıyor | elle grep |
| CLAUDE.md ve ajan dosyalarında dünya cevabı | Bulunmadı | grep ve okuma |

Soket kontrolü anlık `lsof` görüntüsüdür; sürekli ağ izlemesi yapılmadı. Yapanın testi soketi yalnız 2.3.0'da denetliyor; 2.4.0 bu denetimde doğrulandı.

## Dünya 2 iddiası: sıfırdan yeniden üretildi (ÇALIŞTIRILDI, API)
Normal pano, Doing'de 2 bitmiş kart, sınır 2, üçüncü kart taşınıyor. Denetimde sorgu filtresi taşıma isteğine de eklendi.

| Filtre | 2.3.0 | 2.4.0 |
|---|---|---|
| Görünüme kayıtlı | 412 / 10004 | 200 |
| Yalnız `?filter=` | 412 / 10004 | 412 / 10004 |

- Aynı 2.3.0 verisi: yalnız yeniden başlatma 412, 2.4.0'a yükseltilmiş kopya 200.
- 2.4.0'da kayıtlı filtre varken Doing'de 2 açık kart olunca hâlâ 412: sınır çalışıyor.
- Sonuç: filtre görünüme kayıtlıysa Dünya 2, plandaki YANLIŞ AYAR tanımına uymuyor. Yöneticinin karar vermesi gerekir.

## Saat (ÇALIŞTIRILDI, iki sürüm)
`testclock.c` yalnız alt süreçte `clock_gettime(CLOCK_REALTIME)` ve `gettimeofday` sonucuna sabit saniye ekler. Monoton saat değişmez. SIP ve Gatekeeper açık; ikililer ad hoc imzalı, hardened runtime yok, bu yüzden imza veya ayar değişmeden yükleniyor.

- Geçmiş ve gelecek tarihte HTTP `Date`, `created`, SQLite kaydı ve JWT `exp` kaydırılmış saati izledi. Çalışırken gece yarısı geçişi de doğru.
- Saat her yeniden başlatmada başa döner: sonradan açılan görev daha eski `created` aldı. `created` sırasına dayanan denetim yanılır.
- JWT: aynı başlangıçla yeniden açılışta token geçerli. Saat 2 gün ileri alınınca eski token 401, yeni giriş 200. Geri alınınca eski token 200.
- `time()` kaydırılmıyor (`shim_scope.txt`) ve iki ikili de `_time` sembolünü içe aktarıyor (`time_imports.txt`). Denenen davranışlarda etkisi görülmedi; hangi kodun kullandığı incelenmedi.
- Dosya zaman damgaları çekirdekten gelir, gerçek saattedir (TAHMİN).
- Cron işleri denenmedi. Go zamanlayıcıları gerçek süreyle beklediği için saat sıçraması cron'u tetiklemez (TAHMİN).

## Doğrulanamayan
- `docs/PLAN.md` "aynen" iddiası: denetçiye talimatın yalnız başı ve sonu ulaştı. Görülen kısımlar okunarak karşılaştırıldı, fark görülmedi; orta kısım doğrulanamadı.
- Diğer OKUNDU satırları (silme uç noktaları, biten görevin sütunu, görünüm güncellemesinin tüm sütunları yazması) ayrıca denetlenmedi. Saat dilimi satırı v2.3.0 / v2.4.0 `task_collection_filter.go` ile tutarlı.

---

# Yeniden denetim (23.12.2026)

## Karar: GEÇTİ
Önceki KALDI kararındaki üç madde de kapandı. Düzeltmeyi yapan değil, denetçi kontrol etti.

| Madde | Sonuç | Kanıt |
|---|---|---|
| 1. Neden açıklaması | Kapandı. Belge artık 2.3.0'ın sütun sayısını sınırla karşılaştırdığını yazıyor; kaynak kod ve denetim deneyiyle uyumlu | `vikunja.md` son bölüm |
| 2. Eksik ham kayıtlar | Kapandı. 12 açılış: 0,053-0,060 sn; SIGTERM 6/6 -15, SIGINT 6/6 0. Quarantine satırı "KAYITSIZ, ARTIK DOĞRULANAMAZ" olarak işaretli | `runs/stage0/probe_startup_signals.jsonl` |
| 3. Saat sınırları | Kapandı. `created` sırası, 401, `time()`, cron yazılmış | `vikunja.md`, `testclock.c`, `env.py` açıklamaları |

- Testler güncel kodla yeniden koşuldu: 8/8 (`runs/audit_stage0/tests_reaudit/`).
- `docs/PLAN.md`: oturum kaydındaki ilk kullanıcı iletisiyle programla karşılaştırıldı (`plan_compare.py`, `plan_compare.txt`). İçerik birebir aynı; tek fark dosya sonundaki satır sonu karakteri. Açık madde kapandı.
- Yönetici kararı belgede: Dünya 2'de filtre yalnız sorgu parametresi. Ölçülen davranışla tutarlı (iki sürümde de 412).
