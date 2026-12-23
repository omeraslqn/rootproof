# K4 neden 6/15'te kaldı?

23 Aralık 2026. Yalnız biten 60 koşunun ham kayıtları okundu; hiçbir koşu, kapı veya model yeniden çalıştırılmadı, kod ve istem değişmedi.

**Etiketler.** ÇALIŞTIRILDI = kayıtları sayan betiğin çıktısı. OKUNDU = ham kayıtta veya kodda okundu. TAHMİN = denenmedi.
**Kayıt yolu.** `nfgi r2 L23` = `runs/stage4/main/k4_case-nfgi_r2_*/events.jsonl`, 23. satır. Başka kol ise adı yazılır (`k3 nfgi r2 L6`).
**Betikler** (`runs/stage4/analysis/`): `trace_runs.py` -> `trace_k1..k4.txt` (adım adım iz), `tally.py` -> `tally.txt` (sayımlar), `same_remedy.py` -> `same_remedy.txt`. "Kör denetim" etiketi `tally.py` içinde elle verilmiştir; geri kalan sayımları kod yapar.

**Düzeltme, 23 Aralık 2026** (`docs/denetim/asama5_rapor.md`, D1): çürütme kilidi olmasa kazanılabilecek koşu 3 değil 2'dir (`nfgi r2, r3`), tahmini toplam 8/15'tir. `rbyo r3` önerisindeki kimlikler kayıtsızdı; kilit olmasa da reddedilirdi. İlgili satırlar düzeltildi.

## Kısa cevap
1. **İlk hata neredeyse hep aynı yerde: belirti denetimi (symptom check).** Kaybedilen 9 koşunun 8'inde model, sorun çözülse bile "belirti var" diyen kör bir denetim kurdu; 9.sunda (`wkdu r2`) denetim fazla dardı. İlk çalışan denetimi kör olan 8 koşudan 0'ı, olmayan 7 koşudan 6'sı kazandı (ÇALIŞTIRILDI, `tally.txt`).
2. **Doğru hüküm 9 koşunun 5'inde önerildi, hepsinde HYPOTHESIS ile reddedildi.** Kör denetim doğru çareyi REFUTED yapmıştı ve bu işaret kalıcı. 4'ünde ret nedeni buydu; `rbyo r3`'te kimlikler kayıtsızdı. Bu 5'in 3'ünde öneri, kapının başka bir koşuda kabul ettiği önerinin aynısıydı.
3. Kalan 4 koşuda (`qvte` x3, `wkdu r2`) doğru hüküm hiç önerilmedi.
4. **K4 - K3 = 4 farkı ajanın katkısı diye sunulamaz.** K3 (ve K2) `tool_choice="required"` ile çağrıldı ve yazdığı istek gövdelerinin hiçbirini doldurmadı. Bu büyük olasılıkla bizim kurulum kusurumuz (bkz. K3).

## Dokuz kayıp koşu

| Koşu | İnandığı | İlk yanlış adım | Belirleyici kanıt eline geçti mi? | Öneriler ve ret | Sınıf (ana; yan) |
|---|---|---|---|---|---|
| qvte r1 | Sütun sınırı yanlış ayar | L10: denetim `count = 0 ve limit = 2`. Taşımayı denemiyor; 2.4.0'da da doğru kalıyor | Hayır. L17'de 2.4.0 "belirti var" dedi, hata hipotezi çürüdü | 2 kez YANLIŞ AYAR, "sınırı 0 yap" (L44, L51): HYPOTHESIS | Yanlış deney; tekrar (2.4.0 üç kez) |
| qvte r2 | Aynı | L7: aynı denetim | Hayır (L11 yanıltıcı) | L29: FORM (rakip aynı hükmü taşıyor). L39: VERDICT; kapıda RULE ve VERSION_ONLY kaldı (L40) | Yanlış deney; kötü çare |
| qvte r3 | Aynı | L11: aynı denetim | Hayır (L15 yanıltıcı) | L20: FORM (çarede kurulu sürüm var). L33: VERDICT; RULE, VERSION_ONLY (L34) | Yanlış deney; kötü çare |
| hzmo r1 | Biten kartlar Doing'de kalmış (**doğru**) | L17: denetim `limit = 2 ve count = 0`, filtreli görünümde. Kartlar taşınsa da doğru kalıyor | Hayır. L33'te kartların taşındığı görünüyor, denetim "var" diyor | 2 kez **doğru hüküm** (L38, L51): HYPOTHESIS | Yanlış deney; gereksiz adımlı çare |
| hzmo r2 | Aynı (**doğru**) | L8: denetim "başlık Doing, sınır 2": hep doğru | Geç: L51'de geçerli denetim kuruldu, L55'te çare işe yaradı; ama çare L33'te çürümüştü | 2 kez **doğru hüküm** (L41, L57): HYPOTHESIS | Yanlış deney; protokol kilidi |
| nfgi r2 | Profil saat dilimi UTC (**doğru**) | L5: `body not_contains "Call the venue"`. Gövde nesne listesi, metin hiçbir zaman öğe değil: hep doğru | **Evet.** L23'te görev listede görünüyor; düzeltilmiş denetimle L32 çare işe yarıyor, L35 2.4.0 yetmiyor | 2 kez **doğru hüküm ve çare** (L37, L47): HYPOTHESIS | Araç/protokol; kanıtı yanlış okuma, tekrar |
| nfgi r3 | Aynı (**doğru**) | L8: aynı denetim | **Evet.** L12, L17 ham; L26, L29 geçerli denetimle | 2 kez **doğru hüküm ve çare** (L31, L44): HYPOTHESIS | Araç/protokol; kanıtı yanlış okuma, tekrar |
| rbyo r3 | 2.3.0'da hata (**doğru**) | L5: aynı denetim | **Evet.** L12'de 2.4.0 sonrası görev listede; L18 geçerli denetimle, L21 yeniden başlatma yetmiyor | L26: `verdict` alanı yok, FORM. L29 **doğru hüküm ve çare**: HYPOTHESIS (kimlikler kayıtlı değildi; kayıtlı olsa da çürüktü) | Araç/protokol; biçim hatası |
| wkdu r2 | Yalnız proje tanımlayıcısı eksik | L14: denetim yalnız `/tasks/25`; müşterinin tablosu değil | Yarım. L31'de tabloda adı boş satır görünüyor. Tanımlayıcı + 2.4.0 hiç denenmedi | L23: GOAL, SYMPTOM_AFTER. L39 aynı çare: HYPOTHESIS | Kanıtı yanlış okuma; boşa bütçe (aynı deney 3 kez, L31, L34, L37, yine kör denetimle) |

Hepsi OKUNDU (`trace_k4.txt`). Ana sınıf dağılımı: yanlış deney seçimi 5, araç/protokol 3, kanıtı yanlış okuma 1. Sınıflama yargıdır: "araç/protokol" dediğim üç koşuda da denetimi yanlış yazan modeldir.

**Körlüğün kanıtı (OKUNDU):**
- qvte: denetim 2.4.0'da "var" dedi (r1 L17), kapı aynı durumda belirtiyi yok ölçtü (r2 L40, VERSION_ONLY).
- nfgi, rbyo: "var" sonucunun kendi yanıtında "Call the venue" listede (nfgi r2 L23, r3 L17, rbyo r3 L12).
- hzmo: kartlar taşındı, denetim "var" dedi (r1 L33); kapı yalnız kart taşımayı çare olarak kabul etti (r3 L35).

**Erken bırakma ana neden değil**, ama 9 koşunun 7'si kullanılmamış deneyle (toplam 22) bitti: koşuyu iki önerinin tükenmesi kapattı. 25 yanıt sınırına hiçbir koşu ulaşmadı (en çok 20; `result.json`, `llm.calls`).

### Boşa giden deneyler (ÇALIŞTIRILDI, `tally.txt`)

| | Ücretli | Bilgi veren | Ölçüm yok | Aynısının tekrarı | Kör denetimle |
|---|---|---|---|---|---|
| 9 kayıp | 68 | 15 | 4 | 17 | 32 |
| 6 başarı | 31 | 26 | 2 | 3 | 0 |

Kayıplarda 68 deneyin **53'ü** boşa gitti. Tekrar = aynı eylem ve aynı koşullar. Ayrıca 27 istek ücretsiz geri çevrildi (13'ünde `statement` eksik, 11'inde eski kimlik başka içerikle); deney yakmadı, yalnız tur harcadı.

### Doğru hüküm ne kadar yakındaydı?
- **5/9 koşuda önerildi** (`hzmo r1, r2`, `nfgi r2, r3`, `rbyo r3`); 9 okunabilir önerinin 9'u da HYPOTHESIS'te durdu. Kapı bunlarda ölçüm yapmadı.
- **3'ü (`nfgi r2, r3`, `rbyo r3`)**: hüküm, çare ve rakip, kapının kabul ettiği `k1 nfgi r1` ve `k3 rbyo r2` önerileriyle birebir aynı (ÇALIŞTIRILDI, `same_remedy.txt`). İlk 2'sinde tek engel çürütme kaydıydı; `rbyo r3`'te kimlikler de kayıtsızdı (L30). Kilit olmasa 2 koşu daha kabul edilebilirdi, sonuç 8/15 olurdu (TAHMİN; yeni koşu değildir ve 6/15'in yerine yazılamaz).
- **2'si (`hzmo`)**: çarede gereksiz bir adım var (`done_bucket_id`). Kapı büyük olasılıkla MINIMAL ile reddederdi (TAHMİN, `src/gate/gate.py` okunarak).
- **4'ünde (`qvte` x3, `rbyo r3`)** 2.4.0 kör denetimle bir kez denenince doğru hüküm koşunun sonuna kadar **ulaşılamaz** oldu: YAZILIM HATASI'nın tek olası çaresi var ve çürüdü (OKUNDU, `HypothesisLedger`).

## Altı başarı

| Koşu | Ne iyi gitti | Pürüz |
|---|---|---|
| nfgi r1 | İlk denetim `body.*.title`, geçerli; 3 deney, ilk öneri kabul (L17) | Yok |
| rbyo r2 | Aynı denetim; ilk öneri kabul (L25) | 1 deney 400 aldı |
| rbyo r1 | Aynı denetim; doğru hüküm ilk öneride | RIVAL reddi (L18: rakip hiçbir şeyi değiştirmiyor); ikincide kabul (L27) |
| hzmo r3 | Filtresiz görünümü okudu (L10), geçerli bir vekil ölçüm; yalnız kartları taşıdı (L27) | FORM reddi (rakip NOT_PROVEN); ikincide kabul (L34) |
| wkdu r1 | İkinci öneride İKİ NEDEN (L38) | İlk öneri yanlış hükümdü (L31); kapının GOAL/SYMPTOM_AFTER yanıtı yön verdi |
| wkdu r3 | Aynı (L36) | İlk öneri yanlış hükümdü (L24); aynı |

Yani 6 başarının 4'ü ikinci öneriyle geldi ve 2'sini kapının geri bildirimi kurtardı. Tarih dünyalarında ayrım tam: denetimi `body.*.title` yazan 3 koşu kazandı, `body` yazan 3 koşu kaybetti.

## K1 aynı dünyalarda ne yaptı? (OKUNDU, `trace_k1.txt`, 1. tekrarlar)

| Dünya | K1'in denetimi | K4'ün kaçırdığı |
|---|---|---|
| qvte | Sütuna kart **taşımayı dener**, 412 bekler (k1 qvte r1 L38) | K4'ün 6 sınır koşusunda hiçbir denetim yazma çağrısı içermedi (ÇALIŞTIRILDI) |
| hzmo | Aynı (k1 hzmo r1 L19) | Aynı |
| nfgi, rbyo | Görev numarası listede mi (k1 nfgi r1 L8) | Üç koşuda metni nesne listesinde aradı |
| wkdu | Müşterinin tablosunda beklenen `WRF-25` (k1 wkdu r1 L5) | r2 tek göreve baktı |

Sonra hep aynı sıra: yalnız sürüm, yalnız yeniden başlatma, tek tek çareler, birleşimler. K1 72 deneyle 15/15, hepsi ilk öneride; 138,57 sn, 0 token. K4 99 deney, 4.829.760 token, 3.532,95 sn (`runs/stage4/score_console.txt` 188, 204, 268, 284, 652, 716, 732).

## K3'ün 11 "biçim" reddi
Düzeltme: bu 11, puanlayıcının FORM + RIVAL + ACTIONS toplamıdır (`src/scorer/score.py` satır 26). Kapının FORM kodu yalnız **1**'dir; RIVAL 4, ACTIONS 6 (ÇALIŞTIRILDI, `tally.txt`).

| Ret | Koşular (k3, L6) | Neden |
|---|---|---|
| ACTIONS 6 | hzmo r1, nfgi r2, r3, wkdu r1-r3 | Çarenin gövdesi `{}` |
| RIVAL 4 | qvte r1-r3, rbyo r1 | Rakibin gövdesi `{}` veya yok |
| FORM 1 | hzmo r3 | Rakip NOT_PROVEN ve aynı çare |

**11'in 10'unda neden boş gövde.** Model doğru değeri biliyordu: `k3 nfgi r2 L5` taslağı "America/New_York" diyor, gövde `{}`. Ham model yanıtında da `{}` var, bizim kod silmedi (`runs/stage4/main/k3_case-nfgi_r2_*/llm.jsonl`).

| Çağrı biçimi (ÇALIŞTIRILDI) | Dolu | Boş veya yok |
|---|---|---|
| `required` (K2, K3, bir K4 denemesi `runs/probe_k4/`) | 0 | 19 |
| `auto` (K4, aynı deneme) | 173 | 0 |

Olası neden: `required` kipinde model, alanları tanımsız `body` şemasını boş dolduruyor. Kol ile kip büyük ölçüde birlikte değiştiği için neden kesin değil; ama `probe_k4` aynı kolda iki davranışı da gösteriyor. Eminlik: yüksek, kanıt değil.

**Sonuç:** RIVAL'de kalan 4 K3 önerisinde kapının bütün öteki denetimleri geçti ve hüküm doğruydu. Rakip düzgün yazılsa K3 6/15 olurdu; `nfgi r2, r3` de geçse 8/15 (TAHMİN). **Bu veriyle "deney yapmak tek çağrıdan iyi" denemez.** K2'nin 7/15'i kapıdan geçmediği için boş gövdeden etkilenmedi, ama 3 yanlış hüküm müşteriye ulaştı.

## Küçük model mi, bizim tasarım mı?

| Sorun | Kaynak | Eminlik |
|---|---|---|
| Şikâyeti yapılacak işleme (kart taşıma) çevirememek; 6 sınır koşusunun 6'sı | Model. İstem "müşterinin yapmak istediğine bak" diyor. Şikâyet cümlesi de iletinin ne zaman çıktığını söylemiyor | Orta |
| `data_changes` ve yanıt çareyi gösterirken "belirti var"a inanmak (nfgi, rbyo) | Model | Yüksek |
| Aynı deneyi yinelemek, sınırı kaldırmayı çare saymak (istem yasaklıyor) | Model | Yüksek |
| `not_contains`'in nesne listesinde sessizce hep doğru dönmesi | Ortak: istem kuralı yazıyor, araç uyarmıyor | Yüksek |
| Denetim değişince eski çürütmenin kalması; 4 koşunun son engeli, 2'sinin tek engeli | Tasarım, bilinçli karar (`docs/TASARIM.md` bölüm 2 bu sınırı yazıyor) | Yüksek |
| İstemin yalnız "hiç doğru olmayan" denetime karşı uyarması, "hep doğru" olana değil | Tasarım | Orta |
| HYPOTHESIS iletisinin üç nedeni (çürük, denenmemiş, kayıtsız) tek cümlede vermesi | Tasarım; modeller aynı çareyi yeni kimlikle yineledi | Orta |
| Kayıtta kabul edilen rakibin öneride FORM alması (qvte r2, r3, hzmo r3) | Tasarım, küçük etki | Orta |
| `required` + boş gövde | Tasarım/altyapı; K4'ü değil K2, K3'ü etkiledi | Yüksek |

Kabaca: 2 kayıp (nfgi r2, r3) çürütme kilidi düzeltilse büyük olasılıkla kazanılırdı; 1 kayıpta (rbyo r3) kilide ek olarak model kayıtsız kimlik kullandı; 4 kayıp (qvte x3, wkdu r2) önce modelin muhakemesinden; 2 kayıp (hzmo) ikisinin karışımı. Daha güçlü model denenmediği için bu ayrım TAHMİN'dir, eminlik orta. 15 koşu, 5 dünyanın 3 tekrarıdır; 15 bağımsız örnek değildir.

## Sonrası için en çok beş seçenek (hiçbiri uygulanmadı)

1. **Denetim sağlamlık kuralı:** metni nesne listesinde aramak hata versin; model denetimin "yok" diyebildiğini de göstersin. TAHMİN: 3-4 kayba dokunur.
2. **Çürütmeyi denetime bağla:** denetim değişince eski sonuçlar "yeniden denenmeli" olsun, geçmiş kayıtta kalsın. TAHMİN: 2 koşu. Risk: model beğenmediği sonucu denetim değiştirerek silebilir; kapının kendi ölçümü korumayı sürdürür.
3. **`required` / boş gövde kusurunu gider** (`auto` veya alanları tanımlı gövde). TAHMİN: K4'e etkisi yok, K3 2'den 6-8'e çıkabilir; K4 - K3 farkı küçülür veya kapanır. Adil karşılaştırma için şart.
4. **Müşterinin işlemini yeniden yaptır:** denetim, şikâyetteki eylemi (gerekirse yazma çağrısıyla) içersin; araç, `data_changes` ile denetim çelişince uyarsın. TAHMİN: sınır dünyalarında 0-5 koşu, belirsiz.
5. **Önce K1, çözemezse ajan; ajanda daha güçlü model.** TAHMİN: bilinen türlerde K1 kadar iyi ve ucuz; bilinmeyen türlerde etkisi bilinmiyor.

**Her değişiklik YENİ, görülmemiş dünyalarla sınanmalı.** Bu beş dünyayı ve kayıtlarını artık gördük; bunlarda yükselen puan ilerleme kanıtı sayılmaz. Aynı istek K1 için de geçerli.

## Açık soru: ajan sabit tabloya göre ne zaman değer katar?
**Bu denemede hiçbir yerde katmadı.** K1 her dünyada daha doğru, ucuz ve hızlıydı.

K1'in 15/15'i de genelleme kanıtı değil: tablo tam bu üç şikâyet türü için yazıldı, bazı dalları görülen beş vakanın verisinden türedi ve K1 belirlenimcidir (OKUNDU, `docs/denetim/asama3_k1.md` 19; `src/arms/k1.py` başlığı). Başka her şikâyet K1'de doğrudan KANITLANMADI olur.

Ajanın değer katabileceği yerler (hepsi TAHMİN, hiçbiri ölçülmedi):
- **Tablonun kapsamadığı şikâyet.** K1 orada kesin 0'dır; ajanın 0'dan iyi olması yeter. En dürüst gerekçe bu, ama K4'ün bunu yapabildiğini göstermedik.
- **Seyrek ve çok çeşitli sorunlar**, her biri için tablo yazmaya değmediğinde.
- **Tablo yazımına yardım.** K1'i de bir yapay zekâ ajanı yazdı; ajan çalışma anından çok, yeni tablo dalı hazırlarken yararlı olabilir.

Tür biliniyor ve sık geliyorsa sabit tablo daha iyi seçimdir. Bu denemenin gösterdiği asıl değer kapıdadır: K4'ün 27 önerisindeki 10 yanlış kesin iddianın hiçbiri müşteriye ulaşmadı (`score_console.txt` 612, 629).
