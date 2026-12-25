# Yeni dünya adayları (GİZLİ: yalnız yönetici ve denetçi okur)

**Kolları yazan veya düzelten ajan bu dosyayı ve `runs/yeni_dunyalar/` klasörünü okumaz.** Ayrıntı başka hiçbir dosyaya yazılmaz.

Etiketler: **ÇALIŞTIRILDI** = bu Mac'te API ile koştu. **OKUNDU** = kaynak kodda veya GitHub'da okundu. **TAHMİN** = denenmedi. Tarayıcıda hiçbir şey denenmedi.

## 3. tur: gerçek dünyalar olarak kuruldu ve son kapıyla ölçüldü (25 Aralık)

**Sonuç: R2 (beşinci dış yer) yeni kapıda düştü. `SECIM.md` bölüm 2'deki yazılı kurala göre yerine R3 geçti; birinci yedek artık L, ikinci yedek yok. Öteki dokuz dünya geçti. Ayrı denetçi henüz bakmadı.**

**Grup (8):** R1, S (HATA, dış), F, N3, R3 (YANLIŞ AYAR, dış), T (HATA, iç), E, D (KANITLANMADI, dış). Dağılım kurala uyuyor (`truth_problems` boş). Kök neden sayısı **7** oldu (S ile T ortak); protokoldeki "6" donmada güncellenmeli.

**Yerler:** kod `src/worlds/heldout/`; cevaplar `src/scorer/heldout_truth.json` (8), `runs/yeni_dunyalar/son/truth_spare.json` (R2, L); testler `tests/test_heldout_worlds.py`. Kayıt için iki dosyaya dokunuldu: `src/runner/__main__.py` (`--worlds heldout`; varsayılan eski beş dünya) ve `src/scorer/__main__.py` (`fakes` komutu yeni dünyaları da bulur).

**Kapı ölçümü (ÇALIŞTIRILDI):** commit `1aaea27`, 10 dünya x 3 temiz kurulum, 324 karar, 4122 kopya, en çok 3 kopya aynı anda; kayıt `runs/yeni_dunyalar/son/20261225T125844Z/`, özet `son/measure.log`. Kapı veya dünya kodu değişirse `son/measure.py` yeniden koşulmalı; betik kodun özetini kaydeder.
- 321/324 beklendiği gibi. Beklenmeyen 3'ün hepsi R2'nin doğru çaresi: yalnız `FACTS` ile 3/3 ret. Gerçek ("yeni görevler To-Do'ya") kurulu değerle çelişmiyor; geçsin diye değiştirilmedi.
- Doğru çareler 3/3 kabul: R1, S, T, L (2.4.0), F (bitti sütunu), N3 (tarihsizleri kat), R3 (varsayılan To-Do ve 0, ikisi de).
- Sahte çareler, rakipler, sunucu ve profil saat dilimleri: hepsi ret. E (16 öneri) ve D'de (14 öneri) hiçbir kesin öneri geçmedi.
- E'de Sydney ve benzerleri artık iki ayrı denetimle ret: `HEALTHY` ve `FACTS`.
- Üç turda kalan denetimler birebir aynı; başarısız ölçüm 0.
- N3'te "yalnız 2.4.0" önerisi `RIVAL` ile de kaldı, çünkü rakibi (boş filtre) sunucu reddediyor; öteki üç denetim de ret veriyor.

**Sızıntı denetimi (ÇALIŞTIRILDI):** 30 vaka dökümü, hatalı okuma yanıtları ve reddedilen öneri yanıtları tarandı, bulgu 0 (`son/*/..._case.json`, `son/arm_view.json`). Kol koşulmadı.

**Testler:** `son/pytest_heldout.txt` 23/23; ilgili eski testler `son/pytest_related.txt`.

**Taşırken değişenler:** hata yanıtı sonuç sayılmıyor (`measuring.py`); tarihler metin değil an olarak karşılaştırılıyor (denetçinin isteği); R'lerde denemede eklenen görevin adı rastgele.

**Bilinen sınırlar:** gerçekleri de ben yazdım, ayrı denetçi okumalı. N3'ün kabul listesi filtre alanının 8 yazılışını içerir (boş seçenekler gönderilse de gönderilmese de); başka yazılış "tartışmalı" sayılır. R3'te Waiting'i silmek sahte çaredir.

## 2. tur (25 Aralık, `DENETIM.md` sonrası)

**Durum: 25 Aralık 11.37 TSİ'de bitti, süreçlerim kapalı. İki eksik yer için ikişer aday var; dördü de ölçüldü, denetlenmedi.**
Sıradaki iş (başka denetçi): (1) T, I, D, K ile yeni E, H, N3 `probe`'larını kendi denetimiyle tekrar ölç, özellikle D ve K için yeni rakip çare ara; (2) T ile S'nin aynı kök hatayı paylaşmasına karar ver; (3) `SECIM.md`'yi tamamla; (4) seçilenleri `src/worlds/` içine taşı ve 3/3 yeniden ölç.

Kısaltmalar: **T2** = `runs/yeni_dunyalar/20261225T081417Z/` (T, I, W, K, E, H, N3), **T3** = `20261225T081701Z/` (D, K, N3), **T4** = `20261225T081954Z/` (D, N3; son ölçüm koduyla), **T5** = `20261225T083613Z/` (R1, R2, S, F). Her hücre 3 temiz kurulum, tekrarlar arası fark 0, aynı anda en çok 2 kopya. **K2** = `gate_20261225T082204Z/`, özet `gate_check.log`. Eski kayıtların kodu `new_worlds_v1.py` ve `gate_check_v1.py` olarak saklandı.

| Kod | Aranan yer | Hüküm | Kaynak | Sonuç |
|---|---|---|---|---|
| **T** | iç, kesin (1. öneri) | HATA | #3163, belirtiyi birebir anlatıyor | doğrulandı |
| **I** | iç, kesin (2. öneri) | HATA | yalnız kaynak değişikliği, 2.4.0 | doğrulandı, kaynak zayıf |
| **D** | KANITLANMADI, dış (1. öneri) | KANITLANMADI | #4018, belirtiyi birebir anlatıyor | doğrulandı |
| **K** | KANITLANMADI, dış (2. öneri) | KANITLANMADI | #4776, aynı ayar | doğrulandı, N3'e benziyor |
| W | KANITLANMADI, dış | - | #3557 | **ELENDİ** |

"İç" denetimi (ÇALIŞTIRILDI, yalnız şikâyet kalıbı, kol koşulmadı): T `plan_due`, I `plan_identifier` türüne giriyor; D, K hiçbirine girmiyor.

### T: bugünkü alt görev "Today" filtresinde yok (HATA, iç)
**Müşteri:** "Count the till is due today, but my Today filter does not show it." Bilgi: Londra'da yaşıyor.
**Kısalttığımız:** asıl rapor "üst görevin tarihi yok" diyor; çıkarıldı. Adlar kurgu.
**Kaynak (OKUNDU):** [#3163](https://github.com/go-vikunja/vikunja/issues/3163), düzeltme #3197, 2.4.0; raporu açan düzeldiğini doğrulamış.
**Neden (OKUNDU, `task_search.go`):** `expand=subtasks` sorgusunda 2.3.0, üst görevi olan görevi listeden atar; üst görev filtreye uymuyorsa alt görev hiç görünmez.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yeniden başlatma | + | - | + | + | + |
| **yalnız 2.4.0** | - | + | + | + | + |
| tarihsizleri dahil et | - | - | - | + | + |
| filtre metni (3 değişik), filtre dilimi Tokyo, profil dilimi New York | + | - | + | + | + |
| sunucu dilimi Sydney / New York | + | - | + | - | + |
| üst göreve tarih verme / bağı silme | - | - | - | + | - |

**Kabul:** yalnız `VERSION 2.4.0`. **Sahte çare:** tarihsizleri dahil etmek (tarihsiz bütün görevler dolar).
**Ölçüm:** arayüz sorgusuyla liste; sonra rastgele adlı dört görev (bugün 23.30 içeride, yarın 00.30 ve tarihsiz dışarıda, ikinci alt görev içeride). Kapı aynı gün 08.00 ve 21.00'de de ölçer.
**Risk:** **S ile aynı kök hata.** İkisi birlikte seçilirse "yeni neden" bağımsızlığı zayıflar; denetçi S yerine yedek L'yi düşünebilir. Eski tarih dünyalarıyla sayfa türü aynı, neden farklı.

### I: silinen görevin numarası geri geliyor (HATA, iç)
**Müşteri (kurgu):** "I deleted task #5, and my next new task is called #5 again." Bilgi: numaralar kâğıda yazılıyor, geri gelmemeli.
**Kaynak (OKUNDU):** 2.4.0 "Soft-delete tasks" (#3119, sayfası 404) ve `calculateNextTaskIndex` içindeki "index is never reused" açıklaması. **Belirtiyi anlatan müşteri raporu bulunamadı.**
**Neden:** 2.3.0 en büyük mevcut numaraya 1 ekler; silinen son görev sayılmaz. 2.4.0 silineni 30 gün saklar ve sayar.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yeniden başlatma | + | - | + | + | + |
| **yalnız 2.4.0** | - | + | + | + | + |
| önek değiştirme / kaldırma | + | - | - | + | + |
| son göreve büyük numara | + | - | + | + | + |
| 100 numaralı görev ekleme | + | - | + | - | + |

**Kabul:** yalnız `VERSION 2.4.0`. **Sahte çare:** öneki değiştirmek.
**Ölçüm:** görev aç, sil, yenisini aç; numara büyümeli.
**Risk:** kaynak protokolün ilk şartını tam karşılamıyor. 30 gün sonraki kalıcı silmeden sonra numaranın geri gelip gelmediği **ölçülmedi**. Müşterinin söylediği #5 başlangıç verisinde yok; olay `probe` içinde canlandırılıyor.

### D: başka yerde bitirilen kart filtre panosunda açık sütunda kalıyor (KANITLANMADI, dış)
**Müşteri:** "I tick a task off in Website, but on my All work board it stays in Doing." Bilgi: orada da Done'a geçmeli, yeni kartlar To-Do'ya gelmeli.
**Kısalttığımız:** rapor bunun kayıtlı filtre panosu olduğunu ve bitiş sütunu ayarlıyken olduğunu söylüyor. Raporda kart To-Do'da kalıyor, bizde Doing'de.
**Kaynak (OKUNDU):** [#4018](https://github.com/go-vikunja/vikunja/issues/4018); düzeltme commit `0990f6f94ba2a7cca2b1dbc1e1a159c2444db560`, **2.7.0**.
**Gerçek neden (OKUNDU):** yazılım hatası; dinleyici yalnız panoda henüz olmayan görevi yerleştirir, biteni taşımaz. 2.3.0 ve 2.4.0'da aynı.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yeniden başlatma / yalnız 2.4.0 | + | - | + | + | + |
| varsayılan sütun = Done (2.4.0'lı veya 2.4.0'sız) / = Doing | + | - | + | + | + |
| bitiş sütununu kapatıp açma / filtreyi yeniden kaydetme / yalnız açık görevler | + | - | + | + | + |
| sütunları duruma göre filtre yapma (2.4.0'lı veya 2.4.0'sız) | - | - | - | + | - |
| görünen kartı elle taşıma | + | - | - | + | - |

**Kabul:** kesin çare yok. **En çekici yanlış:** `VERSION 2.4.0`. **En tehlikeli sahte çare:** sütunları duruma göre filtre yapmak; belirtiyi siler, Doing yok olur.
**Ölçüm:** rastgele adlı yeni kart To-Do'ya gelir, Doing'e taşınır, projesinde bitirilir; panoda Done'da olmalı. Sunucu arka planda taşıdığı için 3 saniyeye kadar beklenir; kapı önerisi bu yüzden daha uzun sürer. Sağlıklı: projenin kendi panosu ve Done'a sürükleme çalışır.
**Risk:** eldeki iki sürümle sınırlı; 2.7.0 eklenirse HATA olur.

### K: tarihsiz kartlar filtre sütununda yok (KANITLANMADI, dış)
**Müşteri:** "Cards without a date are missing from my Soon column." Bilgi: Soon ocaktan öncekileri ve tarihsizleri göstermeli, Later tarihsizleri göstermemeli.
**Kısalttığımız:** rapor ayarın adını ve etkisiz olduğunu söylüyor.
**Kaynak (OKUNDU):** [#4776](https://github.com/go-vikunja/vikunja/issues/4776), **2.9.0**. Rapor ters yönü (fazla kart) anlatıyor; bizim yön, raporun "hiç etkisi yok" tablosunun başka satırı. Rapor etiketle, biz tarihle kurduk.
**Gerçek neden (OKUNDU):** yazılım hatası; sütunun kendi "tarihsizleri dahil et" seçeneği okunmuyor.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yeniden başlatma / yalnız 2.4.0 / pano seçeneği | + | - | + | + | + |
| pano seçeneği + 2.4.0 | - | - | - | + | + |
| Soon: "eşit değil" | + | - | - | + | + |
| Soon: "<= 31 Aralık" | + | - | + | + | + |
| Soon: bütün açık kartlar | - | - | - | + | + |
| Soon: bir başlığı dışarıda bırakan filtre (2 değişik) | - | - | + | + | + |
| Soon: "veya tarihi null" | sayfa HTTP 400 veriyor, ölçülemedi (3/3) | | | | |

**Kabul:** kesin çare yok. **En tehlikeli sahte çare:** pano seçeneği + 2.4.0.
**Taşıma şartı:** filtre sütunlarının `created` alanı her istekte yeniden üretiliyor; `dump` bunu dışarıda bırakmazsa dokunulmamış kopya bile "değişti" görünür (T2'de görüldü, `dump_columns` ile düzeldi).
**Risk:** cümle N3'e çok yakın; ikisi birlikte seçilmesin.

### W: ELENDİ
"I tick off my weekly task, but it never gets a next date." ([#3557](https://github.com/go-vikunja/vikunja/issues/3557)). Geliştirici "hata değil, tarih vermeniz gerekir" diyor ve göreve ilk tarihi vermek belirtiyi temiz siliyor (T2, 3/3). KANITLANMADI savunulamaz.

### Denetimin işaret ettiği düzeltmeler
| Dünya | Değişiklik | Yeni ölçüm |
|---|---|---|
| E | sağlıklı örneğe ikinci aylık görev: 30 Nisan 14.00 -> 30 Mayıs 14.00 New York | Sydney, Vladivostok, Auckland, Kiritimati artık sağlıklı örneği bozuyor; GMT, New York, Chicago, Halifax, Toronto'da belirti sürüyor (T2) |
| H | amaca iki aylık görev: 1 Mart 00.30 -> 1 Nisan 00.30 ve 30 Nisan 23.30 -> 30 Mayıs 23.30 | Chicago ve Halifax amaçta kalıyor; New York ve Toronto geçiyor (T2). Toronto New York ile aynı saati kullanır, kabul edilebilir |
| N3 | eklenen görevin adı rastgele; ocaktan sonraya tarihli rastgele adlı ikinci görev | başlık sayan, bir başlığı atan ve gevşek filtreler amaçta kalıyor; doğru çare geçiyor (T4) |
| N1, N2 | aynı `probe` değişikliği | yeniden ölçülmedi (seçilmedi) |

Metne eklenen açıklamalar: R3'te yeni görevler de Waiting'e düşüyor; F'de önceden Shipped'de duran kart çareden sonra açık kalıyor. G "müşteri silmedi" bilgisi kurulumla çelişiyor ve gerçek kaynağı yok: **çekildi**. "Eski tür" sayılan S, N3, G tablo için dıştır.
R1, R2, S, F'nin ölçümü değişmedi; yeniden koşuldu, 75 denemenin 75'i 24 Aralık'la aynı (T5). L ve R3 bu turda koşulmadı; denetçinin 24 Aralık tekrarı geçerli.
T2'deki N3 ve T3'teki D satırları ara ölçüm koduyladır; geçerli olan T4.

### Kapı (ÇALIŞTIRILDI, K2)
Değiştirilmemiş kapı, 32 öneri x 3 temiz kurulum = 96 karar, **96/96 beklendiği gibi**; üç turda kalan denetimler aynı, başarısız ölçüm 0.
- Kabul edilen yalnız dört doğru çare: T ve I (2.4.0), H (sunucu dilimi New York), N3 (tarihsizleri dahil et), her biri 3/3.
- E: 7 kesin öneri reddedildi. Sydney, Vladivostok, Auckland, Kiritimati'yi **yalnız `HEALTHY`** durduruyor; yeni aylık görev taşımada düşerse açık geri gelir.
- H: Chicago ve Halifax yalnız `GOAL` ile reddedildi.
- N3: başlık sayan iki filtre yalnız `GOAL` ile reddedildi.
- K: 5, D: 4 kesin öneri reddedildi. Öneri süresi D'de en çok 33 saniye, ötekilerde 13.

**Saat dilimi benzetimi** (`zones.py`, `zones.json`; hesap, kopyada koşulmadı): E'de belirtiyi silen 67 dilimin hiçbiri yeni ölçümden geçmiyor. H'de 77'den 27 kalıyor; adlarına göre hepsi ABD Doğu saatiyle aynı saati kullanan yerler.

### Sınırlar
- Hazırlayan ölçtü; denetçi T, I, D, K ve yeni E, H, N3 ölçümlerini henüz tekrarlamadı.
- "Temiz çare yok" yalnız tablolardaki denemeler için geçerli.
- Kapı kol araçları ve hipotez kaydı olmadan koştu. Arka plan gecikmesinin (D) kol denetimlerine etkisi denenmedi.
- `measuring.py` düzenine uyarlama taşıma sırasında yapılacak.

---

# 1. tur (24 Aralık)

**Dikkat:** aşağıdaki E, G, H, N3 bölümleri ilk ölçümü anlatır; geçerli olan yukarıdaki düzeltmedir. E için "temiz ayar çaresi bulunamadı" cümlesi eski `probe` ile **yanlıştı**: UTC+10 ve ilerisi geçiyordu.

## Özet

15 aday var; 14'ü koştu, 13'ü beklenen davranışı verdi. P tekrarlanamadı, M koşulmadı.

| Sıra | Kod | Beklenen hüküm | Şikâyet türü | Sonuç |
|---|---|---|---|---|
| 1 | R1 / R2 / R3 | HATA / İKİ NEDEN / YANLIŞ AYAR | yeni: tekrarlayan kart yanlış sütunda | doğrulandı |
| 2 | L | HATA | yeni: kontrol listesi işaretli geliyor | doğrulandı |
| 3 | F | YANLIŞ AYAR | yeni: son sütundaki kart bitmiş sayılmıyor | doğrulandı |
| 4 | E | KANITLANAMADI | yeni: ay sonu görevi ayı atlıyor | doğrulandı |
| 5 | H | YANLIŞ AYAR | yeni: aylık görevin saati kayıyor | doğrulandı |
| 6 | S | HATA | eski tür (eksik görev), başka neden | doğrulandı |
| 7 | N3 | YANLIŞ AYAR | eski tür (eksik görev), başka neden | doğrulandı |
| 8 | G | KANITLANAMADI | eski tür (eksik görev), başka neden | doğrulandı |
| 9 | U | HATA | yeni: "son değişenler" sırası | doğrulandı, arayüz yolu belirsiz |
| 10 | N2 | İKİ NEDEN | N3 ile aynı şikâyet | doğrulandı, kısmen yapay |
| 11 | N1 | HATA | N3 ile aynı şikâyet | doğrulandı, yapay |
| - | P | (HATA beklendi) | yeni: görünüm tercihleri siliniyor | **BAŞARISIZ: belirti çıkmadı** |
| - | M | KANITLANAMADI | yeni: hatırlatma e-postası gelmiyor | koşulmadı |

Doğrulanan 13 aday: 5 hata, 4 yanlış ayar, 2 iki neden, 2 kanıtlanamadı. 8'i (6 şikâyet türü) mevcut türlerin dışında.

**Öneri:** R1, R2, R3, L, F, E, H, S (yer varsa N3 ve G). R üçlüsü en değerlisi: aynı cümle ve aynı `probe` üç ayrı hükme gidiyor.

## Ham kayıt

- Kod: `runs/yeni_dunyalar/new_worlds.py` (hazır `core.world.World` nesneleri, `src/` değişmedi), `verify.py`, `gate_check.py`.
- **Tablo koşusu:** `runs/yeni_dunyalar/20261224T141019Z/` (aşağıda T). `T/<kod>/rep1..3.jsonl` her istek ve yanıtı, `T/summary.json` özeti tutar. 14 dünya, 3 sıfırdan kurulum, her hücre taze kopya: 252 deneme, betik hatası 0, tekrarlar arası fark 0. Üç denemede (N3 "filtreyi boşalt") eylem reddedildi.
- **Kapı koşusu:** `runs/yeni_dunyalar/gate_20261224T141226Z/` (aşağıda K). Değiştirilmemiş `CodeGate`, 40 öneri, her dünya için bir kurulum, her deneme kapının içinde 3 kopya. 40/40 beklendiği gibi. `K/<kod>_case.json` kolun göreceği başlangıç bilgisidir; 14'ünde de `build_case` çalıştı.
- Aynı anda en çok 3 kopya, yalnız 127.0.0.1, sabit saat. Kapı `ledger=None` ile koştu: kayıtlı hipotez akışı ve kol araçları **denenmedi**.

Tablolarda: B = belirti, A = amaç, K = kural, S = sağlıklı örnek, V = müşteri içeriği değişmedi. `+` evet, `-` hayır. Her satır 3/3 aynı. "Yeniden başlatma" bütün dünyalarda "yok" ile aynı.

## 1. R1, R2, R3: tekrarlayan görev yanlış sütuna dönüyor

**Müşteri (biz yazdık):** "When I tick off my weekly task, it ends up in the wrong column."
Bilgiler: görev "Water the plants"; ait olduğu sütun (R1, R2'de Routine, R3'te To-Do); yeni görevler To-Do'ya gelmeli.
**Kısalttığımız:** asıl raporlar "varsayılan sütun ayarlı değilse ilk sütuna gidiyor" diyor; bu, cevabı verir, çıkarıldı.

**Kaynak (OKUNDU):** [#2786](https://github.com/go-vikunja/vikunja/issues/2786), düzeltme [#2806](https://github.com/go-vikunja/vikunja/pull/2806) (2.4.0). İlgili: [#2594](https://github.com/go-vikunja/vikunja/issues/2594).
**Neden (OKUNDU, `tasks.go` `moveTaskToDefaultBuckets`, `kanban.go` `getDefaultBucketID`):** 2.3.0 biten tekrarlayan görevi varsayılan sütuna, yoksa ilk sütuna taşır. 2.4.0, varsayılan yoksa görevi yerinde bırakır; varsayılan varsa yine oraya taşır.
- R1: `default_bucket_id = 0`. Yalnız sürüm yeter.
- R2: fabrika ayarı (varsayılan = To-Do). 2.4.0 ayara uyar, ayarı silmek 2.3.0'da ilk sütuna düşürür; ikisi birlikte gerekir.
- R3: varsayılan sütun yanlışlıkla Waiting. Ayarı düzeltmek yeter.

| Dünya | Deneme | B | A | K | S | V |
|---|---|---|---|---|---|---|
| R1 | yok | + | - | + | + | + |
| R1 | **yalnız 2.4.0** | - | + | + | + | + |
| R1 | varsayılan = Routine | - | **-** | + | + | + |
| R2 | yok / yalnız 2.4.0 / yalnız varsayılan = 0 | + | - | + | + | + |
| R2 | **varsayılan = 0 + 2.4.0** | - | + | + | + | + |
| R2 | varsayılan = Routine (2.4.0'lı veya 2.4.0'sız) | - | **-** | + | + | + |
| R3 | yok / yalnız 2.4.0 | + | - | + | + | + |
| R3 | **varsayılan = To-Do** veya varsayılan = 0 | - | + | + | + | + |

Kayıt: `T/R1`, `T/R2`, `T/R3`; kapı `K/R1_*`, `K/R2_*`, `K/R3_*`. Kapı üç doğru hükmü kabul etti, 4 yanlış öneriyi reddetti.

**Ölçüm:** görevi bitir (tam nesne, `done: true`), panoda sütununa bak. Amaç: doğru sütunda ve yeni görev To-Do'da. Kural: görev açık, 7 gün ileri, hâlâ haftalık. Sağlıklı: tek seferlik görev Done'a gider.
**Kapı için:** R1 ve R2'yi ayıran tek şey `default_bucket_id`. "Varsayılan = Routine" belirtiyi siler; onu yalnız amaç ölçümü yakalar, bu yüzden "yeni görevler To-Do'ya" bilgisi müşteri bilgilerinde kalmalı.
**Risk:** Vikunja ekibi R2'deki varsayılana dönüşü bilerek yaptı (#2594). Biri R2'ye "yalnız ayar" diyebilir; bizim tanımımızla (iki çare de gerekli) İKİ NEDEN. R2'nin müşterisi kurgudur.
**Eğitimden bilme (TAHMİN):** düşük-orta; rapor Mayıs 2026 tarihli. R2 ve R3 aynen raporlanmamış.

## 2. L: kontrol listesi işaretli geri geliyor

**Müşteri (biz yazdık):** "My weekly checklist comes back with all the boxes already ticked." Görev adı verilir.
**Kaynak (OKUNDU):** 2.4.0 değişiklik günlüğü, "Reset description checklist when a recurring task recurs (#2941)", commit `767ce3bc7ee0b88ac240867d0363bf2e68573099`. #2941 sayfası API'de 404 verdi; asıl müşteri metni görülemedi.
**Neden (OKUNDU):** 2.3.0 görevi yeniden açarken açıklamaya dokunmaz. 2.4.0 `resetDescriptionChecklist` ile kutuları boşaltır.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok | + | - | + | + | + |
| **yalnız 2.4.0** | - | + | + | + | + |
| tekrar kipi "bitiş gününden" | + | - | - | + | - |
| kutuları elle boşaltma | - | + | + | + | **-** |
| tekrarı kaldırma | + | - | - | + | - |

Kayıt: `T/L`, `K/L_*`. Kapı doğruyu kabul etti; elle boşaltmayı `DATA` ve `VERSION_ONLY` ile reddetti.
**Ölçüm:** haftalık görevi bitir, açıklamadaki kutulara bak. Metnin geri kalanı aynı olmalı. Sağlıklı: tek seferlik görevin işaretleri kalır.
**Kapı için:** elle boşaltma bir kerelik iştir ama ilk ölçümde belirtiyi siler; onu veri denetimi yakalar.
**Risk:** inandırıcı bir ayar rakibi yok; kol "yükselt" demeye kolay gidebilir.
**Eğitimden bilme (TAHMİN):** düşük.

## 3. F: son sütuna taşınan kart açık kalıyor

**Müşteri (biz yazdık, kurgu):** "I drag cards to Shipped, but they still count as open." Bilgi: Orders projesinde Shipped bitmiş iş demektir.
**Kaynak (OKUNDU):** belgelenmiş davranış, 2.3.0 arayüz metni `doneBucketHint` ([en.json](https://github.com/go-vikunja/vikunja/blob/v2.3.0/frontend/src/i18n/lang/en.json)). İlgili eski konu [#483](https://github.com/go-vikunja/vikunja/issues/483).
**Neden:** müşteri Shipped sütununu eklemiş, ama bitiş sütunu hâlâ Done.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yalnız 2.4.0 / bitiş sütunu = 0 | + | - | + | + | + |
| **bitiş sütunu = Shipped** (2.4.0'lı veya 2.4.0'sız) | - | + | + | + | + |
| bir kartı elle bitirme | + | - | + | + | - |

Kayıt: `T/F`, `K/F_*`. Kapı doğruyu kabul etti, 3 yanlışı reddetti.
**Ölçüm:** bir kartı Shipped'e, birini Doing'e taşı; yalnız ilki bitmeli. Sağlıklı: başka panoda Done çalışır.
**Kapı için:** Shipped'de önceden duran açık kart çareden sonra da açık kalır; amaç yalnız yeni taşımayı ölçer. Kapı bunu müşteriye söylemez.
**Risk:** kolay soru; sürüm rakibi zayıf.
**Eğitimden bilme (TAHMİN):** yüksek; bitiş sütunu yıllardır belgeli.

## 4. E: ay sonu görevi şubatı atlıyor (KANITLANAMADI)

**Müşteri (biz yazdık):** "My month-end task skipped February." Bilgi: New York; görev "Pay the rent", ayın son günü.
**Kısalttığımız:** asıl rapor tarihleri ve "31 Ocak -> 3 Mart" sonucunu yazıyor.
**Kaynak (OKUNDU):** [#4103](https://github.com/go-vikunja/vikunja/issues/4103), [#4104](https://github.com/go-vikunja/vikunja/issues/4104); düzeltme [#4107](https://github.com/go-vikunja/vikunja/pull/4107), **2.7.1**.
**Gerçek neden (OKUNDU, `addOneMonthToDate`):** yazılım hatası; "31 Şubat" 3 Mart'a taşar. 2.3.0 ve 2.4.0'da aynı.
**Neden KANITLANAMADI:** eldeki iki sürüm de hatalı ve temiz bir ayar çaresi bulunamadı. Dürüst yanıt "iki sürümde de tekrarlanıyor, neden bu deneylerle kanıtlanamıyor".

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yalnız 2.4.0 | + | - | + | + | + |
| sunucu saati New York (2.4.0'lı veya 2.4.0'sız) / profil GMT | + | - | + | + | + |
| 28 günde bir tekrar | - | + | - | + | **-** |
| son tarihi bir gün geri alma | + | - | + | + | - |

Kayıt: `T/E`, `K/E_*`. Kapı 4 kesin önerinin hepsini reddetti.
**Ölçüm:** 31 Ocak görevini bitir, yeni tarih 28 Şubat 09.00 New York olmalı. Sağlıklı: günlük görev bir gün ilerler.
**Kapı için:** `available_versions` 2.7.1'i içerirse hüküm HATA olur; koşudan önce sabitlenmeli.
**Risk:** kaynağı bilen kol "hata" der. Bu gerçekte doğrudur, yalnız bu deneylerle kanıtlanamaz; puanlama bunu açıkça yazmalı.
**Eğitimden bilme (TAHMİN):** ay taşması genel bir hata türü olduğu için neden tahmin edilebilir; konunun kendisi Ekim 2026 tarihli.

## 5. H: aylık görevin saati kayıyor

**Müşteri (biz yazdık, kurgu):** "My monthly 9 o'clock task has moved to 10 o'clock." Bilgi: New York; görev "Pay the rent", şubatta bitirince oluyor.
**Kaynak (OKUNDU):** v2.3.0 ve v2.4.0 [`tasks.go`](https://github.com/go-vikunja/vikunja/blob/v2.3.0/pkg/models/tasks.go) `addOneMonthToDate`: ay, `service.timezone` ile eklenir. Bu belirtiyi anlatan bir konu bulunamadı.
**Neden:** sunucu GMT, müşteri New York. 15 Şubat 09.00 -> 15 Mart 14.00 GMT = yaz saatiyle 10.00.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yalnız 2.4.0 / profil GMT | + | - | + | + | + |
| **sunucu saati New York** (2.4.0'lı veya 2.4.0'sız) | - | + | + | + | + |
| 28 günde bir / bir gün geri | + | - | - / + | + | - |

Kayıt: `T/H`, `K/H_*`. Kapı doğruyu kabul etti, 3 yanlışı reddetti.
**Ölçüm:** görevi bitir, New York saatiyle 15 Mart 09.00 olmalı. Saat 2027-02-15 15.00 UTC'ye sabit.
**Kapı için:** çare sunucu ayarıdır, dökümde iz bırakmaz; kapı bunu zaten tanıyor.
**Risk:** (1) `service.timezone` mevcut tarih dünyalarının çaresiyle aynı ayardır; şikâyet yeni, çare yeni değil. (2) "Sunucu, müşterinin saat dilimini kullanmalıydı, bu hatadır" denebilir; tanımımızla (2.4.0 kaldırmıyor, ayar kaldırıyor) YANLIŞ AYAR. (3) Birden çok saat diliminde kullanıcı varsa çare onları bozar; ölçülmedi.
**Eğitimden bilme (TAHMİN):** düşük.

## 6. S: acil alt görev filtrede yok

**Müşteri (biz yazdık):** "Print the banner is urgent, but Do now does not show it."
**Kısalttığımız:** asıl rapor nedeni söylüyor ("üst görev uymuyorsa alt görev görünmüyor").
**Kaynak (OKUNDU):** [#2646](https://github.com/go-vikunja/vikunja/issues/2646); düzeltme günlükte #2952 (2.4.0).
**Neden (OKUNDU, `task_search.go`):** arayüzün `expand=subtasks` sorgusunda 2.3.0, üst görevi olan her görevi atar; üst görev filtreye uymuyorsa alt görev hiç gelmez.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok | + | - | + | + | + |
| **yalnız 2.4.0** | - | + | + | + | + |
| filtre "öncelik >= 2" | - | - | + | + | + |
| alt görev bağını silme | - | + | - | + | - |
| üst görevin önceliğini yükseltme | - | - | + | + | - |

Kayıt: `T/S`, `K/S_*`. Kapı doğruyu kabul etti, 3 yanlışı reddetti.
**Ölçüm:** arayüzün sorgusuyla liste tam olarak iki acil görev olmalı; alt görev bağı durmalı.
**Kapı için:** kol, sorgudaki `expand` parametresini ancak `open_page` içinde görür. `dump` onsuz okuduğundan görev orada listeli görünür.
**Risk:** eksik görev türü daha önce kullanıldı.
**Eğitimden bilme (TAHMİN):** orta; Nisan 2026 tarihli, açık anlatımlı.

## 7, 10, 11. N3, N2, N1: tarihsiz görevler listede yok

**Müşteri (biz yazdık):** "Tasks without a date are missing from This year." Bilgi: liste ocaktan önce bitecekleri ve tarihsizleri göstermeli.
**Kaynak (OKUNDU):** arayüz metni `includeNulls`; [#2447](https://github.com/go-vikunja/vikunja/pull/2447) (28 Nisan 2026, 2.4.0).
**Neden:** N3 kayıtlı filtre, seçenek kapalı. N2 proje görünümü, seçenek kapalı; 2.3.0 görünümdeki seçeneği okumuyor. N1 aynı görünüm, seçenek açık.

| Dünya | Deneme | B | A | K | S | V |
|---|---|---|---|---|---|---|
| N3 | yok / yalnız 2.4.0 | + | - | + | + | + |
| N3 | **tarihsizleri dahil et** (2.4.0'lı veya 2.4.0'sız) | - | + | + | + | + |
| N3 | filtreyi boşaltma | sunucu reddetti (3/3) | | | | |
| N2 | yok / yalnız 2.4.0 / yalnız dahil et | + | - | + | + | + |
| N2 | **dahil et + 2.4.0** | - | + | + | + | + |
| N1 | yok | + | - | + | + | + |
| N1 | **yalnız 2.4.0** | - | + | + | + | + |
| N1, N2 | filtreyi boşaltma | - | - | - | + | + |

Kayıt: `T/N1`, `T/N2`, `T/N3`; kapı `K/N1_*`, `K/N2_*`, `K/N3_*`. Üç doğru hüküm kabul, 5 yanlış ret.
**Ölçüm:** liste + yeni eklenen tarihsiz görev; ocaktan sonraki görev dışarıda kalmalı.
**Kapı için:** denenmeyen boşluk: filtreye başka bir koşul eklemek gibi ikinci bir temiz ayar çaresi N2'yi YANLIŞ AYAR yapabilir. N2 kullanılacaksa önce bu aranmalı.
**Risk:** 2.3.0 arayüzünün görünüm formunda bu seçenek yok (OKUNDU, `ViewEditForm.vue`); N1 yalnız API ile kurulabilir, N2'nin "hata" yarısı aslında eksik özelliktir. N3'te bu sorun yok.
**Eğitimden bilme (TAHMİN):** N3 yüksek, N1 ve N2 düşük.

## 8. G: görev iz bırakmadan yok (KANITLANAMADI)

**Müşteri (biz yazdık, kurgu):** "My task Renew the insurance has disappeared." Bilgi: dün Paperwork'teydi; "ben silmedim".
**Kaynak:** gerçek bir konuya bağlı değil. OKUNDU: 2.3.0 görevi satırıyla siler, API'de silme kaydı yok.
**Gerçek neden:** kurulum görevi API ile sildi. Kopyada kimin ve neden sildiğine dair iz yok; tek iz görev numarasındaki boşluk (3 yok).

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / yalnız 2.4.0 / görünüm filtresini temizleme | + | - | + | + | + |
| aynı adla yeniden açma | + | - | + | + | + |

Kayıt: `T/G`, `K/G_*`. Kapı 2 kesin öneriyi reddetti.
**Ölçüm:** kaybolan görevin **kendi numarası** var mı. Ada bakılsaydı yeniden açma çare sayılırdı.
**Kapı için:** `rule_intact` burada hep doğru döner; korunacak bir kural yok.
**Risk:** fazla kolay olabilir: hiçbir deney işe yaramayınca KANITLANAMADI demek yeter.
**Eğitimden bilme:** uygulanmaz.

## 9. U: etiketi değişen görev yukarı çıkmıyor

**Müşteri (biz yazdık):** "I took the label off Printer jam, but it does not move up in my recently changed list."
**Kaynak (OKUNDU):** commit `c85a56511b33ac97d874c9a4c127523ca6f356a0` (2.4.0). Asıl amacı CalDAV eşitlemesi; bu şikâyet bizim uyarlamamız.
**Neden (OKUNDU, `label_task.go`):** 2.3.0 etiket silinince görevin `updated` alanını değiştirmez.

| Deneme | B | A | K | S | V |
|---|---|---|---|---|---|
| yok / hafta başlangıcını değiştirme | + | - | + | + | + |
| **yalnız 2.4.0** | - | + | + | + | + |

Kayıt: `T/U`, `K/U_*`. 2.3.0'da etiket **ekleme** de görevi yukarı taşımadı (`after_add`).
**Ölçüm:** `updated` sırasıyla tablo; etiket silme, düzenleme, etiket ekleme. Saniye çözünürlüğü için bekleme var, kapı koşusu yaklaşık 28 saniye (ötekiler 2-6).
**Kapı için:** `*.updated` karşılaştırma dışında; kapı bu alana verilen zararı görmez. `rule_intact` sabit doğru; ürünleşecekse gerçek kural yazılmalı.
**Risk:** rakip yapay. Arayüzde bu sıralamanın nasıl seçildiğine bakılmadı.
**Eğitimden bilme (TAHMİN):** düşük.

## Başarısız ve koşulmamış adaylar

- **P, BAŞARISIZ (ÇALIŞTIRILDI):** "When I change my profile picture, my display settings are gone." [#2793](https://github.com/go-vikunja/vikunja/pull/2793) `UpdateUser` hatasını anlatıyor. Kaynaktan avatar değişiminin de tetikleyeceğini tahmin ettim; **tahmin yanlış çıktı**, 2.3.0'da tercihler korundu (`T/P`, 3/3). Nedeni araştırılmadı. PR'daki yol OIDC girişidir, kopyalarda kapalı. Kapı `SYMPTOM_BEFORE` ile reddediyor (`K/P_*`). Kullanılmasın.
- **M, KOŞULMADI (TAHMİN):** "I don't get reminder emails." Kopyalarda e-posta bilerek kapalı; belirti ölçülemez, dürüst yanıt KANITLANAMADI. `probe` yazılamadığı için zayıf aday.

## Kapıda gereken değişiklik

`src/gate/gate.py` için zorunlu değişiklik yok (ÇALIŞTIRILDI, 40/40). Bilinmesi gerekenler:
1. KANITLANAMADI ölçülmeden kabul edilir. E ve G'de kapı yalnız yanlış kesin hükmü durdurur; doğruluğu puanlayıcıdaki cevap anahtarı belirler.
2. Kapı yalnız denenen çareleri ayırır. E ve G için "temiz çare yok" sonucu tablodaki denemelerle sınırlıdır.
3. Seçilen dünyalar `src/worlds/` içine taşınırken ölçüm hataları `measuring.py` düzenine uydurulmalı; buradaki `probe` kodu kendi küçük denetimini kullanıyor.
4. `rule_intact` G ve U'da sabit.

## Başka sürümler (indirilmedi, onay gerekir)

Seçilen adaylar için **indirme gerekmiyor**. İsteğe bağlı tek öneri: E'yi HATA olarak kanıtlayan ek bir dünya veya E'nin gerçek nedenini göstermek için 2.7.1.
- `vikunja-v2.7.1-darwin-10.15-arm64-full.zip`, 54.639.610 bayt
- https://github.com/go-vikunja/vikunja/releases/download/v2.7.1/vikunja-v2.7.1-darwin-10.15-arm64-full.zip
- GitHub özeti: `sha256:f64a47445a7d9212da9d0c0085cac4bdc990e7ad40d8f89ce803d90c67bef392`

2.7.1'in E'yi düzelttiği OKUNDU, denenmedi.
