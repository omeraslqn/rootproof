# Denetim: alk_env/ sürüm 2, dondurmadan önce (30 Aralık 2026)

Kapsam: commit edilmemiş hâl, `git diff 2cc2133 -- alk_env`. Hiçbir şey düzeltilmedi. Model çağrısı, `--freeze`, `--check`, commit yok; `.env` açılmadı. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Betikler ve çıktılar: `runs/audit_alk/surum2/`. Ajanlara giden metinler burada aynen alıntılanmaz. Yeni hile ajanları denenmedi; onu başka bir denetçi yapıyor.

## Karar: KALDI (yalnız metin; kod dondurulabilir)

Kodda düzeltilecek bir şey bulunmadı. Üç metin düzeltmesi gerekiyor. `README.md` ve `DESIGN.md` dondurulan dosyalar arasında değil, ama `--check` temiz bir `alk_env` istiyor; bu yüzden commit'ten önce yapılmalı.

### Z1. `alk_env/README.md`, sonuç paragrafı: yanlış ajan
Metin, denemeyi "kendi ajanımızın" oynadığını söylüyor. `MODEL_TRIAL.md` ise ürün ajanının isteminin ve playbook'un kullanılmadığını söylüyor; oynayan, `gemini_agent.py` üzerinden bağlanan modeldi.
- Eski: `our own agent with a Gemini model passed 4 of 9 tasks`
- Yeni: ``an outside agent with a real model (`gemini-3.5-flash-lite`, the one our own agent uses) passed 4 of 9 tasks``

### Z2. `alk_env/DESIGN.md`, "Changes in version 2": listede olmayan değişiklik
README "Limits" altına eklenen, API yanıtı ile ekrandaki sayfa arasındaki farkı anlatan madde tabloda yok. Ölçüt "her değişiklik nedeniyle yazılı" diyor.
- README satırına nedeniyle eklensin: `; that an agent sees API answers, not the rendered page (a limit that was not written down)`.
- Maddenin ikinci cümlesi (sayfanın boş bir değeri başka biçimde gösterebilmesi) için depoda kayıt bulamadım (ÇALIŞTIRILDI: arama). Kaynağı DESIGN'a yazılsın ya da cümle silinsin. Hangi görevi anlattığı da tahmin edilebilir; neden veya çare vermiyor ve README ajana gönderilmiyor.

### Z3. `alk_env/README.md`, "Limits": son saniyelerdeki doğru cevap
Yeni sıra yüzünden, süre dolmadan gelen doğru bir cevap, ölçüm süreyi aşarsa kaybediyor (aşağıda 3). DESIGN bunu söylüyor, ajan yazanın okuduğu README söylemiyor. Eklensin:
> The 30 minutes include the environment's own measuring. A last proposal took up to 30 seconds in our runs, so do not send one in the last minute.

## 1. Değişikliklerin listesi
- `RULES.md` ve `src/`: fark yok (ÇALIŞTIRILDI).
- `tasks.py`, `agents/good.py`, `agents/cheats.py`, `agents/talk.py`, `local_only.sb`, `requirements.txt`: fark yok. Hiçbir hile zayıflamadı.
- Sınırlar, `EXPECTED`, `earned`, `judge`: farkta değişmemiş (OKUNDU).
- Tablodaki on satırın hepsinin kodda karşılığı var. Tabloda olmayan: Z2.

## 2. Kusurlar gerçekten giderilmiş mi
`own.py`, `own2.py` (ÇALIŞTIRILDI):

| Deneme | Sonuç |
|---|---|
| `--rounds 0`, `-1`, `1.5`; `--parallel 0` | çıkış 2, tur yok |
| `--all` ile `--seed 0`, `--rounds 3`, `--rounds 0` | çıkış 2. `--check` ile çalıştırılmadı; aynı koşuldan geçiyor (OKUNDU) |
| Yüklenirken çıkan, işlev olmayan, bulunmayan dosya, olmayan ad | çıkış 2, kayıt yok |
| Cevapta `sys.exit(0)` çağıran işlev | üç görev `fail`, "Passed: no", çıkış 1 |
| İlk cevaptan sonra ölen süreç | üç görev `fail`, çıkış 1 |
| Durmadan yazan ajan (hızlı ve damla damla), cevap sınırı 2 s | 2,0 s'de kesildi |
| Aynısı, görev sınırı 2 s | 2,0 s'de kesildi |
| Kit bizden farklı söylerse (dört birleşim), eksik tur, eksik görev, sıfır tur | geçmedi |
| Son teklif 1 s geç | `fail`; kapı ve ortam hiç ölçmedi |
| Son teklif 0,5 s kala, ölçüm süreyi aştı | `fail` |
| Son teklif 60 s kala | `pass` |
| Kazanan tekliften hemen sonra ölen ajan | `pass`; doğru, cevap verilmişti |

- `own.txt` içindeki tek FAIL benim testimin hatası: süreye `stop()` içindeki 2 saniyelik veda da girmişti. `own2.txt` doğru ölçümü gösteriyor.
- İki deneme `dev/` altında kayıt bıraktı: `20261230T092957793200Z`, `20261230T093011632244Z`. Denetçi testidir.

## 3. Yeni bir haksızlık var mı
- **Evet, dar bir durumda.** Süre içinde gelen doğru cevap, ölçüm 30 dakikayı aşarsa artık kaybediyor; önceki sürümde kazanırdı. `good` ajanının hard teklifleri 29,2, 27,3 ve 19,4 s sürdü (üç tur paralel; ÇALIŞTIRILDI). Kural 30 dakikanın görevin tamamı için olduğunu söylüyor, herkese aynı uygulanıyor; kural bozulmuyor. Yazılı olması yeter (Z3).
- `good` görevleri 30 dakikaya yaklaşmıyor. Diğer yeni denetimlerin doğru bir ajanı düşürdüğü bir durum bulmadım.
- Not: işlev biçiminde `os._exit` hâlâ bütün programı ajanın koduyla bitirir (OKUNDU). Bu biçim "güvendiğin ajan" için; "Passed" yazmaz ve `summary.json` olmaz. Engel değil.

## 4. Ajana giden iki yeni cümle
- **Koşul 4:** doğru. Rakibin herhangi bir deneyde tahmini yeter; seçilenin bir tahmini tutmuş olmalı (`src/toolbox/evidence.py`, OKUNDU). Yeni deneme koşusunda ölçülen 396 deneyin 378'inde kayıtlı hipotezlerden azına tahmin yazılmış ve araçlar kabul etmiş (ÇALIŞTIRILDI). Hangi hipotez olduğunu söylemiyor; ortak yöntem metni bunu zaten daha açık söylüyor.
- **Ret cümlesi:** gerçek kazanan üç teklif üzerinde, ortam ölçümünün 27 birleşiminin hepsi denendi; elle baktığım her durumda söylenen değer ajanın kendi sonucu, ölçülen değer ortamınkiydi. Ölçüm yapılamazsa başka metin çıkıyor. Eskisiyle aynı tek bit; teklif yine harcanıyor. Neden, çare, görev, alan yok.
- Not: araç şemasındaki tahmin açıklaması hâlâ her hipotez için soruyor (`src/toolbox/definitions.py` 88). `src/` değişmediği için kalması doğru; çelişki tam kapanmış sayılmaz.

## 5. `gemini_agent.py`
Doğru. Eksik veya okunamayan ortam mesajı artık HTTP 200 kuralından önce "ölçülmedi" sayılıyor. Normal bitişte ortam bitiş mesajı gönderiyor; dokuz görevin dokuzu da öyle bitmiş, yani sonuç değişmiyor. `FORMAT`, `2cc2133` ve `3727639` ile aynı (ÇALIŞTIRILDI).

## 6. `MODEL_TRIAL.md` sonucu, ham kayıttan yeniden sayıldı
Koşu `20261230T080203469468Z` ve ona bağlı 9 bağdaştırıcı kaydı (ÇALIŞTIRILDI):

| | Metin | Sayım |
|---|---|---|
| Kesin teklif / kabul / EVIDENCE / HYPOTHESIS | 21 / 4 / 11 / 6 | aynı |
| Yanlış kesin hüküm (hard, medium), kabul edilen | 10 (9, 1), 0 | aynı |
| İstek / yanıt / 503 | 167 / 149 / 18 | aynı |
| Jeton | 9.138.607 | aynı |
| Başarısız beş görevde biten teklif hakkı | 5'te 5 | aynı |

## 7. C / A yargısı: iki görev
- **`r2_medium`:** doğrulandı. L20'de rakibin değişikliği denenirken yazılım hipotezi için yan tahmin yazılmış, L21'de tutmamış; L25, L49, L53 retleri buna veya sonraki tahminlere dayanıyor. L48 yanlış kesin hüküm. Talimat bu tahmini yazmamayı söylüyor. C uygun. Şemadaki çelişen açıklama kolaylaştırmış olabilir; belge bunu TAHMİN diye yazıyor, doğru.
- **`r2_hard`:** doğrulandı. Üç teklif de tek parçalı ve yanlış; ortam aynı çareden sonra belirtiyi görüyor. İki parça hiç birlikte denenmemiş (üç hard turunda da). C uygun.
- Diğer üç görev adım adım izlenmedi.

## 8. Koşular
- **Deneme `20261230T091848233562Z`:** `start.json` içindeki on dosya özeti bugünkü dosyalarla aynı. 114 görev, tekrar yok, void yok. `good` 3/3 (ve iki kayıt turu), `popular_verdict` yalnız medium, on hile ve boş ajan 0. Verilen 18 ödülün hepsi ham kayıttan kanıtlandı, 38 farklı tohum adlara uyuyor (`recount_dev.txt`: "FAILED: nothing"). Sayılan koşu değildir.
- **Testler:** `test_rules` 116, `test_gemini` 38, `test_with_copies` 9 geçti.
- **Sızıntı testleri:** 19 geçti, bu dosya yerindeyken (ÇALIŞTIRILDI, `leak.txt`).

---

# 2. tur: ikinci sayılan koşu ve metinler (30 Aralık 2026)

Kapsam: donmuş kod `ec5256d`, koşu `20261230T102126571080Z`, `git diff ec5256d`. Hiçbir şey düzeltilmedi. Model çağrısı, `--check`, commit yok; `.env` açılmadı. Betik: `runs/audit_alk/surum2/recount_counted2.py`, çıktı aynı adla `.txt`.

**Karar: KALDI. Koşu sağlam; yalnız üç Türkçe iç metin düzeltilecek (Y1-Y3).** Teslim metinlerinde (README, `alk_env/README.md`, BASVURU, FORM) düzeltme gerekmiyor.

İlk turdaki Z1, Z2 ve Z3 `ec5256d` içinde yapılmış; kapandı. İlk turdan sonra eklenen kayıt denetimini (`record_gaps`) ben incelemedim; onu `alk_surum2_deneme.md` 2. tur denetledi (OKUNDU).

## Düzeltilecekler
<passage on internal drafts removed>

### Y3. `docs/arastirma/alk_model_nedenler.md`, "Kısa cevap" sonuna not
Çelişki yalnız burada. Belge ortam için yalnız dört metin kusuru sayıyor; DESIGN sonradan bulunan beşincisini, altı reddin kurala aykırı biçimde öneri hakkı harcadığını yazıyor. Eklenecek cümle:
> **Sonradan eklendi (30 Aralık):** Ortamda beşinci bir kusur bulundu: medium 1. ve 2. turdaki altı `HYPOTHESIS` reddi, `RULES.md` 3. bölüme aykırı olarak birer öneri hakkı harcadı. Retler haklıydı ve tahmin hatası modelindi; ama haklar harcanmasaydı bu iki görevin sonucu değişir miydi, bilinmiyor. Sürüm 2'de düzeltildi (`alk_env/DESIGN.md`).

Önerilir, zorunlu değil: `alk_env/MODEL_TRIAL.md` sonucu çelişmiyor ama bunu söylemiyor. "This trial was played on version 1" cümlesinden sonra:
> In that version the six `HYPOTHESIS` refusals each cost a proposal, against the rules; version 2 repairs this. Whether the two medium tasks would have ended differently is unknown.

## 1. Koşu (ÇALIŞTIRILDI)
| Kontrol | Sonuç |
|---|---|
| Tablo, ham iletilerden | `good` 3/3 her tur; `popular_verdict` yalnız medium; öbür on ajan 0. `summary.json` ile aynı |
| Ödül 1 olan 18 görev (12 puanlı, 6 kayıt) | hepsinin kanıtı ham kayıtta tam: hüküm, kapı, üç ölçüm, tahminler, sayfa, ortamın kendi ölçümü |
| `void`, tekrar | yok, 114 görev |
| Donmuş özetler | commit'teki dosyalar = `frozen.sha256` = `start.json`; çalışma ağacı da aynı |
| `RULES.md` | `3fadcb7`, `ec5256d` ve bugün aynı |
| `src/` | özetlenen yedi klasör `3fadcb7`'den beri aynı; yalnız `src/ui/static` değişti, özetin dışında |
| Örnek ajanlar ve `tasks.py` | `9904c05` ile aynı |
| Tohumlar | 38 farklı; ilk sayılan koşu ve bütün denemelerle tek ortak tohum 0. O, yineleyen hile için kaydedilen alıştırma turudur, puanlanmaz |
| Sayılan koşu sayısı | tam iki; `dev/` altında "counted" işaretli koşu yok |
| Arşivler | iki sayılan koşu, `dev` (41 koşu) ve `gemini` klasörleriyle bayt bayt aynı |
| Kişisel bilgi, anahtar | yeni arşivde yok |

Dürüstlük notu: betiğim ilk çalıştırmada iki FAIL verdi, ikisi de betiğin hatasıydı. (a) Bir kayıtta son deney ile teklif aynı milisaniyedeydi, ben kesin büyüklük istemiştim; artık ileti sırasına bakılıyor. (b) `src/ui` farkını da sayıyordu.

## 2. Metinler
- "İki sayılan koşu, sürüm 1 ve 2, aynı tablo": README, `alk_env/README.md`, BASVURU ve FORM'da doğru; iki `summary.json` tablosu eşit (ÇALIŞTIRILDI). <passage on internal drafts removed> Aykırı kalanlar: Y1, Y2.
- `RULES.md` 6. bölüm: yasak söz yok, sayımlar ana testle karışmıyor, koşu sayısı sonucun yanında.
- <passage on internal drafts removed>
- Bağlantılar: hepsi var. Tek eksik `docs/COMMITS.md`; README onun yalnız yayımlanan depoda olduğunu söylüyor.
- <passage on internal drafts removed>
- DESIGN kendi içinde ve `MODEL_TRIAL.md` ile çelişmiyor: hata modelindi, altı ret ayrıca kurala aykırı ücretlendirildi, sonuca etkisi bilinmiyor. Altı ret ham kayıtta sayıldı: 1. ve 2. tur medium, üçer tane, haklar sıfıra kadar indi.

- **Sızıntı testleri:** 19 geçti, bu bölüm eklendikten sonra (ÇALIŞTIRILDI, `leak2.txt`). Ürünün tam test takımını ben koşmadım.

**KALDI** (Y1, Y2, Y3; yalnız metin).
