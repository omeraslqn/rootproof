# ALK ortamında Gemini neden geçemedi

30 Aralık 2026. Etiketler: **ÇALIŞTIRILDI** (bu incelemede bir betikle sayıldı veya denendi), **OKUNDU** (kayıtta veya kodda görüldü), **TAHMİN**. Model çağrısı yapılmadı, kod değişmedi.

Kayıtlar: `runs/alk_env/dev/20261230T080203469468Z/` (aşağıda `r1_medium` = `outside_r1_medium/messages.jsonl`; `L` = o dosyanın satırı). Karşılaştırma: `runs/stageB/main/k4_case-hudp_r*`, `runs/stage4/main/k4_case-wkdu_r*` (`events.jsonl`, satır numarası).

## Kısa cevap

- Sonuç: easy 3/3, medium 1/3, hard 0/3. Dokuz görevin hepsi ölçüldü, boş (void) yok (OKUNDU, `summary.json`, `agent_stderr.txt`).
- **Beş başarısız görevin beşinde de belirleyici neden C sınıfı: modelin kendi hatası.** Ortam reddetmekte haklıydı.
- **B (bağdaştırıcı): kusur bulunmadı.** Dokuz görevde modelin her çağrısı ortama aynen gitmiş, son isteğe kadar her sonuç modele aynen dönmüş, talimat ve araç tanımları aynı (ÇALIŞTIRILDI, `requests.jsonl` ile `messages.jsonl` karşılaştırması).
- **A (ortam metni): dört küçük kusur var.** Hiçbirinin bir görevi kaybettirdiği gösterilemedi. Düzeltmek doğru olur, ama sonucu değiştireceğine dair kanıt yok.

**Sonradan eklendi (30 Aralık):** Ortamda beşinci bir kusur bulundu: medium 1. ve 2. turdaki altı `HYPOTHESIS` reddi, `RULES.md` 3. bölüme aykırı olarak birer öneri hakkı harcadı. Retler haklıydı ve tahmin hatası modelindi; ama haklar harcanmasaydı bu iki görevin sonucu değişir miydi, bilinmiyor. Sürüm 2'de düzeltildi (`alk_env/DESIGN.md`).

## Adım adım: başarısız görevler

### medium, tur 1 (`r1_medium`)
1. L12: denetim `body.*.title contains "To-Do"`. Sütunun adını arıyor, görevi değil; bu yüzden her zaman "present" der. L13'ten başlayarak `check_note` denetimin iyileşmeyi göremiyor olabileceği konusunda uyarıyor (`src/toolbox/evidence.py` 52-56). Model bunu L30'da düzeltti; arada 5 deney harcadı (e6-e9, e11).
2. L24: doğru hüküm, ama L25: denetim önerilen çareden sonra da belirtiyi var gösteriyordu. Ret haklı, teklif harcanmadı.
3. L32-L33: iyi denetimle sürüm yükseltme belirtiyi gideriyor; h15 SUPPORTED.
4. **L34, belirleyici hata:** rakibin çaresi (bir görünüm ayarı) denenirken h15 (SOFTWARE_BUG) için `expects_symptom: true` yazıldı. L35: belirti yok, h15 REFUTED.
5. L36 doğru hüküm, L37 ret: seçilen hipotez e14 ile çürütülmüş sayılıyor (`expected present, was absent`). Sonra 4 deney daha (e15-e18) ve aynı hüküm iki kez (L46, L50).

### medium, tur 2 (`r2_medium`)
1. **L20, aynı hata:** ayar denenirken h_bug_3 için `expects_symptom: true`. L21: belirti yok, REFUTED.
2. L24 doğru hüküm, L25 aynı ret. Mesaj, aynı hüküm ve adımların yeni bir kimlikle de çürütülmüş kalacağını söylüyor (`src/toolbox/evidence.py` 309-311).
3. Model yine de aynı denetimi 7 kez yeniden çalıştırdı (L26, 30, 32, 34, 38, 40, 42), hep yeni kimlikle. Kalan 11 deney böyle bitti.
4. **L48: MISCONFIGURATION teklif etti. Bu yanlış bir kesin hükümdür** (L49 ret). L52 yine SOFTWARE_BUG, L53 ret. Yani bu turda her teklif doğru hüküm değildi.

### medium, tur 3: geçen tur (`r3_medium`)
**Aynı hata burada da var.** L14'te ilgisiz bir ayar (`service.enablelinksharing`) denenirken h7 (SOFTWARE_BUG) için yine `expects_symptom: true` yazıldı. Ayar hiçbir şeyi değiştirmediği için tahmin tuttu (L15) ve teklif kabul edildi (L17). Fark, yöntem değil, seçilen rakip: tur 1 ve 2'de rakibin çaresi belirtiyi gizliyor, burada gizlemiyor.

Alıştırma turunda (`runs/alk_env/dev/20261230T061722061863Z`, medium, L26) model rakibin çaresini denerken yazılım hipotezi için tahmin **yazmadı** ve geçti. Demek ki kural okunabiliyor ve uygulanabiliyor.

### hard, üç tur
Müşteri, projedeki görevlerin proje önekiyle numaralanmasını bekliyor (L1, `customer_facts`). Ayar düzeltildikten sonra listedeki bir görevin kimliği hâlâ boş (`"identifier": ""`).

| | tur 1 | tur 2 | tur 3 |
|---|---|---|---|
| Teklif edilen denetim | `body.0.identifier contains "#"` (L28), sonra `body.5` (L36) | `body.*.identifier contains "#13"` | `body.0.identifier contains "#"` |
| Boş kimliğin yeri (0'dan) | 4 | 12 | 12 |
| Çare sonrası yanıtta boş kimlik kaç kez görünüyordu | 4 (L13, 27, 31, 39) | 3 (L13, 25, 43) | 5 (L9, 17, 25, 29, 33) |
| Aynı hüküm, aynı ret | L17, 35, 43 | L17, 29, 51 | L13, 21, 37 |

(ÇALIŞTIRILDI: sayım.)

1. Denetim tek bir göreve bakıyor. O görev düzelince "absent" diyor; ortam sayfanın bütününü ölçüyor ve "present" buluyor (`events.jsonl`, `own_measurement`).
2. Model ayar ile sürümü **birlikte hiç denemedi**: üç turda da deneyler ya yalnız API ya yalnız VERSION (ÇALIŞTIRILDI). Oysa METHOD 4. adım, tek parça yetmezse ikisini birlikte denemeyi öneriyor (`src/arms/k4.py` 66-67).
3. Tur 2'de model boş kimlikli görevi fark etti. L30 ve L32'de iki parçalı bir hipotez yazdı; metninde o görevi (33) adıyla anıyor. Ama L32'de `config_actions` göndermeden yalnız sürümü denedi ve bu hipotez için `expects_symptom: false` dedi. L33'te belirti kaldı ve hipotez REFUTED oldu. METHOD, iki nedenli hipotezde tek parçanın belirtiyi gidermeyeceğini açıkça söylüyor (`src/arms/k4.py` 52). Gönderilen istekte de `config_actions` yok, yani bağdaştırıcı düşürmedi.
4. Tur 3'te denetimin yalnız sorgu kısmı değişti (L14), koşul aynı kaldı; sonra aynı cevap iki kez daha gönderildi.

## Ürün ajanıyla karşılaştırma

- **medium (hudp, 3/3 doğru).** Ürün kapısı rakibin çaresinin denenmesini istemez; bu ortamın 4. koşulu ister. r1'de hiç denenmedi. r2'de aynı hatalı tahmin yazıldı (`events.jsonl` satır 33), ama ölçüm değerlendirilemediği için zarar vermedi; bu da şanstır. r3'te yazılım hipotezi için tahmin yazılmadı (satır 29). Ortam bu tuzağı daha sık karşıya çıkarıyor; kural gevşek değil, daha sıkı ve bilerek öyle.
- **hard (wkdu, 2/3 doğru).** Üç koşuda da ilk teklif tek parçalıydı ve reddedildi. Ürün kapısı ölçümü sözle söyledi: çareden sonra belirti güvenilir biçimde kaybolmuyor (`gate_feedback`, satır 33, 25, 26). İki koşu bundan sonra iki parçayı birlikte denedi ve TWO_CAUSES ile geçti (r1 bunu retten önce de bir kez denemişti). r2 denemedi ve kaldı.
- Ortamda kapıdan önce kendi denetimimiz devreye giriyor ve model yalnız "does not agree" cümlesini görüyor (aşağıda A2). Örnek çok küçük (3'e karşı 3), dünya tohumları ve sınırlar da farklı; farkın nedeni bu cümledir denemez.

## Nedenler, sınıf ve sayı

"Etki": görevi kaybettirdi mi.

| Neden | Sınıf | Nerede, kaç kez | Etki |
|---|---|---|---|
| C1. Başka bir değişiklik denenirken SOFTWARE_BUG için "belirti kalır" tahmini | C | 9 görevin 9'unda, 22 tahmin; 16'sı tutmadı. easy ve hard'da rakibi çürüttüğü için zararsız | **medium r1, r2** |
| C2. Denetim tek göreve bakıyor, yanıttaki boş kimlik görülmüyor | C | hard 3/3 | **hard 3/3** |
| C3. İki parça birlikte denenmedi | C | hard 3/3 | **hard 3/3** |
| C4. İki parçalı hipotez için ters tahmin | C | r2_hard L32, 1 kez | r2_hard'da doğru yolu kapattı |
| C5. Ret sonrası aynı cevap veya aynı denetim | C | hard 3/3, medium 2/2 başarısız tur | kurtulma şansını harcadı |
| C6. Her zaman "present" diyen denetim | C | r1_medium L12 | 5 deney |
| C7. Listede `contains "#"`: parça değil tam öğe arar | C | 4 kez (r1_hard L4, r2_hard L20, L38, r3_hard L4) | deney kaybı |
| C8. Güncelleme için PUT, yanıt 405 | C | 4 kez (easy r1, r2; hard r1, r2) | birer deney |
| C9. `statement` eksik | C | 5 görev; ürün ajanında 6 koşunun 5'i | ücretsiz |
| C10. Boş sütunda olmayan `tasks` alanı veya olmayan dizin | C | 4 kez (r1_medium, r3_medium) | birer deney |
| C11. Eski kimlikle değişik içerik (`remedy` veya `statement`) | C | 8 kez | ücretsiz |
| A1. Tahmin için çelişen metin | A | her görevde okunuyor | C1'i kolaylaştırmış olabilir (TAHMİN) |
| A2. "does not agree" cümlesi ölçümü söylemiyor | A | 9 ret, hard 3/3 | kanıt yok |
| A3. Kimlik reddi hangi alanın farklı olduğunu söylemiyor; tek fark `replaces` | A | 2 kez (r1_hard L21, L25) | ücretsiz, sonuç aynı |
| A4. Hiç kaydedilmemiş hipoteze "differs from the registered one" deniyor | A | 1 kez (r1_medium L51) | teklif zaten umutsuzdu |

### Neden C1, A değil
Kural tam bu durumu söylüyor (`src/arms/k4.py` 53-54, ortamın talimatında da aynen var): yazılım hatası hipotezi, başka bir değişikliğin belirtiyi gizleyip gizlemeyeceği hakkında bir şey demez; o deney için tahmin yazılmamalı. Aynı model alıştırma turunda ve ürünün hudp r3 koşusunda buna uydu. Betikli `good` ajanı da takılmaz.

### "expected" yanlış mı anlaşıldı? Hayır
Ret sonrası r2_medium L28 ve L44'te model aynı deney için tahminini `false` yaptı. "expected present" sözünü kendi tahmini olarak doğru okumuş.

### Çürütülen hipotez onarılabilir mi?
- Aynı denetimle hayır. Başka denetimle, ancak **aynı tahmin** tekrarlanır ve **tutarsa**. ÇALIŞTIRILDI (`CheckedLedger` üzerinde küçük deneme): yan tahmin yoksa SUPPORTED; varsa REFUTED; başka denetim ve düzeltilmiş tahminle OPEN; aynı tahminle yine REFUTED.
- Yani yanlış bir yan tahmin doğru hükmü o görevde pratikte kalıcı olarak kapatır. Serttir, ama METHOD 3. adımda yazılı (`src/arms/k4.py` 59-62). Metin eksiği değil, tasarım kararı. Yumuşatmak kapıyı gevşetmek olur; önerilmiyor.

## A için öneriler

Satır numaraları `2cc2133` commitine göredir. Tam İngilizce metinler buraya yazılmaz: sızıntı taraması `docs/` içeriğini ajanların gördüğü metinle karşılaştırır.

Hiçbiri nedeni, çareyi, hükmü, neden sayısını, görevi veya dünyayı anmaz. Ödül, sınır ve kapı aynı kalır. **Metinler denenmedi.** Eski metinlerin her biri dosyada bir kez geçiyor (ÇALIŞTIRILDI).

### A1. Tahmin metni
Çelişki: METHOD "make no prediction there" derken, araç şeması "each hypothesis" için tahmin istiyor ve 4. koşul "Both hypotheses ... had a prediction" diyor; ikincisi "bu deneyde ikisi de" diye okunabilir. Betikli ajan takılmaz; başka bir model takılabilir (TAHMİN).

`alk_env/environment.py`, 4. koşul
- Eski (satır 56-57): iki hipotezin de kayıtlı olmasını ve tahmini bulunmasını ister; tahminin hangi deneyde olacağını söylemez.
- Yeni: her birinin en az bir deneyde tahmini olsun; bir deney hakkında bir şey demeyen hipotez için o deneyde tahmin gerekmez.

`src/toolbox/definitions.py` 88
- Eski: her hipotez için beklentiyi sorar.
- Yeni: yalnız bu deney hakkında bir şey söyleyen hipotezler için sorar; diğerleri dışarıda bırakılır.

Yanlışlıkla ne verebilir: "bazı hipotezler bazı deneyler için bir şey söylemez" bilgisini. METHOD bunu zaten daha açık söylüyor. Hangi hipotez olduğunu **yazmayın**; yazmak medium görevine ipucu olur.

### A2. Ölçüm uyuşmazlığı
Bilgi mantıken tam: model kendi denetiminin ne dediğini biliyor, uyuşmazlık tersini gösterir. Ama cümle ölçümü söylemiyor ve yalnız denetimi suçluyor gibi okunabilir. Betikli ajan takılmaz; başka bir model takılabilir (TAHMİN). Bu, dört öneri içinde A sayılması en tartışmalı olandır.

`alk_env/environment.py` 218-219
- Eski: yalnız uyuşmazlığı ve hangi durumda olduğunu söyler.
- Yeni: aynı durum için iki değeri yan yana verir: denetimin dediği (`said[state]`) ve ortamın ölçtüğü (`present`).

Yanlışlıkla ne verebilir: yeni bilgi yok, aynı tek bit; teklif yine harcanır. **Hangi görevin veya alanın** kaldığını eklemeyin, o cevabı verir. `alk_env/tests/test_rules.py` 122 eski sözü arıyor, birlikte değişmeli.

### A3. Kimlik reddi
`src/toolbox/tools.py` 523
- Eski: `already registered with other content; `
- Yeni: `already registered with other content (different: {alanlar}); `; alanlar `statement`, `implies`, `remedy`, `replaces` içinden farklı olanlar.

Yanlışlıkla ne verebilir: yalnız ajanın kendi yazdıklarının farkı. `src/ui/view.py` 96 "already registered with other content" sözünü arıyor; bu söz korunuyor.

### A4. Kaydedilmemiş hipotez
`src/toolbox/evidence.py` 303-304
- Eski: her iki durumda da "kayıtlı olandan farklı" der.
- Yeni: kimlik hiç kayıtlı değilse, bir deneyde hiç kaydedilmediğini söyler; kayıtlı ama farklıysa eski metin kalır.

Yanlışlıkla ne verebilir: hiçbir şey; ajanın kendi kaydı.

### Değiştirmenin bedeli
- `environment.py` ve `src` özetleri `alk_env/frozen.sha256` içinde. Değişirse yeni dondurma ve yeni sayılan koşu gerekir; eskisi de raporda kalır.
- `definitions.py`, `tools.py`, `evidence.py` ürün ajanıyla ortak. Araç şeması ürünün dondurulmuş isteminin parçası; eski ürün ölçümleri yeni metne ait sayılmaz. En dar seçenek yalnız `environment.py` (A1'in ilk yarısı ve A2).
- `MODEL_TRIAL.md` denemenin bir kez yapılacağını söylüyor. Yeni deneme ayrı adla, bu 4/9 sonucunun yanında raporlanmalı.

## C için ne yapmamalıyız

- Çürütülmüş hipotezi affetmek, yan tahmini yok saymak veya kendiliğinden silmek.
- Ret mesajına kalan görevi, alanı, "iki parçayı birlikte dene" veya "listenin tümüne bak" gibi bir ipucu eklemek.
- 4. ve 5. koşulu, teklif veya deney sayısını gevşetmek.
- Bağdaştırıcıya modelin hatasını düzelten kod koymak (tahmini silmek, denetimi genişletmek).
- Dünyayı kolaylaştırmak (boş kimliği listenin başına almak gibi) veya kolay tohum seçmek.
- Bu beş görevi "ölçülmedi" saymak ya da geçene kadar denemeyi tekrarlamak.
- medium tur 3'ü yöntemin kanıtı gibi sunmak: aynı hata vardı, rakip seçimi kurtardı.

## Sınırlar

Üç tur ve tek model var; başka bir modelin takılıp takılmayacağı ölçülmedi. Modelin iç düşüncesi kayıtta okunamıyor; "neden" yalnız davranıştan çıkarıldı.
