# Arayüz: bağımsız denetim (26 Aralık 2026, 15.30-16.10 TSİ)

**Sonuç: KALDI.** Tamamlanmış koşuların gösterimi ham kayıtla aynı, müşteri yanıtı ve güvenlik sağlam. Kalma nedeni: durdurulan veya bozulan koşularda sayfa yanlış şey söylüyor, "Stop"a yeniden basmak kopya bırakabiliyor ve tam test takımı bu commit'te geçmiyor.

İncelenen commit: `87c19ad`. Gemini veya Future AGI çağrısı yapılmadı. Kod ve eski kayıtlar değişmedi. Betikler: `runs/audit_ui/`. Canlı koşu ve onaylarım geçici klasörde kaldı (aşağıda). Aksi yazılmadıkça ÇALIŞTIRILDI.

## Engelleyen bulgular
1. **Kişinin durdurduğu koşu "teknik arıza" ve "Finished" görünüyor.** `src/ui/static/app.js:269`, `src/ui/server.py:190-193`. Tarayıcıda görüldü: "Finished. Stopped by a person." ve yanında "The run broke off for a technical reason". Neden: `no_result` sonucu da "finished" sayılıyor ve tek cümle bütün nedenlere yazılıyor.
2. **Playbook bitip ajan başlamadan durdurulan veya çöken koşu, onaylanabilir "Not proven" oluyor.** `src/ui/server.py:179-193`. Kurulmuş kayıtla denendi: `worker.json` "stopped" ve "failed" iken durum "finished", hüküm NOT_PROVEN, yanıt onaya açık. Ajan hiç çalışmadı. Pencere dar: eldeki ajanlı canlı koşuda iki klasörün açılışı arası yaklaşık 0,1 sn.
3. **"Stop"a yeniden basmak sahipsiz Vikunja bırakabiliyor.** `src/ui/server.py:233-237`, `src/ui/static/app.js:393`. Her basış yeni SIGINT gönderiyor; düğme durma bitene kadar (4 sn'ye kadar) açık. 20 tekrarlı durdurmanın 1'inde bir kopya (PID 83853, ebeveyn 1, klasörü `app-yqqpu17s`) açık kaldı. Birkaçında koşunun `end` kaydı da yazılmadı. Tek basışta 6 denemede artık yok. Kalan süreci ve klasörünü ben sildim.
4. **Model yanıt vermemişken "The model answered without choosing a step / no tool was called" yazıyor.** `src/ui/view.py:339-341`. Model çağrısı sürerken durdurunca oluşuyor: `llm` kaydında `error` da `tool_calls` da yok.
5. **İz sunucusuna ulaşılamayınca "Sent to ..., but not confirmed there" yazıyor.** `src/ui/static/app.js:257`. Kapalı porta karşı denendi: günlükte "Failed to export spans", ekranda "Sent". Gönderildiği bilinmiyor.
6. **Tam test komutu bu commit'te çalışmıyor.** `runs/stageB/tests/full_run.sh:9-11`: `test_ui` hiçbir bölümde yok, betik "a test file is in no part" deyip çıkıyor. `ui` eklenmiş kopyamda (`runs/audit_ui/tests/full_run_with_ui.sh`) 1022 geçti, 1 kaldı: `tests/test_ui.py:290`. Neden: `src/ui/worker.py:32` playbook koşusunda da `.env` okuyor, yalıtım bunu yasaklıyor (PermissionError). Yalıtım dışında `test_ui.py` 22/22 geçti.

## Engellemeyen bulgular
- Model hizmeti kapalıyken sayfa dakikalarca "The agent is choosing its next step" diyor (`view.py:691`). Hata satırı ancak çağrı bitince geliyor. Durdurma çalışıyor.
- Hata metni çok uzunsa başlığa olduğu gibi giriyor: "The free model service failed 6 times (ConnectionError: ...)" (`view.py:333-336`).
- "Stopping. The copies are being removed." notu iş bitince ve başka kayda geçince de duruyor (`app.js:393`).
- Yaklaşık 390 genişlikte "Investigate" veya "Replay" basınca sayfa adımlara kaymıyor; hüküm gelene kadar bir şey olmamış gibi görünüyor.
- Yarıda kalan koşular kayıt listesinde yok; yalnız adresle açılıyor (`server.py`, `overview`). 54 eski kayıtta böyle bir koşu zaten yok.
- "The customer did nothing wrong" (`view.py:36`) ölçülmüş bir şey değil.
- Olmayan bir sütun numarası yanıtta "a new column" olur (`reply.py`, `_column`). Uygulama 9999'u kabul ediyor (`runs/audit_ui/bucket.py`). Kapının FACTS denetimi bunu eler (OKUNDU); kabul edilmiş bir hükümde görülmedi.
- SYMPTOM_BEFORE "ilgisiz örnekler bozuktu" diye de kalabilir, ama ekran "the problem did not show" der (OKUNDU, `gate.py`; kayıtlarda yok).
- README satır 7 hâlâ "There is no user interface yet" diyor.

## 1. Doğruluk
- `check.py` 54 kaydın hepsini ham dosyalardan ayrı saydı: hüküm, yanıt, süre, model çağrısı, token, 418 deney adımı ve sonucu, kapı turları ve her denetimi, kopya sayısı, sıra, iz kimliği, span sayısı ve doğrulama. **Gerçek fark 0.** Betik 3 fark verdi; hepsi betiğimden: aynı koşudaki iki önerinin kopyalarını topluyordu, sayfa kabul edilen önerininkini gösteriyor.
- 8 kaydın bütün ekran metni ayrıca okundu: `wkdu_r1`, `ysoa_r2`, `hudp_r2`, `dmfo_r1`, `jfwk_r3`, `abzg_r2`, `hzmo_r1`, `qvte_r2`. Dört hüküm türü, kapı retleri, biçimi bozuk istekler ve HTTP 503'ler bunların içinde. Uydurma adım yok.
- "All n checks passed" kabul edilen 33 hükmün hepsinde doğru. "Updating alone does not help" yanlış ayar hükümlerinin hepsinde tabloyla uyuşuyor.
- "The problem is gone" ajanın kendi ölçüsüdür. Kapı sonra tersini bulabilir (`jfwk_r3`); ret satırı bunu açıkça gösteriyor.
- Altyapı hatası: listedeki kayıtlarda yok. Pilot, hata denemesi ve `k3b_case-abzg` kayıtları `view.build` ile açıldı: "No result", hüküm yok, yanıt yok.
- Kayıtlar açılışta sarı "Recording" kutusu ve hükümde "recording" etiketiyle belli.

## 2. Müşteri yanıtı
- Yanıtlar kayıtlı öneri ve kapı sonuçlarından yeni kodla yeniden üretildi (`replies.py`, kabul edilen kapılı koşular). Eski metinden farkı: kural cümlesi kalktı; sütunlar adıyla, süzgeç seçeneği adı ve değeriyle yazılıyor. Yeni değerler ölçülen değişikliklerle aynı (`cgia` Done -> Shipped, `ysoa` Waiting -> To-Do, `wmgo` false -> true).
- Yapılmamış işi yapılmış gösteren cümle yok. Modelin taslağı sayfaya ve yanıta girmiyor (işaretli taslakla denendi).
- `src` içinde `dondurma-2`'den beri yalnız `runner/reply.py` değişti ve `ui/` eklendi. Kapı, hüküm ve sayım aynı.

## 3. İddialar
Tek çağrıya üstünlük veya "kök nedeni bulur" iddiası yok. Sınırlar görünüyor: hazır vakalar, sentetik veri, API ile ölçüm, açıklamanın yanlış olabileceği.

## 4. Güvenlik
- Yalnız 127.0.0.1 dinleniyor; yerel ağ adresi ve ::1 bağlanamadı.
- Yabancı 8 Host değeri 403. start, stop ve approve için 7'şer yabancı veya eksik Origin 403. JSON dışı 3 içerik türü 415. 14 yol ve kimlik denemesi 404.
- Betik ekleme: model ifadesine ve onaylayan adına HTML kondu, metin olarak göründü; sayfada `img` ve `script` oluşmadı. Şikâyet ve uygulama yanıtı da `textContent` ile yazılıyor (OKUNDU). İçerik güvenlik ilkesi var.
- Sahte anahtarlar sunucu hatasında geri yollandı; sayfa, yanıt, günlük ve koşu dosyalarında bulunmadı ("[REDACTED]"). Gerçek `.env` değerleri `runs/ui`, `src`, `docs`, `tests` içinde yok.

## 5. Davranış
| Deneme | Sonuç |
|---|---|
| Canlı playbook koşusu, en çok 2 kopya | geçti |
| Aynı anda 6 başlatma | 1 kabul, 5 ret |
| Koşarken sayfa yenileme | koşu sürdü, sayfa ona döndü |
| Sunucu SIGKILL, yeni sunucu | koşu bitti, ikinci koşu reddedildi; yeni sunucu durduramıyor |
| Sunucu SIGTERM | artık süreç yok |
| Tek "Stop", 6 zamanda | artık yok; metin yanlış (bulgu 1) |
| Tekrarlı "Stop" | bulgu 3 |
| Aynı anda 4 onay | 1 kayıt, 3 ret |
| Kota yetersiz (gerçek sayaç 459/480) | seçenek kapalı, nedeni yazıyor |
| Model kapalı, HTTP 400 | hüküm yok, "No result" |
| İz sunucusu kapalı | hüküm duruyor; metin yanlış (bulgu 5) |

Model ve iz denemeleri `fakeworker.py` ile yapıldı: yerel sahte model, sahte anahtar, geçici kota günlüğü, dışarıya ağ kapalı. HTTP 429 ve model yanıtlarken durdurma için kurduğum iki deneme **koşulmadı**.

## 6. Kullanılabilirlik
Uygulama içi tarayıcı, 1920x1080 ve 390x844. 390'da yatay taşma ve kesilen metin yok. Bakılan sayfada (1920, `jfwk_r1`) en düşük karşıtlık 5,75. Başlatma ve onay klavyeyle çalıştı. Vikunja bilmeyen biri akışı izleyebilir (TAHMİN, kullanıcıyla denenmedi).

## 7. Tam test
Bulgu 6. Kayıtlar: `runs/audit_ui/tests/`. Bölümler: c 571 geçti; a 321 geçti; b 130 geçti, 1 kaldı. En çok 4 kopya; başka süreçlerin 2 kopyası 2551 ve 2574.

## Bıraktıklarım
- Depoda: `runs/audit_ui/` ve bu dosya. Commit yok.
- Geçici klasörde (`/private/tmp/claude-501/s/649716099013/scratchpad/denet_ui/`): `home` ve `home2` altındaki koşular, `home/approvals.jsonl` içinde 2 deneme onayı. `runs/ui/live` ve `runs/ui/approvals.jsonl` değişmedi.
- 2551 ve 2574'e dokunulmadı; başka kopya kalmadı.
