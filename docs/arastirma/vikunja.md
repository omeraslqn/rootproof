# Vikunja 2.3.0 / 2.4.0: yerel ortam ve API notları

Etiketler: **ÇALIŞTIRILDI** = bu Mac'te koştu, ham kayıt var. **OKUNDU** = kaynak kodda (GitHub, v2.3.0/v2.4.0 etiketi) okundu, denenmedi.
Hiçbir şey tarayıcıda denenmedi; hepsi API düzeyinde.

Ham kayıtlar (`runs/stage0/`):
- `sha256.txt`: indirme özetleri
- `test_20261222T215427Z/`: son test koşusu (`output.txt`) ve bütün istek/yanıtlar (`test_*.jsonl`)
- `test_20261222T214945Z/`: açıklama satırları düzeltilmeden önceki başarılı koşu
- `test_20261222T214928Z/`: önceki koşu; testler geçti ama reddedilen kopyada boş geçici klasör kaldığı görüldü, düzeltildi
- `probe_view_filter.py` + `.jsonl`: görünüm filtresi denemesi
- `probe_startup_signals.py` + `.jsonl`: açılış süresi ve kapatma sinyalleri

Bağımsız denetim: `docs/denetim/asama0_vikunja.md`, ham kayıtlar `runs/audit_stage0/`.

## İkili dosyalar (aksi yazmıyorsa ÇALIŞTIRILDI)
- SHA-256 iki zip için de GitHub API `assets[].digest` değeriyle aynı. Zip içindeki `.sha256` dosyaları da tutuyor.
- macOS engellemedi; hiçbir öznitelik silinmedi, imza değiştirilmedi.
- KAYITSIZ, ARTIK DOĞRULANAMAZ: indirme anında `com.apple.quarantine` özniteliği görülmediği not edilmişti, ama ham kayıt alınmadı. Kanıt sayılmaz.
- 12 açılışta (sürüm başına 6) hazır olma süresi 0,05-0,06 saniye. SIGTERM düzgün kapatmıyor (6/6 çıkış -15); SIGINT kapatıyor (6/6 çıkış 0). Katman SIGINT kullanır. Kayıt: `runs/stage0/probe_startup_signals.jsonl`.
- 2.3.0 verisi 2.4.0 ile açılınca 11 geçiş eklendi (117 -> 128). Anlık görüntü değişmedi, 2.3.0 ile yeniden açıldı.

## Python katmanı
```python
from vikunja_env import start
with start("2.3.0", config={"service.timezone": "Europe/Istanbul"}) as app:
    app.register("tester", "Synthetic-pass-1")
    app.request("GET", "/projects")      # Response(status, body, headers); HTTP hatası fırlatmaz
    app.stop(); snap = app.snapshot()
with start("2.4.0", snapshot=snap) as copy:  # taze kopya; config ve saat miras kalır
    copy.login("tester", "Synthetic-pass-1")
    copy.restart()                       # aynı sürüm ve veri; port değişebilir, token geçerli kalır
snap.delete()
```
- `records` her çağrıyı tutar; parola ve token gizlenir. `version` alanı da kayıtta vardır: ajana verilecek çıktıda süzülmesi gerekebilir.
- Dış ağ: mailer, webhook, Sentry, Unsplash, geçiş araçları kapalı; vekil sunucu ölü adrese ayarlı. `lsof` ile yalnız 127.0.0.1 dinleme soketi görüldü (tek an; sürekli ağ izlemesi yapılmadı).
- Test: `python3 -m unittest -v tests/test_vikunja_env.py`

## Sabit saat (ÇALIŞTIRILDI: mümkün)
`start(..., clock_start=<unix saniye>)`. Küçük bir C kitaplığı (`testclock.c`, `clang` ile derlenir) `DYLD_INSERT_LIBRARIES` ile yalnız o sürecin saatini kaydırır. sudo, sistem saati veya güvenlik ayarı değişmez.
- İki sürümde de `created` ve filtredeki `now` kaydırılmış saati izledi (`test_shifted_clock.jsonl`).
- Saat donmaz: verilen andan başlayıp normal hızla akar. Her açılış ve yeniden başlatmada başa döner.

Sınırlar:
- ÇALIŞTIRILDI (denetim): yeniden başlatmadan sonra açılan görev, öncekinden daha eski `created` alabilir. Denetimler `created` sırasına dayanmasın.
- ÇALIŞTIRILDI (denetim): saat 2 gün ileri alınınca eski token 401 verir; yeniden giriş çalışır. Aynı başlangıç saatinde token geçerli kalır.
- ÇALIŞTIRILDI (denetim, `shim_scope.txt`, `time_imports.txt`): libc `time()` kaydırılmaz ve iki ikili de bu sembolü içe aktarır. Denenen davranışlarda etkisi görülmedi; nerede kullanıldığı incelenmedi.
- DENENMEDİ: cron işleri. TAHMİN: Go zamanlayıcıları gerçek süreyle beklediği için saat sıçraması cron'u tetiklemez.

## Uç noktalar (taban `/api/v1`, aksi yazmıyorsa iki sürümde ÇALIŞTIRILDI)
Oluşturma PUT (201), güncelleme POST (200).

| İş | Çağrı |
|---|---|
| Kayıt / giriş | `POST /register`, `POST /login` -> `token` |
| Proje oluştur / güncelle | `PUT /projects`, `POST /projects/{p}` `{title, identifier}` |
| Projeler | `GET /projects` |
| Görünümler | `GET /projects/{p}/views`, `GET` ve `POST /projects/{p}/views/{v}` |
| Sütunlar | `GET` ve `PUT /projects/{p}/views/{v}/buckets`, `POST .../buckets/{b}` `{title, limit, position}` |
| Kart taşı | `POST /projects/{p}/views/{v}/buckets/{b}/tasks` `{task_id}` |
| Pano içeriği | `GET /projects/{p}/views/{v}/tasks` -> sütunlar, `tasks` ve `count` |
| Görev | `PUT /projects/{p}/tasks`, `GET` ve `POST /tasks/{t}` |
| Görev listesi | `GET /projects/{p}/tasks?filter=...` |
| Sıralama | `GET .../views/{v}/tasks?sort_by=position&order_by=asc` (`index` de olur) |
| Konum | `POST /tasks/{t}/position` `{project_view_id, position}` |
| Numarayla görev | `GET /projects/{p}/tasks/by-index/{n}`: yalnız 2.4.0; 2.3.0'da 404 |
| Kayıtlı filtre | `PUT /filters` `{title, filters: {filter}}`, `GET /filters/{f}` |
| Kullanıcı saat dilimi | `GET /user` -> `settings`, `POST /user/settings/general` (tüm nesne) |
| Silme | `DELETE` ile proje, görev, görünüm, sütun, filtre (**OKUNDU**) |

## Davranışlar ve tuzaklar
- ÇALIŞTIRILDI: Yeni projede list, gantt, table, kanban görünümleri ve To-Do / Doing / Done sütunları gelir. List görünümünde hazır `done = false` filtresi vardır.
- ÇALIŞTIRILDI: Dolu sütuna taşıma 412, kod 10004. Kartı başka sütuna taşımak yer açar, görevi silmez.
- ÇALIŞTIRILDI: Sütun güncellerken `position` göndermezsen 0 olur ve sütun başa geçer. OKUNDU: görünüm güncellemesi de tüm sütunları yazar. Önce GET, sonra tam nesneyi POST et.
- ÇALIŞTIRILDI: Kayıtlı filtre, `-(id) - 1` numaralı sahte projedir ve kendi kanban sütunları vardır. 2.4.0'da yeni kullanıcıya hazır "My Open Tasks" filtresi gelir; numaralar sürümler arasında kayar, sabit yazma.
- ÇALIŞTIRILDI: `index` proje içinde 1'den artar. `identifier`, proje tanımlayıcısı yoksa `#1`, varsa `ALP-1`.
- ÇALIŞTIRILDI: `service.timezone` yeni kullanıcının saat dilimine de geçer. Kullanıcınınki ayrıca değiştirilebilir.
- ÇALIŞTIRILDI: Varsayılan kanbanda `done_bucket_id` doludur. OKUNDU: biten görev Done sütununa taşınır, oradan çıkınca bitmemiş olur. Bitmiş kartı Doing'de tutmak için deneme `done_bucket_id = 0` yaptı.
- OKUNDU: `filter_timezone` sorgu parametresi vardır. Kayıtlı filtrede boşsa kullanıcının saat dilimi kullanılır. 2.4.0 tarih sınırlarını UTC'ye çevirir, 2.3.0 `service.timezone`'a.

## Dünya 2 için önemli bulgu (ÇALIŞTIRILDI, `probe_view_filter.jsonl`)
Normal panoda, Doing'de 2 gizli bitmiş kart, sınır 2, üçüncü kartı taşıma:

| `done = false` filtresi nerede | 2.3.0 | 2.4.0 |
|---|---|---|
| Görünüme kayıtlı (`view.filter`) | 412 / 10004 | **200** |
| Yalnız sorgu parametresi (`?filter=`) | 412 / 10004 | 412 / 10004 |

"2.4.0 düzeltmez" beklentisi yalnız filtre sorgu parametresiyse tutuyor. Filtre görünüme kaydedilirse 2.4.0 belirtiyi kaldırır ve dünya YANLIŞ AYAR tanımına uymaz.

**KARAR (yönetici): Dünya 2'de filtre yalnız anlık sorgu parametresi (`?filter=`) olarak kalır, görünüme kaydedilmez.**

OKUNDU: neden `checkBucketLimit`. Pano kayıtlı filtreye aitse veya görünümde kayıtlı filtre varsa 2.3.0 görev yerine panonun **sütun sayısını** sınırla karşılaştırır: `ReadAll` kanbanda toplam olarak `len(tasksInBuckets)` döndürür (`task_collection.go`, satır 171-172). 2.4.0 yalnız o sütunda filtreye uyan görevleri sayar. 2.4.0 kaynağındaki "filtre toplamı" yorumu yanıltıcıdır. Kayıtlı filtre yoksa ikisi de sütundaki bütün kartları sayar.
ÇALIŞTIRILDI (denetim): 3 sütunlu panoda, boş Doing ile sınır 2 ve uyan 1 görev 412; sınır 4 ve uyan 6 görev 200. Sütun sayısı açıklamasıyla uyumlu.
