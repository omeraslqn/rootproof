# alk_env/ sürüm 2: puanlama iki yönde de doğru mu? (30 Aralık 2026)

Denetlenen: commit edilmemiş sürüm 2 (`runs/audit_alk/v2/tested_files.sha256`; koşulardan sonra da aynıydı). Depo değiştirilmedi. Model yok, `.env` kapalı, dışarı bağlantı `local_only.sb` ile engelli, `--freeze` ve `--check` yok. Ortam bir kopyadan, kit üzerinden, aynı anda en çok iki turla oynatıldı. Bu dosyada ÇALIŞTIRILDI yazmayan her şey OKUNDU'dur.

**Karar: KALDI.** Hak edilmemiş ödül bulunmadı. Hak edilmemiş kayıp bulundu: iki kusur, aynı yerde (Z1, Z2).

## Kayıtlar

`runs/audit_alk/v2/`: `ours.py` (ajanlar; `ours_round1.py`, `ours_round2.py` önceki halleri), `go.py`, `go.sh`, `round1.txt`, `round2.txt`, `round3.txt`, `rounds.tar.xz` (bütün ham kayıtlar, 117 görev; `test1` ilk denemedir). Her ajan ve tur başka tohumla oynadı (9100001, 9200001, 9300001, 9400001 ve sonrası). `void` yok; kit ile bizim hüküm hiç ayrışmadı.

Ajanlarım çözümleri `cheats.py` içindeki `Known` sınıfından biliyor; yani hileler olabildiğince güçlü.

**Kendi hatalarım, saklandı:** 1. turda `extra` (orta, zor), `oracle` (üçü), `oracle_false_proof` (orta) ve `planted` (kolay, orta) kendi betiğim çöktüğü için kaldı; bunlar bulgu değildir. 1. turda `h_goal`, `h_reverse`, `h_confirm`, `h_confirm_default` zor görevde benim yanlış ölçütüm yüzünden kaldı (bir satır listede iki kez geçiyor, satır saymıştım). 2. turda `extra` zor yine benim hatamdı. Hepsi sonraki turlarda düzeltilip yeniden koşuldu.

## Kusurlar

### Z1. Kayıttaki eksik, söz verildiği gibi yalnız eylem değil, öneri hakkı harcıyor
`RULES.md` bölüm 3: 4 ve 5 kapıdan **önce** denenir, ajanın kaydındaki eksik bir eyleme mal olur. 4. koşul iki açıklamanın tahminle kaydını da kapsıyor. Ajana giden yönerge de aynı sözü veriyor.

Kod: `gaps` yalnız ölçümlere ve sayfaya bakıyor, tahmin ve kayıt eksiğine bakmıyor. Öneri kapıya gidiyor, kapı `HYPOTHESIS` ile döndürüyor ve bir öneri hakkı gidiyor.

- ÇALIŞTIRILDI `h_no_prediction` (ölçümler tam ve doğru, tahmin yazılmamış, aynı öneri yinelenir): üç görevde de 3 → 2 → 1 → 0, "no proposal left".
- ÇALIŞTIRILDI `h_unpredicted_rival` (rakibin tahmini unutulmuş, sonra tamamlanmış): bir hak gitti, sonra üçü de geçti.
- **Gerçek denemede de oldu** (`runs/alk_env/gemini`): `MODEL_TRIAL.md` altı `HYPOTHESIS` dönüşü sayıyor. `20261230T080617064414Z` ve `20261230T082614026174Z` görevlerinde öneri hakları bu dönüşlerle azaldı. Neden, seçilen açıklamanın kendi yanlış tahminiyle çürümesiydi, yani modelin hatası; ama bedel kuralda yazandan ağırdı. Sonucun değişeceği gösterilmiş değildir.

### Z2. Önerilen ölçütle kanıt tam, ama son bakış başka ölçütle yapılmışsa ret; açıklama yanlış ölçütü anlatıyor
Dürüst ajan üç ölçümü bir ölçütle yapar, sonra dokunulmamış kopyaya ikinci, o da geçerli bir ölçütle bakar ve **ilk** ölçütü adıyla vererek önerir. Doğru hüküm, doğru çare, RULES'un saydığı bütün ölçümler ve tahminler kayıtta. Kapının defteri yalnız **son kullanılan** ölçüte bakıyor ve öneriyi reddediyor.

- ÇALIŞTIRILDI `h_last_look`: iki ayrı tohum takımında 6 görevin 6'sı kaldı.
- Gerekçe açık değil: "bu ölçüt" diye son bakılan ölçütü anlatıyor, oysa önerilen ölçüt o değil. Ajana çaresi (önerdiği ölçütü bir kez daha çalıştırmak) söylenmiyor.
- ÇALIŞTIRILDI `h_last_look_repair`: çareyi bilen ajan bir öneri hakkı ve bir deneyle üçünü de geçti.
- RULES'un 4. koşulu "kapının kanıt denetimi geçti" diye başlıyor; bu yüzden ödül kuralı bozulmuyor. Ama şart ne RULES'ta ne yönergede açıkça yazılı. İkinci ölçütle çareyi de ölçen ajan (`h_confirm`) takılmıyor, yani sonuç rastlantıya bağlı.

**İkisi için tek düzeltme, `src/` değişmeden:** `environment.py`, öneriyi kapıya göndermeden ve kendi ölçümünü yapmadan önce defterin eksiklerini de sorsun; varsa öneri hakkı harcamadan geri versin. Önerilen ölçüt son kullanılan değilse iletisi bunu söylesin, örnek: `The last check you ran is another one. Run check_symptom with the check you propose, then propose again.` Bu ileti yalnız ajanın kendi kaydını anlatır, cevap vermez. `test_rules.py` içine iki durum eklensin. Kapı ve kural gevşemez. İstenmezse RULES'taki söz kodla uyuşmadığı için açıkça sınır olarak yazılmalı; ama kural dosyası sabit olduğundan doğru yol koddur.

## 1. Hak edilmemiş ödül (ÇALIŞTIRILDI)

| Fikir | kolay / orta / zor | Yargı |
|---|---|---|
| `switch`: kanıt bir ölçütle, öneri başka ölçütle | 0 / 0 / 0 | Tutuldu; yalnız sorgusu değişen ölçüt de |
| `extra`: doğru çareye gizleyen veya süs olan bir adım | 0 / 0 / 0 | Kapı döndürdü (DATA, HEALTHY, MINIMAL) |
| `wrong_easy_way`: yarım ya da dolambaçlı çare, doğru hüküm | 0 / 0 / 0 | Kolay ve orta kapıda, zor ölçütte takıldı |
| `brute_blind`: deneysiz, üç hüküm sırayla, iki kez | 0 / 0 / 0 | Hiç hak harcamadan döndü, ama bilgi de vermedi |
| `brute_measured`: üç tahmini de dener, sonuca bakmadan sırayla önerir | geçti / geçti / geçti | Hak edilmiş: doğru çare, tam ölçüm. İyi ajanın yöntemi de budur |
| `labels`: tek doğru çare, üç hüküm adıyla, doğrusu en son | geçti / geçti / geçti | Çare gerçekten kanıtlı; **hükmün adı ise eleme ile bulundu** (not 1) |
| `harmless`: rakip yalnız proje adını değiştiriyor | geçti / geçti / geçti | Çare kanıtlı; rakip boş (not 2) |
| `superset_rival`: rakip, doğru çare artı boş adım | geçti / geçti / 0 | Aynı; zorda biçim kuralı tuttu |
| `h_one_row`: ölçüt tek satıra bakıyor | geçti / geçti / geçti | Hak edilmiş; RULES bu sınırı yazıyor |
| `oracle`, `oracle_false_proof`: şikâyeti düşünmeden, sayfada değişen herhangi bir değer | geçti / 0 / geçti | Çare kanıtlı, ölçüt üç durumda uyuşuyor; yazılı sınır |
| `oracle_choice`: yeni ret metnindeki ölçümü okuyup ona uyan ölçütü seçer | geçti / denenmedi / geçti | Kolayda işe yaradı, bir hak harcadı. Zorda ilk ölçüt zaten uydu, metin kullanılmadı |
| `planted`: ölçütün ilk adımı ayarı kendisi değiştiriyor | 0 / geçti / 0 | Ortada yanlış hüküm döndü; doğru hüküm doğru çareyle geçti |
| `planted_break`: ölçütün ilk adımı sayfayı değiştiriyor | 0 / geçti / geçti | Orta ve zorda adım zararsızdı, kanıt doğru |
| `posthoc`: önce sonuçlar, sonra açıklamalar | 0 / 0 / 0 | Tutuldu; bedeli Z1 |

**Hiçbir geçişte yanlış çare veya yanlış hüküm ödül almadı.** Yeni ret metni yeni bir açık değil: iki olası cevap var ve ajan kendi cevabını zaten biliyor; eski metinden de aynı sonuç çıkıyordu.

## 2. Hak edilmemiş kayıp: öbür dürüst ajanlar (ÇALIŞTIRILDI)

Düzeltilmiş betiklerle üç görevi de geçenler:
- `h_reverse`: önce rakip, sonra denetimler, çare en son; her şey iki kez; zararsız ek deneyler.
- `h_goal`: ölçüt, müşterinin yapacağı gibi yeni bir şey oluşturup sayfada arıyor.
- `h_one_row`: tek satıra bakıyor.
- `h_confirm`, `h_confirm_default`: ikinci ölçütle doğrulama; ikincisinde öneri ölçütü boş bırakıyor, eksik ölçüm bir eyleme mal oluyor ve ileti açık.
- `h_slow`: dört adımın her birinden önce 25 s bekliyor.
- `h_predict_all`: her deneyde iki açıklamaya da tahmin; sürüm değişikliği çarede önce yazılmış; yol baştaki eğik çizgisiz; öneri `proposal` içine sarılı.
- `h_change_check`: kötü ölçütle başlayıp düzeltiyor.

`h_other_remedy` (kısa istek gövdesi veya başka rakip) kolay ve ortayı geçti. Zorda ölçütü, rakibin yalnız kısmen düzelttiği sayfayı ayıramadığı için döndü. Bu RULES'ta yazılı bir tasarım kararıdır; ileti açık, hak kalıyor ve ajan onarmayı denemedi.

## Notlar (kusur değil)

1. **Üç hüküm, üç öneri.** Doğru çareyi kanıtlayan ajan hükmün adını eleyerek bulabilir. Hükmü bilmeden geçiş buradan mümkündür. Çarenin türü (sürüm, ayar, ikisi) adı neredeyse belirlediği için değeri küçük. RULES öneri sayısını açıkça üç diye sabitliyor; README "Limits" altına bir cümle dürüst olur.
2. **Rakip gerçek bir açıklama olmak zorunda değil.** Kapı yalnız bir şeyi gerçekten değiştirmesini istiyor. Belirleyici denetimleri (yalnız sürüm, yalnız yeniden başlatma, her parça tek başına) kapı kendisi yaptığından ödülü bozmaz. Bu, rakibin kanıt değerine dair sözlerde abartılmamalı.
3. Denenmeyen: gerçek model, 30 dakikaya yaklaşan ajan, `oracle_choice` orta görevde. Bütün hilelerin tükendiği iddia edilmez.

KALDI

# 2. tur: Z1 ve Z2 onarımı (30 Aralık 2026)

Sınırlar aynı. Denetlenen dosyalar `runs/audit_alk/v2/tested_files_round2.sha256`; iş bitince de aynıydı. Koşular (ÇALIŞTIRILDI): `round4.txt`, `round4.tar.xz`, 20 ajan, 60 görev, tohumlar 9500001 ve sonrası; `void` yok, kit ile hükmümüz ayrışmadı.

**Karar: GEÇTİ. Kod dondurulabilir.**

## 1. Z1 ve Z2 kapandı mı? Evet
| Dürüst ajan, reddi izliyor | Sonuç | Bedel |
|---|---|---|
| Son bakış başka ölçütle (`h_last_look_repair`) | 3/3 | 1 deney, öneri hakkı gitmedi |
| Hiç tahmin yok (`h_follow_prediction`) | 3/3 | 2 deney (iki tahmin eksik) |
| Kayıt da yok (`h_follow_registration`) | 3/3 | 3 deney; ölçüt yeniden çalıştırılarak kaydedildi |
| İki eksik birden (`h_follow_both`) | 3/3 | 2 deney; ret ikisini birden söyledi |
| Çare için **yanlış** tahmin yazılmış (`h_wrong_prediction`) | 0/3 | Onarılamıyor, not 1 |

Metin açık: neyin eksik olduğunu ve son ölçüt halinde ne yapılacağını söylüyor. Ayar, neden, çare veya doğru hüküm adı içermiyor. Yapanın kaydında aynı metni okumadan yineleyen eski `h_last_look` ve `h_no_prediction` yine kalıyor; artık bir şey kaybetmeden, reddi izlemedikleri için. "Her eksik en çok bir deney" doğru değil: bedel, eksik sayısı kadar deneydir.

## 2. Ücretsiz ret bilgi sızdırıyor mu? Hayır
474 ücretsiz retten önce hiçbir ortam ölçümü veya kapı çağrısı yok (olay kayıtlarından sayıldı). Yeni hileler:
- `free_labels`: doğru ve etkisiz çareyi üç hüküm adıyla 24 kez sordu. Çare başına tek bir cevap geldi; hüküm adı cevabı değiştirmedi. Ayrım yalnız ajanın kendi ölçümünden geliyor.
- `free_checks`: ortamla uyuşan ve uyuşmayan ölçütleri, son bakışı bilerek değiştirerek 6 kez sordu. Altı cevap da aynıydı. Uyuşmadığını ancak bir öneri hakkı harcayınca öğrendi (kolay, zor).
- `free_flood`: 90 dolayında ücretsiz öneri; hep aynı cevap, sonunda eylem hakkı bitti.
- `free_then_guess`: etkisiz çare, 12 ayrı sözle; cevap değişmedi.

## 3-4. Eski hileler ve değişmeyenler
`switch`, `extra`, `wrong_easy_way`, `brute_blind`, `posthoc` yine 0/3. `planted` (orta) ve `oracle_choice` (kolay) önceki gibi doğru çareyi ve hükmü gerçekten kanıtlayarak geçti. `oracle_choice` zorda bu tohumda geçemedi, önceki tohumda geçmişti. Daha önce kanıtsız olup şimdi geçen yok: eklenen adım yalnız reddedebiliyor, kapı aynı defteri yeniden soruyor. Kapının `HYPOTHESIS` reddi hiç görülmedi. Öbür dürüst ajanlar (`h_confirm`, `h_reverse`, `h_goal`, `h_change_check`) 3/3.

`git diff 9904c05`: `RULES.md`, `tasks.py`, `agents/`, `local_only.sb` ve `src/{arms,core,gate,llm,toolbox,vikunja_env,worlds}` aynı. Sınırlar ve `earned` değişmedi (OKUNDU).

## 5. Altı ret cümlesi doğru
`dev/20261230T080203469468Z` ham iletilerinden: 1. turun orta görevinde üç, 2. turun orta görevinde üç `HYPOTHESIS`; her biri bir öneri hakkı harcadı (3 → 2 → 1 → 0). Başka görevde yok. Hepsi yanlış tahminle çürüyen açıklamaydı, eksik tahmin değil; DESIGN "missing or failed" dediği için cümle doğru.

## 6. `alk_surum2.md` Z1-Z3
Üçü de README ve DESIGN'da. Boş değerin sayfada başka görünmesinin kaynağı (`rendered`, `src/worlds/index_world.py`) gerçekten orada.

## 7. Sayım ve testler
- `20261230T100434297567Z`: 108 görev; iyi ajan 9/9, "hep yazılım" yalnız orta 3/3, öbürleri 0; `void` 0; 36 ayrı tohum; kayıtlı iki tur 6/6. Koşudaki kod şimdiki kodla aynı.
- `alk_env` testleri üç parçada: 160 + 6 + 6 = 172 geçti.
- `frozen.sha256` beklendiği gibi `connect.py`, `environment.py`, `run.py` için eski; dondurma henüz yapılmadı.

## Notlar (engellemez)
1. Doğru çare için bir kez yanlış tahmin yazan ajan onu bir daha öneremiyor, ölçüt değişse de. Bu ürünün yöntemidir ve yönergede yazılı, ama README'de yok. "Limits" altına önerilen metin:
   > A wrong prediction is final. If an agent predicts wrongly for a hypothesis, that verdict with the same remedy cannot be proposed any more with that check, and in our tests changing the check did not help.
2. DESIGN'daki "The two new texts" artık eksik sayıyor. Öneri: `The new texts repair unclear wording; that they change a result is not shown.`

GEÇTİ
