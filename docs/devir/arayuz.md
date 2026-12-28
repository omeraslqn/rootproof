# Arayüz (26 Aralık 2026)

Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Commit yapılmadı.

## Başlatma
```bash
PYTHONPATH=src .venv/bin/python -m ui     # http://127.0.0.1:8765, --port N ile başka kapı, Ctrl-C ile durur
.venv/bin/python -m pytest tests/test_ui.py
```
Yeni bağımlılık yok. Kod `src/ui/`: `server.py` (sunucu), `view.py` (kayıttan ekrana), `worker.py` (koşuyu bekleyen ve temizleyen süreç), `engine.py` (gerçek koşu), `static/`. Motorda yalnız `src/runner/reply.py` metni değişti (2. tur).

## Nasıl çalışıyor
- Koşu, `runner run`'ın yönlendiricisi açık hâlidir. Tek fark: kapı aynı anda en çok 2 kopya çalıştırır. Aynı anda tek koşu.
- Koşular `runs/ui/live/` altında, onaylar `runs/ui/approvals.jsonl` içinde (git dışında; yeni kopya onaysız başlar). Kota ortak günlükten sayılır.
- Her adım `events.jsonl`, `gate.jsonl` ve `trace_checks.jsonl` dosyalarından okunur. Modelin yanıt taslağı tarayıcıya hiç gönderilmez.
- 54 eski koşu tekrar oynatılabilir: Aşama B'nin 24, Aşama 4'ün 30 koşusu; seçme yapılmadı, kötü sonuçlar da listede. Hep "Recording" yazar.
- Ajanlı koşu 30 istek ayırır. Kota yetmezse seçenek kapanır ve nedeni yazar.
- Yalnız 127.0.0.1. Başlatma, durdurma ve onay, sayfanın kendi kaynağından (Origin) gelmezse geri çevrilir. Sunucu `.env` okumaz; onu yalnız ajanlı koşunun süreci okur.

## Denenenler
| Ne | Etiket | Kayıt |
|---|---|---|
| Kayıttan oynatma, 54 kayıt sonuç dosyasıyla aynı | ÇALIŞTIRILDI | `tests/test_ui.py` |
| Modelsiz canlı koşu, tarayıcıda | ÇALIŞTIRILDI | `runs/ui/live/ui-20261226T121015Z-case-hzmo/` |
| Durdurma: koşu "interrupted", kopya kalmadı | ÇALIŞTIRILDI, API'den | `runs/ui/live/ui-20261226T121039Z-case-dmfo/` |
| Ajanlı canlı koşu, tarayıcıda: 10 istek, 51,4 s, iz Future AGI Cloud'dan geri okundu | ÇALIŞTIRILDI, 1 koşu | `runs/ui/live/ui-20261226T121152Z-case-wmgo/` |
| Klavyeyle oynatma ve onay | ÇALIŞTIRILDI, geçici klasörde | kayıt tutulmadı |
| Kota biterken ajanın başlamaması | ÇALIŞTIRILDI, testte kurulmuş kayıtla | `tests/test_ui.py` |
| Koşu ortasında kota bitmesi, model hizmeti hatası | canlı denenmedi | - |

Bu canlı koşular test sonucu değildir ve ölçülen sayılara katılmaz.

Ekran görüntüleri `runs/ui/screens/`: `round2_1920_*` güncel tasarım, 1920x1080 (ayrı Chrome, başsız): canlı playbook koşusu bitmiş, kayıtlı ajan koşusu, NOT PROVEN, kapının reddi. Diğer dosyalar 1. turdan kalma eski tasarımdır.

## 2. tur: anlaşılırlık (26 Aralık)
Model çağrısı yapılmadı. Hepsi ÇALIŞTIRILDI.
- Vaka seçicide kısa başlık ve yanında kimlik. Başlıklar `server.py` içindeki `TITLES`; elle yazıldı, neden söylemez.
- Her adım: ne yapıldı, ne oldu. Yollar, uzun nedenler, token ve ham kayıt "Details" altında. Değişiklik, araç kutusunun ölçtüğü farktan yazılır; adlar kayıttaki yanıtlardan gelir. Geri çevrilen istekler tek satırla görünür.
- Koşarken "Now:" satırı ve son adım görünür kalır; okuyan kişi "Details" açarsa kaydırma durur. Bitince üstte yolun özeti, sağda hükmün başı görünür.
- Rakip çare cümlesi ölçülen kopyalardan yazılır, örneğin "the problem went away, but ...".
- Kapının ajana söylemediği retler (54 kayıtta 4 tane) nedenini tek satırda açıklar.
- `src/runner/reply.py`: kural cümlesi kalktı. Yeni değer artık adıyla yazılır (süzgeç seçenekleri, sütun adları). Serbest metin yine yazılmaz; o durumda "it is in the reviewer's record" kalır. Hüküm, kapı ve sayım aynı. Eski kayıtlardaki yanıtlar eski metinle durur; yalnız yeni koşular yeni metni alır.

| Ne | Kayıt |
|---|---|
| Canlı playbook koşusu, uygulama içi tarayıcıda | `runs/ui/live/ui-20261226T122450Z-case-hzmo/` |
| Canlı playbook koşuları, görüntü için başsız Chrome'da izlendi | `runs/ui/live/ui-20261226T122531Z-case-hzmo/`, `runs/ui/live/ui-20261226T122628Z-case-hzmo/` |
| `tests/test_ui.py` 22, `tests/test_reply.py` ile `tests/test_runner.py` 117 geçti; sızıntı testleri geçti | kayıt tutulmadı |

## 3. tur: denetimin altı bulgusu (26 Aralık)
Gemini ve Future AGI çağrısı yok. Hepsi ÇALIŞTIRILDI; testler `tests/test_ui.py` içinde.
1. **Durdurulan koşu:** durum "Stopped", metin "Stopped by a person. The run was not finished...". Teknik arıza, kota ve model hizmeti ayrı cümlelerdir.
2. **Karardan önce duran veya çöken koşu:** hüküm ve onaylanacak yanıt yok. Playbook'un sonucu, istenen koşu ajanlıysa tek başına sayılmaz; tek istisna kotanın ajanı hiç başlatmamasıdır ve sayfa bunu yazar.
3. **Durdurma:** istek artık koşu klasöründe bir dosyadır (`stop.json`), yinelemek bir şey değiştirmez. Motor tek SIGINT alır; 20 sn içinde bitmezse zorla kapatılır. Motor ve kopyaları tek süreç grubudur: `worker.py` grubun tümünü öldürür, bitmesini bekler, geçici klasörü siler, sonra sonucu yazar. `worker.py` öldürülürse motor bunu fark edip grubu kapatır. 40 yinelemeli durdurmada artık süreç ve klasör 0: `runs/ui/tests/stops_40.txt`.
4. **Yarıda kesilen model çağrısı** "The model call was interrupted" yazar.
5. **İz:** sunucunun yanıtı `trace_export.jsonl` dosyasına yazılır. "Sent" yalnız bütün parçalar kabul edildiyse; hiçbiri edilmediyse "Not delivered".
6. **Tam takım:** `ui`, `runs/stageB/tests/full_run.sh` b bölümünde. Playbook koşusu `.env` okumaz. Yalıtılmış tam takım: 1036 geçti, kalan 0, en çok 4 kopya (`runs/stageB/tests/full_summary_20261226T131207Z.txt`).

Benzetim (`tests/ui_fake_engine.py`: gerçek motor, bu bilgisayarda sahte model ve iz sunucusu): koşu ortasında HTTP 429, model yanıtlarken durdurma, kapalı ve kabul eden iz sunucusu.

Küçük noktalar: model beklenirken süre yazıyor; uzun hata metni başlığa girmiyor; durdurma notu kalmıyor; dar ekranda başlatınca adımlara kayıyor; yarıda kalan koşular listede; "did nothing wrong" kalktı; yanıtta bilinmeyen sütun "another column"; SYMPTOM_BEFORE iki nedeni ayırıyor; README satırı güncellendi.

Durdurma tarayıcıda da denendi: `runs/ui/live/ui-20261226T131138Z-case-dmfo/`.

## 4. tur: temiz klon bulguları (26 Aralık)
Gemini çağrısı yok. Aksi yazılmadıkça ÇALIŞTIRILDI.
- **Kota sayacı:** canlı dosya artık `state/quota/gemini-3.5-flash-lite.jsonl`; git yok sayar. Eski dosya `runs/stage3/quota/` içinde kanıt olarak durur ve artık yazılmaz. Bu Mac'te sayaç kilit altında bire bir kopyalandı (SHA-256 aynı); `quota --status`: 459 kullanıldı. Klonda aynı komut 0 gösterdi. **`state/` silinirse o günün sayısı kaybolur;** o zaman `runner quota --console-count N` ile konsoldaki sayı girilir.
- **Vikunja yoksa:** `runner` ve sayfa tek cümle söyler ve `sh scripts/get_vikunja.sh` komutunu verir. Betik eldeki resmî zip'lerle denendi; bozuk zip reddedildi. İnternetten indirme yeniden denenmedi.
- Modelsiz komut satırı koşusu artık `.env` okumaz.
- **Konsol:** modelsiz koşu sonunda hükümleri ve `result.json` yolunu yazar. Modelli kol veya held-out dünya içeren klasörde konsol kör kalır.
- Dolu port ve eksik anahtar da tek cümledir.
- Klonda denenen: Vikunja'sız ret, sonra beş vakalık playbook koşusu, 50 sn, 5/5. Klon silindi.
- **Mutlak yollar:** kod, betik ve yaşayan belgelerde göreli yapıldı. `full_offline.sb` `.env` yolunu artık `full_run.sh`'den alır; eskiden başka bir klonda `.env` yasağı çalışmazdı.
- **Ham kayıtlarda kalan** (dokunulmadı; `git grep`): kullanıcının ev yolu `runs/` altında, git'teki 192 dosyada: 65 .txt, 60 .py, 30 .jsonl, 24 .json, 7 .sh, 5 .log, 1 .sb. Kullanıcı adı 203 dosyada. Bu turun yeni test günlükleri sayıma girmedi; onlarda da yol olabilir. En çok: `audit_stage3` 47, `stageB` 33, `yeni_dunyalar` 32, `stage1` 25.
- **Lisans:** README'ye bölüm eklendi: kodumuz MIT; Vikunja AGPL-3.0 (resmî zip'teki `LICENSE`), biz dağıtmıyoruz.

- **Tam takım (OKUNDU):** 4. turun koduyla 1045 geçti, 0 kaldı (`runs/stageB/tests/full_summary_20261226T173817Z.txt`; yönetici koştu). Önceki koşuda kalan 2 test böylece yalıtımda da geçti. `state/` silinmemeli, `git clean -x` çalıştırılmamalı.

## 5. tur: açılış ekranı ve sunucusuz kopya (26 Aralık)
Gemini çağrısı ve Vikunja koşusu başlatılmadı (testlerdekiler dışında). Aksi yazılmadıkça ÇALIŞTIRILDI.

**Açılış ekranı** (`src/ui/opening.py`, `static/app.js` içinde `drawOpening`)
- Aynı şikâyet, iki kurulum: solda yazılım hatası, sağda yanlış ayar. Her cümle ve sayı `runs/stage4/main/` kayıtlarından okunur; kayıt yoksa ekran çıkmaz, vaka sayfası açılır.
- Ayıran satır: yalnız güncelleme solda 3/3 kopyada sorunu giderdi, sağda 0/3.
- Çekici yanlış çare tablonun koşusundan değil, **modelin** kayıtlı koşusundan (soldaki vaka, 2. tekrar): sınır 2'den 0'a; ileti 3/3 kopyada gitti, kapı reddetti, sütun 6 görev aldı. Tablo koşusunda bu çare iddia edilmedi, o yüzden "kapı reddetti" yalnız bu kayıtla söylenebilir. Aynı ret yalnız güncellemenin de yettiğini söyler; ayrıntı o kayıtta.
- "Solved by the playbook": iki tarafta 3/3; bu iki vaka tablonun yazıldığı vakalardandır ve ekran bunu söyler. Model aşaması tek başına 0/3 ve 1/3, ötekiler "Not proven". Sayılar ham `result.json` dosyalarıyla testte karşılaştırıldı. `docs/SONUC_ASAMA_B.md` bu iki vakayı tek tek vermez; kaynak Aşama 4 kayıtlarıdır (OKUNDU).
- Pano çizimi kayıttaki sütun ve görev adlarıyla yapılır; altında "Drawing" yazar.
- Vaka kodu ve kota sayacı vaka sayfasında "Details" altında. Aynı başlıklı vakalar (A), (B) diye ayrılır.
- Adresler: `#` açılış, `#cases` vakalar, `#<koşu>` bir kayıt; tarayıcının geri düğmesi çalışır.
- **Yeni sayfa eklemek ("Set the trap yourself"):** `index.html` içinde `#views` altına bağlantı, aynı adlı bir `<main id=... tabindex="-1" hidden>`, `app.js` içinde `route()` için bir satır. Yalnız canlı çalışacaksa `<!-- live only -->` içine alınmalı; `export.py` şimdilik tek böyle bölüm bekler, ikincisinde bilerek hata verir.
- 30 saniyede anlaşıldığı gerçek bir kişiyle DENENMEDİ.

**Sunucusuz kopya** (`src/ui/export.py`)
```bash
PYTHONPATH=src .venv/bin/python -m ui.export                          # build/site/, git yok sayar
.venv/bin/python -m http.server 8792 --bind 127.0.0.1 -d build/site   # bakmak için
```
- Aynı `app.js` ve `style.css`, bire bir. `index.html` içinden başlatma bölümü çıkarılır, her sayfanın üstüne "Recording of a real run" şeridi konur. Onay formu yok. 54 kayıt, 2,0 MB, başarısızlar dahil.
- Derleme şunlarda durur ve çıktı bırakmaz: ev yolu, kullanıcı ve bilgisayar adı, git adı ve e-postası, e-posta biçimi, hesap/proje kimliği biçimi (UUID ve `..._id` alanları), anahtar biçimi, `.env` değerleri (yorum satırındakiler de), başka site adresi. Bulunan değer yazılmaz, yalnız dosya ve tür yazılır. 6 karakterden kısa `.env` değerleri karşılaştırılmaz.
- Future AGI **iz kimlikleri** (32 onaltılık) sayfada görünür ve engellenmez; hesap kimliği sayılmadı. İstenmezse söylenmeli.
- Alt yolda (`/site/`) başsız Chrome'da 54 kaydın hepsi açıldı, hüküm listeyle aynı, konsol hatası yok, istekler yalnız 127.0.0.1'e gitti (kayıt tutulmadı). GitHub Pages'te DENENMEDİ, yayımlanmadı.

**Testler:** `tests/test_ui.py` ile `tests/test_ui_export.py` 56 geçti (kayıt tutulmadı). `ui_export`, `full_run.sh` b bölümüne eklendi. Bu turun koduyla yalıtılmış tam takım KOŞULMADI. `tests/test_trap.py` hiçbir bölümde olmadığı için `full_run.sh` şu an baştan durur; o dosya bir bölüme eklenmeli.

Görüntüler `runs/ui/screens/round5_*`: `1920_opening`, `1920_cases`, `390_opening` yerel sayfadan; `1920_copy_opening`, `1920_copy_refused_fix`, `390_copy_first_view`, `390_copy_recording` kopyadan.

## 6. tur: denetim düzeltmeleri ve "Set the trap yourself" (26 Aralık)
Gemini çağrısı, yayın ve commit yok. Aksi yazılmadıkça ÇALIŞTIRILDI. 5. tur notlarıyla çelişen yerde bu bölüm geçerlidir.

**Düzeltmeler**
- `export.py` anahtar biçimleri: Google (`AIza`, `AQ.`), OpenAI/Anthropic, GitHub, GitLab, AWS, Slack, Hugging Face, JWT, PEM, `Bearer`; ayrıca "key", "secret", "token", "password" adıyla yazılmış uzun değerler. Hepsi testte çalışma anında üretilen uydurma değerlerle denendi. Tanınmayan bir biçim yine geçebilir; yayından önce elle bir tarama gerekir.
- Kullanıcı ve bilgisayar adı daha uzun sözcüğün içinde de yakalanır. 3-4 harfli ad yalnız başka harfe bitişik değilse sayılır ("mac" / "machine"). Yalnız soyadı veya aksansız yazım hâlâ yakalanmaz.
- Denetim bellekte yapılır, sonra yazılır; hata olursa çıktı klasörü yoktur.
- Kopyada iz **kimliği** yok (denetlenir), yalnız gönderilip gönderilmediği yazar. Canlı arayüz kimliği gösterir.
- Reddedilen çare: ayrı koşu, model tek başına, "Not proven" bitti. 1440x900'de tamamı ilk ekranda.
- Başlıkta "a code gate (fixed checks, not the model) decides"; kartlarda "solved by the playbook without a model".
- Kurulum B: kabul edilen çare görevi taşır, hiçbir ayarı değiştirmez; ekran bunu söyler.
- Bozuk adres (`#%E0%A4%A`) vaka sayfasını açar. `request.json` tek adımda yazılır.

**Tuzak sekmesi** (`#trap`)
- Seçim sunucudan `worker.py`'ye, oradan motora yalnız standart girdinin ilk satırıyla gider (`--pass-line`, `ui.engine --mode trap`). Süreç argümanı, `request.json`, `worker.log`, durum metni ve vaka adında yoktur (`test_a_trap_is_revealed_only_after_the_verdict`). Kurulumun içeriği (görev adları, adres) kayıtlarda görünür; bu kurulumun kendisidir.
- "You chose ..." yalnız `reveal.json` yazılınca, hükümden sonra. Doğru, yanlış, kanıtlanmadı aynı büyüklükte. "Kanıtlanmadı" gerçek bir eski kayıtla (`runs/trap/set1/run1/11`), "yanlış" elle değiştirilmiş geçici bir kayıtla denendi; gerçek yanlış koşu yok.
- Durdurma, tekrarlı durdurma ve `worker.py`'nin öldürülmesi tuzakla da sınandı; artık süreç ve klasör 0. Bitmeyen koşuda hüküm ve karşılaştırma yok. Sunucunun SIGKILL ile öldürülmesi tuzakla ayrıca DENENMEDİ; yol öteki koşularla aynı (OKUNDU).
- Adres farkı metni tek yerde: `server.py` içinde `ADDRESS_NOTE`. "4 of 4" kaynağı `runs/audit_trap/swap.log` (OKUNDU). "Kör" denmez.
- Koşular `runs/ui/live/*-case-trap/` altında; sayfada "Earlier traps" listesinde, vaka kayıtlarından ve Aşama B sayılarından ayrı. Tuzakta onay düğmesi yok.
- Sunucusuz kopyada sekme yok.
- `src/trap/__main__.py`: aşırı iç içe JSON artık düz hata cümlesi verir; aynı düzeltme sunucuda da var.

**Testler:** `test_trap`, `test_ui`, `test_ui_export` birlikte 133 geçti, 0 kaldı (günlük tutulmadı). Sızıntı testleri 17 geçti. `trap` ve `ui_export` `full_run.sh` b bölümünde. Tam takım KOŞULMADI.

**Görüntüler** `runs/ui/screens/round6_*`: `1920_opening`, `1440_opening`, `390_opening`, `1440_copy_opening`, `1440_copy_trace`, `1440_trap_form`, `1440_trap_errors`, `1440_trap_stopped`, `1920_trap_running`, `1920_trap_right`, `390_trap_running`, `390_trap_right`. Canlı tuzak koşuları `runs/ui/live/` altında duruyor.

**Bir başarısız koşu:** `runs/ui/live/ui-20261226T182727Z-case-trap/` başlamadan reddedildi. Neden arayüz değil: `docs/teslim/BASVURU.md` içindeki bir cümle sızıntı taramasına takıldı. O dosya düzeltildikten sonra yeni koşu çalıştı. `docs/` içine şikâyet cümlesi yazılırsa sızıntı testleri yeniden koşulmalı.

**README'de ne yazmalı** (README'yi başka ajan yazıyor):
- `PYTHONPATH=src .venv/bin/python -m ui` → http://127.0.0.1:8765. Üç sekme: iki kayıtlı koşu (düğme "Watch this run", altta "Watch that recorded run"), bütün vakalar, "Set the trap yourself". Tuzak anahtar istemez ve model kullanmaz, ama Vikunja ister. Tablo bu iki neden türü bilinerek yazıldı; yeni neden bulduğunu göstermez.
- `PYTHONPATH=src .venv/bin/python -m ui.export` → `build/site/`: sunucusuz kopya, yalnız 54 kayıt. Bakmak için `.venv/bin/python -m http.server 8792 --bind 127.0.0.1 -d build/site`. Ev yolu, kullanıcı/bilgisayar adı, e-posta, hesap kimliği, bilinen anahtar biçimi veya `.env` değeri bulursa durur ve bir şey yazmaz. Yayımlamaz. "Canlı demo" denmemeli.

## Eksikler
1. **Serbest metin şikâyet yok.** 13 hazır vaka var; kapı her vakada elle yazılmış ölçüm ister. Sayfa bunu söylüyor.
2. Ajanlı canlı koşu yeni tasarımla iki kez denendi (8. tur). Yarıda kalan veya kotası dolan gerçek koşu yeni tasarımda görülmedi.
3. İz için bağlantı yok, yalnız kimlik ve durum var; pano adresinin biçimi doğrulanmadı.
4. Onayda ad doğrulanmaz, "geri çevir" düğmesi yok.
5. `worker.py` ile motor aynı anda SIGKILL alırsa kopyaları kapatacak kimse kalmaz; denetçi denedi: 2 denemenin 2'sinde kopya açık kaldı (docs/denetim/arayuz.md), bilinen sınır.
6. 6. turun bağımsız denetimi yapılmadı.

## 7. tur: son denetimin iki küçük notu
- Tuzak sayfasındaki metin davranışa uyduruldu: seçim, koşu bitince (durdurulsa da) yazılır; yalnız hüküm varsa gösterilir ve karşılaştırılır.
- Reddedilen başlangıç tek düz cümle gösterir; ham ileti "Details" altındadır. Test: `test_a_refusal_is_one_plain_sentence`, `test_a_run_that_lacks_a_key_is_not_called_broken`.
- Araştıranın kendi denetimi kapının ölçümüyle tamamen çelişiyorsa deney kartında not çıkar: "This is the agent's own check. The gate later measured the same on 3 fresh copies: ...". Kayıttan hesaplanır. Test: `test_a_faulty_check_of_the_agent_is_marked_from_the_gate_record`.

## 8. tur: gerçek modelle iki canlı koşu (27 Aralık 2026)
**Koşmadan önce yazıldı.** Kip: "Playbook, then the agent". Sayfadan, ziyaretçi gibi başlatılır. En çok iki koşu; sonuç ne olursa olsun ikisi de yazılır, saklanır, Aşama B sayılarına katılmaz.
1. **`case-wmgo`**: videonun 5. sahnesindeki vaka. Ana testte ajan 3/3 bildi. Aynı sahne canlı da çalışıyor mu diye bakılır.
2. **`case-cgia`**: ana testte ajanın en kötü vakası, 0/3 (`runs/audit_stageB/count.txt`). Yalnız kolay vaka göstermemek için seçildi.

**Sonuç (ÇALIŞTIRILDI, 27 Aralık; ikisi de ilk ve tek deneme, durdurulmadı).**

| | 1. koşu, `case-wmgo` | 2. koşu, `case-cgia` |
|---|---|---|
| Kayıt, `runs/ui/live/` | `ui-20261227T085827Z-case-wmgo` | `ui-20261227T090011Z-case-cgia` |
| Hüküm | Misconfiguration; kapı 1 iddiayı reddetti, 1'ini kabul etti | **Not proven**; ajan iddia sunmadı |
| Deney / kapı kopyası | 6 / 17 | 10 / 0 |
| Model çağrısı / istek | 10 / 10 | 19 / 22 (3 istek HTTP 503) |
| Süre | 51,1 sn | 176,6 sn |
| İz | 21 aralığın hepsi geri okundu | 39 aralığın hepsi geri okundu |

2. koşu ana testteki zayıflığı yineledi: ajan bu vakayı yine çözemedi, yanlış neden de söylemedi. Toplam 32 istek; sayfa 32 kullanıldı, 447 kaldı diyor (`llm.jsonl` satırları: 10 + 22).

**Koşu sırasında bakılanlar:** adımlar tek tek geldi; "Now: Waiting for the model's answer" görünür, 20 saniyeden sonra süreyi de yazar; 503 hatası düz dille adım olarak çıktı, ham hata yalnız Details altında; yanıt ve onay çalıştı (ad: "Automated check, no person"; insan onayı değildir, bu yüzden `runs/audit_ui/automatic_approval_check_20261227/` altına değiştirilmeden taşındı). Kayıttan oynatınca adımlar canlıdakiyle birebir aynı. Sayfa metninde ad, anahtar, hesap kimliği yok. Dosyalarda anahtar ve kişisel ad yok; **`spans.jsonl` içinde Future AGI proje sürüm kimliği (`project_version_id`) var**. Aynı alan Aşama B kayıtlarında da var, yayın filtresi bunu yakalıyor. Bu dosyalar süzülmeden yayımlanmamalı.

**Düzeltilen küçük kusurlar:**
1. Karar verildikten sonra koşu kapanana kadar "Waiting for the model's answer" yazıyordu; şimdi "The investigation is over". Denetimden sonra düzeltildi: son hakkı da reddedilen, yarıda kalan ve model hatasıyla biten koşular da kapsanıyor (`view.py`, `_over`; bütün ajan kayıtlarının her adımında testli). Tabloda da aynısı: "The playbook has finished".
2. Biten koşudan sonra kayıt seçicisi başka bir koşuyu gösteriyordu; şimdi sayfadaki koşuyu gösterir (`app.js`, `pickRecording`; testli, Node yoksa atlanır).
3. Tuzak sayfasındaki uzun gri adres notu: iki cümlesi normal boyda, açıklaması "What this means" altında (testli).

**Görüntüler:** `runs/ui/screens/round7_1920_{wmgo,cgia}_{waiting,middle,end,end_reply,replay}.png`. Düzeltmelerden önce çekildi. Onay görüntüleri onay kaydının yanında.

**Bundan sonra:** onay deneyen otomatik kontrol, sunucuyu geçici klasörle açar: `App(home=GEÇİCİ_KLASÖR)` ve `make_server` (`tests/test_ui.py` böyle yapar). `python -m ui` ile açılan sayfada otomatik onay verilmez.

## 9. tur: dış denetimden sonra (27 Aralık 2026)
- "Two causes" açıklaması artık yalnız ölçüleni söylüyor: denenen çareler içinde iki ayrı düzeltme de gerekliydi; iki bağımsız kök neden kanıtlanmış sayılmaz. "There is exactly one cause" kontrolü "The fix is one single correction" oldu.
- Veri ve sağlam örnek sözleri daraltıldı: "monitored customer data", "healthy examples".
- Hüküm tarafında üç etiket: çare "shown by experiment"; diğer açıklama kapının sayımına göre ("tried, did not help" gibi); ajanın veya tablonun açıklaması "not proven".
- Müşteri yanıtı da (`src/runner/reply.py`) aynı biçimde daraltıldı; hüküm buna bağlı değil. Eski koşuların yanıtı kayıttan aynen gösterilir, yeniden yazılmaz; sayfa bunu yanıtın üstünde söyler.
- Videoda tablo başlığı eski: "Other things still work".
- **Neden cümleleri (dış denetim, 2. tur):** yazılım hatası ve yanlış ayar artık kesin neden gibi değil, ölçümle söyleniyor ("... so we treat this as ..."). Gerekçe yalnız kapı o kontrolleri yapıp geçtiyse yazılır; o zaman ölçüm listesinde yinelenmez (`src/runner/reply.py`, `_CAUSE_WHY`; `src/ui/view.py`, `VERDICTS`).

## 10. tur: açılış sayfası ve bakımcı taslağı (27-28 Aralık 2026)
- **Açılış kartları:** hükümden önce düz bir cümle var. B: "2 finished tasks still count towards the limit of 2. A workflow or setup matter, not a fault that an update removes." Hüküm aynı. Sayılar kayıttan gelir; panonun altındaki eski cümle kalktı, çünkü aynı şeyi söylüyordu.
- **"Where the agent helps":** çekici yanlış çarenin yanında, tablonun kanıt bulamadığı wmgo r2 kaydına bağlantı. Deneysiz modelin de bu vakayı çözdüğünü söyler. Canlı denemelerin kendi Mac'inde, sabit tabloyla olduğu yazar. `src/ui/opening.py`, `_handed_over` kaydı denetler; uymazsa hata verir.
- **Eski yanıt notu:** saklanan yanıt yeni değeri yazmıyorsa üstünde not çıkar; kayıt değişmez. Metne bakılır (`app.js`, `drawVerdict`). Tablo ve ajan kayıtlarında 3 (wmgo r1-r3), yerelde ayrıca `ui-20261226T121152Z-case-wmgo`.
- **"All cases" ön seçimi:** önce "playbook, then agent", o yoksa "playbook only" koşularının ilki seçilir; sonucuna bakılmaz. Beş bilinen vakada ikincisi geçerli. Sıra aynı, bütün koşular sonucuyla listede.
- **"Draft for the maintainers":** yanıt ve onayın altında, kapalı. Metni `src/runner/issue_draft.py` yazar; `server.py`, `_issue_draft` yalnız bitmiş ve hükmü olan koşuda çağırır. `issue.md` `build()` içini öneriyordu; sunucuya kondu, çünkü canlı koşuda `result.json` hükümden sonra yazılır. Durağan kopyada metin dışa aktarırken üretilir. Metin HTML olarak işlenmez; "Copy" tam metni kopyalar, olmazsa metni seçer ve Cmd+C der.
- **Testler (ÇALIŞTIRILDI, 28 Aralık):** `test_ui.py` 57, `test_ui_export.py` 54, sızıntı 19 geçti. Yerel sayfa ve durağan kopya penceresiz Chrome'da 1920 ve 375 pikselde denendi: kopyalanan metin birebir aynı (3353 karakter), kopyalama reddedilince metin seçiliyor, `<img>`/`<b>` yazı olarak kalıyor, taşma ve hata yok.
- **Görüntü:** `runs/ui/screens/round9_1920_opening.png`.
