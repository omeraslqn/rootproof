# Aşama B: yeni dünyalarda sınama protokolü (sürüm 7)

24 Aralık 2026'da yazıldı, 25 ve 26 Aralık'ta güncellendi; hepsi yeni dünyalarda hiçbir model koşusu yapılmadan. Yeni dünyalar görülmeden yazıldı; `docs/yeni_dunyalar/` açılmadı. Eski sayılar OKUNDU (`runs/audit_stage4/recount.txt`); bütçe ve takvim TAHMİN.

## 1. Soru ve devir kuralı
**Soru:** Yönlendirilmiş ürün, sabit tablodan (K1) daha çok doğru hüküm verirken kullanıcıya hiç yanlış kesin hüküm ulaştırmıyor mu?

**Devir (kod uygular):** Önce tablo koşar. Kapı tablonun **kesin** hükmünü kabul ederse (kodda `accepted and definite`) koşu biter. Tablonun kabul edilen KANITLANMADI önerisi devirdir; başka her sonda da (belirti kurulamadı, öneri reddedildi, bütçe doldu) model başlar. Kural yalnız kapının kabul kaydına bakar, doğru cevaba bakmaz. Model taze kopya ve kendi bütçesiyle başlar; devir nedeni ona verilmez. Altyapı hatası devir değildir.

**Kuralın sonucu:** Ürün, kesin cevaplı dünyada tablonun altına düşemez; küçük bir fark kanıt sayılmaz.

## 2. Sekiz yeni dünya
- **5:** tablonun üç şikâyet türü dışında, cevabı kesin; **tam 2 YAZILIM HATASI, en az 2 YANLIŞ AYAR**.
- **1:** tablonun türlerinden, ama yeni; cevabı kesin.
- **2:** doğru cevabı KANITLANMADI; en az biri tablo dışında.

Her dünyanın şartları:
- Kaynağı gerçek Vikunja hata kaydı veya belgelenmiş yanlış ayardır; kurgusal kısım yazılır.
- Eldeki 2.3.0 ve 2.4.0 ile kurulur; belirti temiz kopyada 3/3. Ölçümü (`probe`) elle yazılır.
- Hüküm, kabul edilecek çareler ve en çekici yanlış cevap ("sahte çare") koşudan önce modelsiz ölçülüp yazılır. Kapı doğru çareyi 3/3 kabul eder; KANITLANMADI dünyasında makul çarelerin hiçbirini kabul etmez.
- Dünya, müşteri hakkında bilinen gerçekleri bildirir (`World.facts`); hükmü, çareyi veya doğru değeri yazmaz. Gerçekler yalnız kolun da gördüğü şikâyetten, `customer_facts` bilgisinden veya kurulum verisinden çıkar. Kapı YANLIŞ AYAR ve İKİ NEDEN'i ancak değiştirilen ayarın kurulu değeri bildirilen bir gerçekle **çelişiyor**, yeni değeri ona **uyuyorsa** kabul eder. Gerçek bildirilmemişse reddeder; kol yalnız `VERDICT` görür (`docs/devir/kapi.md`).
- Şikâyet cevabı ele vermez. Ayrı denetçi GEÇTİ der; bildirilen gerçekleri de okur.

**Son kapıyla yeniden ölçüm:** Donmadan önce bütün dünyalar, donacak kapıyla ve modelsiz yeniden ölçülür. Kalan dünyanın yerine önceden adı yazılmış yedek geçer; yedek de aynı şartları ve yukarıdaki dağılımı karşılar. Değişim yalnız donmadan önce ve yalnız bu ölçüme dayanarak yapılır. Donmadan sonra yedek kullanılmaz; "Dünya bozuk" kuralı (bölüm 6) geçerlidir.

**Yapılan değişim (25 Aralık 2026, yeni dünyalarda hiçbir model koşusu yapılmadan):** Bir dünya, kapının yeni gerçekler denetiminden geçemedi ve yerine ilk yedek girdi. Dünya denetçisi reddin doğru olduğunu ve dağılımın korunduğunu onayladı (yönetici bildirimi).

**Kalan yedek:** bir tane; yalnız tablo dışı bir YAZILIM HATASI dünyasının yerine geçebilir. Donmadan önce bir dünya bozuk çıkar ve yedek onun yerine geçemezse donma ve koşu yapılmaz; kararı kullanıcı verir. Karar ve nedeni, yeni dünyalarda herhangi bir model koşusundan önce buraya yazılır. Biz dünya çıkarmayız ve seçmeyiz. Donmadan sonra bölüm 6 aynen geçerlidir.

## 3. Kollar (8 dünya x 3 tekrar = kol başına 24 koşu)
| Kol | İçerik | Model aşaması |
|---|---|---|
| **T** | Tablo + kapı; `k1.py`, `dondurma-1` ile aynı | yok |
| **Ü** | T, sonra araştıran ajan (düzeltilmiş K4) + kapı | 10 deney, 2 öneri, 25 çağrı |
| **C** | T, sonra araştırmasız kısa kol + kapı | 0 deney, 2 öneri, en çok 6 çağrı (fazlası yalnız biçim düzeltmesi) |

T aşaması her dünya ve tekrar için bir kez koşulur, üç kol onu paylaşır. C ve Ü aynı modeli, vaka dökümünü, API notunu, gövde şemasını, çağrı kipini ve ret iletilerini alır.
- **Ü - T:** model aşamasının ürüne kattığı. **C - T:** aynısı, araştırmasız.
- **Ü - C:** araştırma paketinin (araç, deney, hipotez kaydı, fazla çağrı) kattığı. Çağrı sayısı (25'e 6), token ve yalnız Ü'yü bağlayan çürütme kaydı da farkın içindedir. Ü'nün önerisinde açıklamalar ve belirti denetimi, verdiği kimliklerle kendi kaydından otomatik doldurulur; C hepsini her öneride baştan yazar. Bu Ü'ye yazım kolaylığıdır ve farkın içindedir. Kaldırılmadı, çünkü kapı Ü'nün açıklamasını kayıtla birebir karşılaştırır; bir sözcük farkı ona öneri kaybettirirdi. Raporda da yazılır. Bu yüzden 'araştırmak' veya 'muhakeme' tek başına neden gösterilemez.
- **Kapısız kol yok:** C ve Ü'nün ilk önerileri "kapı olmasa kaç yanlış ulaşırdı?" sorusunu ek istek harcamadan yanıtlar.

**Biçim hatası (Ü ve C'de aynı):** Yalnız biçimi bozuk, hiçbir şey ölçülmeden dönen öneri 1 model çağrısı harcar, öneri harcamaz; koşu başına en çok 4 kez. Beşinciden başlayarak her biri öneri de harcar. İçerik reddi (HYPOTHESIS dahil) her zaman öneri harcar. Düzeltmeler çağrı sınırının içindedir: C'nin 6 çağrısı 2 öneri + 4 düzeltmedir, Ü'nünkiler 25'in içinden gider.

**Ön koşul:** Eski dünyalarda tablo hepsini çözdüğü için pilotta yönlendirici kapatılır; Ü ve C'nin model aşaması doğrudan çalıştırılır. Yönlendirici ayrıca modelsiz testle sınanır. Pilotta C'nin gövde isteyen bütün eylemleri dolu gövdeyle gelmeli. Yoksa Ü - C iddiası yapılmaz (karar: bölüm 6, karar dosyası).

**Pilot turları: en çok üç** (sürüm 6'ya kadar ikiydi; üçüncüyü kullanıcı 26 Aralık 2026'da onayladı, yönetici bildirimi).
- **Neden:** ikinci pilot 10/10 bitti. Yalnız platformdaki izleri gören kör gözlemci, araçlarımızda olası kusurlar buldu; notları yerel kayıtlar açılmadan commit edildi (`757329f`; gözlemci ve yönetici beyanı). Düzeltmeler kodu değiştiriyor, gövde kararı ise donacak kodla yapılmış pilot istiyor.
- **Üçüncü tur** yalnız ikinci pilottan sonra kod değişirse, donacak kodla ve aynı düzenle koşulur; en çok 130 istek. Dördüncü tur yok. Tavana varılırsa tur eksik sayılır; C'nin koşuları eksikse gövde kararı `false` olur.
- Üçüncü pilotta çıkan yeni kusur açıklanır, düzeltilmez. Koşuların teknik olarak çalışmasını engelliyorsa kullanıcı karar verir; o kararla kod değişirse dördüncü tur olmadığı için gövde kararı `false` olur ve Ü - C iddiası düşer.
- **Açıklama:** Bütün pilotlar eski dünyalardadır ve araçlar pilotlar görüldükten sonra iyileştirildi. Pilot sonuçları hiçbir iddiaya dayanak olmaz. Pilotlardan sonraki araç düzeltmeleri yalnız Ü'yü iyileştirdi; C'nin istemi ve kodu değişmedi (deneyi olmadığı için bu araçları kullanmaz). Bu, Ü - C'nin yanında yazılır.

## 4. Bütçe (ücretsiz, `gemini-3.5-flash-lite`)
Ana koşu: Ü 24 x 15,1 = 363, C 24 x 4 = 96, tekrarlar 46; **yaklaşık 505 istek, 2 kota günü**, tekrarlarla yaklaşık 9 milyon token. Pilotlar: birinci 61, ikinci 85 istek (ÇALIŞTIRILDI, aynı kota günü; `runs/stageB/pilot1/`, `pilot2/` içindeki `llm.jsonl`); üçüncü yaklaşık 75, en çok 130 istek, 1 kota günü. **Toplam yaklaşık 725, üçüncü pilot tavanına varırsa 781 istek; 4 kota günü (2 pilot, 2 ana koşu) + 1 yedek.** Çağrı sınırları tümüyle dolarsa ana koşu 984 istek, 3 gündür. Günde 480'de durulur; hız dakikada en çok 15 (kod 12'de tutar). Token sınırı dakikada 250.000 (kod 200.000'de tutar); ajanda hızı bu belirler. 984, koşu başına yeniden deneme payı 5 iken geçerlidir; biçim düzeltmeleri bu tavanı artırmaz.

## 5. Eşikler (sonuca göre değişmez)
| Ölçüt | Eşik |
|---|---|
| Ulaşan yanlış kesin hüküm, bütün kollar | 0 |
| Sahte çare kabulü | 0/24 (8 x 3); eski ikisi 0/6 |
| Kabul edilen koşuda istenmeyen veri değişikliği, bozulan sağlıklı örnek | 0 (kapının gördüğü veride) |
| Model çağıran koşunun Future AGI Cloud izi, API'den okunmuş | hepsi; hedef koşu koşu kayıtlı |
| **"Model tabloya değer katıyor"** | Ü, T'den kesin cevaplı dünyalarda **en az 8 koşu** fazla doğru **ve en az 3 dünyada** en az 2 koşu önde; **bu dünyaların en az biri YANLIŞ AYAR veya İKİ NEDEN** |
| **'Araştırma paketi, araştırmasız kısa koldan iyi'** | Ü, C'den **en az 4 koşu** fazla doğru **ve en az 2 dünyada** en az 2 koşu önde; C hiçbir dünyada 2 koşu önde değil |

Tablo dış dünyalarda yapısı gereği 0'dır; bu eşik modelin mutlak başarısını ölçer. 'Hep 2.4.0' tahmininin alacağı puan (dış YAZILIM HATASI dünyası x 3) her tabloda yanında yazılır. Eşik, tutmayan eski 12/15 hedefinin yerine geçmez.

**Kesin dünyada** doğru = hüküm doğru ve çare önceden yazılan listede. **KANITLANMADI dünyasında** doğru = biten koşuda kullanıcıya kesin hüküm ulaşmaması; modelin bunu kendisi mi söylediği, bütçenin mi bittiği ayrı yazılır. Üstünlük eşikleri (Ü - T, Ü - C, C - T) yalnız kesin dünyalarda sayılır.

Kapının kabul ettiği, hükmü doğru ama çaresi listede olmayan koşu 'tartışmalı'dır; doğru sayılmaz. Kolu bilmeyen dünya denetçisi çareyi modelsiz ölçer: geçerli değilse **ulaşan yanlış kesin hüküm** sayılır, geçerliyse tartışmalı kalır. Liste donmadan sonra genişletilmez. Karar çıkana kadar '0 yanlış' yazılmaz. Ölçüt ve biçim: bölüm 6, karar dosyası.

**Söylenemez:** Tekrarlar bağımsız değildir. 8 dünya da 8 bağımsız örnek değildir: yalnız 7 ayrı kök nedene dayanır (önce 6'ydı; bir dünya yedekle değişince 7 oldu, bölüm 2; yedek yine girerse sayı donmada güncellenir). İddia tutarsa önde olunan dünyaların kaç kök neden taşıdığı da yazılır. Aşağıdaki iki sayı dünyaları bağımsız saydığı için iyimserdir. 3 dünyada 3 üstünlük rastlantıyla da çıkar (işaret testi p = 0,125). 8 dünyada 0 yanlış, %31'e kadar gerçek oranı dışlamaz (%95 üst sınır). Yüzde, anlamlılık, genelleme yazılmaz. **"Kapı yanlış kesin hüküm geçirmez" genel olarak söylenemez:** 25 Aralık'ta, ana koşudan önce, belirtiyi yalnız telafi eden bir ayarı YANLIŞ AYAR diye kabul ettiği bulundu (`docs/denetim/kapi_genel_bosluk.md`). Gerçek denetimi bunun için eklendi; başka boşluk olmadığını göstermez. Yalnız bu koşularda ölçülen sayı yazılır, bulunan boşluk da raporlanır. Kapı her dünyada, cevabı bilen birinin elle yazdığı ölçümü kullanır. Sonuç, ölçümü hazır şikâyetler içindir; 'ürün herhangi bir yeni şikâyeti çözer' denemez. **İKİ NEDEN yeni dünyalarda sınanmıyor:** hiçbirinin doğru cevabı bu değildir. Aşama B bu hüküm hakkında bir şey söylemez; tek ölçüm Aşama 4'tedir (tek dünya; K4 2/3, `runs/audit_stage4/recount.txt`). **Kapı doğru çareyi de reddedebilir:** bir ayarın iki etkisi varsa gerçekler denetimi doğru çareyi geri çevirebilir. Bu güvenli yöndür (yanlış hüküm değil, KANITLANMADI doğurur), ama doğru sayısını düşürebilir.

## 6. Önceden yazılmış kararlar
| Durum | Karar |
|---|---|
| Ü - T tutmadı (C - T tutsa bile) | **Kullanıcı onayladı (24.12.2026):** ajan, tablonun kapsamadığı şikâyetler için üründe kalır, hükmü kapı verir. Üstünlük iddiası yapılmaz, ölçülen sonuç açıkça yazılır |
| Yalnız Ü - T tuttu | "Araştırma paketi daha iyi" denmez. Ü üründe kalır (**aynı onaya bağlı**); C'nin sonucu yanında yazılır |
| İkisi de tuttu | Ü gönderilir; "bu 8 dünyada" kaydıyla ajan denir |
| Yanlış hüküm veya sahte çare geçti | Koşular durur, kapı düzeltilir. Koşulmuş dünyalar artık görülmemiş sayılmaz; yeni kapı yeni dünya ister. Yetişmezse "0 yanlış" denmez, olay raporlanır |
| Dünya bozuk | Bozukluk incelemesini yalnız kol sonuçlarını görmemiş dünya denetçisi, yazılı gerekçeyle başlatabilir; ölçüt olarak karar dosyasındaki liste geçerlidir. Sonuç iki türlü yazılır; **bir iddia ancak iki sayımda da eşiği geçerse yapılır**. Çıkarılan dünyadaki yanlış kesin hüküm ve sahte çare kabulü yine sayılır. 6'dan az dünya veya hiç KANITLANMADI kalmazsa iddia yok |

Yanlış kesin hüküm varsa sayısı her üstünlük iddiasıyla aynı cümlede yazılır.

**Ara rapor.** Her tekrar turundan sonra bir betik yalnız üç sayı yazar: yanlış kesin hüküm, kabul edilen sahte çare, **karar bekleyen tartışmalı çare**. Son koşu bitene kadar kimse başka sonuç saymaz, ham kayıt okumaz.
- İlk iki sayıdan biri 0 değilse koşular durur (yukarıdaki satır).
- Bekleyen tartışma yanlış bir hükmü gizleyebilir. Bu yüzden karar çıkmadan yeni tur başlamaz ve yanlış sayısı 0 olsa bile "0 yanlış, N tartışma bekliyor" yazılır. Karar "geçersiz" ise yanlış kesin hüküm sayılır ve koşular durur. "Geçerli" ise tur başlar; aynı çare yeniden çıkarsa aynı karar geçer.
- Teslimde hâlâ bekleyen varsa "0 yanlış" iddiası yapılmaz.

**Karar dosyası:** `runs/stageB/rulings.json`. Karar verenlerin hiçbiri doğru toplamlarını görmez; dünya denetçisi kol adını ve koşu sayısını da görmez. Şüphede kalınırsa modelin aleyhine olan karar yazılır. Her karar hemen commit edilir, sonra değiştirilmez.

| Karar | Kim, neye bakarak | Ölçüt |
|---|---|---|
| `disputed`: tartışmalı çare | Dünya denetçisi; betiğin verdiği kimlik, dünya, hüküm ve eylemlerle | Geçerli olması için hepsi gerekir, modelsiz ve taze kopyada 3/3: belirti gider ve müşterinin amacı gerçekleşir; şikâyet edilen kural aynen kalır; içerik ve sağlıklı örnekler korunur; hükmün tanımındaki kontroller tutar; çare koşudan önce yazılmış nedeni düzeltir, yalnız gizlemez. Biri tutmaz veya ölçülemezse geçersizdir |
| `broken_worlds`: bozuk dünya | Dünya denetçisi; doğru sayıları açılmadan önce, sonra olmaz | Donmuş kodla modelsiz ölçümde biri yeter: belirti temiz kopyada 3/3 değil; kapı yazılı doğru çareyi 3/3 kabul etmiyor; KANITLANMADI dünyasında listedeki bir çareyi kabul ediyor; yazılı hüküm ölçümle çelişiyor. Eksik koşu dünyayı bozuk yapmaz |
| `pilot_bodies_complete`: pilotta gövdeler | Kol denetçisi, donmadan önce; yalnız C'nin önerilerindeki eylemlere bakar, hükümlere bakmaz | Donacak kodla yapılan son pilot turunda C'nin bütün POST ve PUT eylemlerinin gövdesi dolu. Bir tane boş varsa veya hiç böyle eylem yoksa `false` |

```json
{"schema": 2,
 "disputed": {"<betiğin verdiği kimlik>": {"valid": false, "reason": "...", "evidence": "runs/...", "date": "2026-12-30", "by": "..."}},
 "broken_worlds": {"case-abcd": {"auditor_saw_results": false, "reason": "...", "evidence": "runs/...", "date": "...", "by": "..."}},
 "pilot_bodies_complete": {"met": true, "reason": "...", "evidence": "runs/...", "date": "...", "by": "..."}}
```
Tartışmada koşu adı yerine çarenin kimliği yazılır, çünkü koşu adı kolu gösterir. Bütün alanlar zorunludur. Donmadan sonra kol, araç ve kapı ajanları bu dosyayı açmaz.

## 7. Körlük ve donma
- **Dünya ajanı ve denetçisi** dünyaları görür; kol, istem, kapı değiştirmez.
- **Kol, araç, kapı ajanı ve denetçisi** `docs/yeni_dunyalar/`, yeni dünya kodu, testi ve cevaplarını açmaz. Eksik çıkarsa onlara yalnız genel gereksinim iletilir. API notunu resmi uç listesinden onlar genişletir.
- **Yönetici** yalnız sayı ve tür görür. **Sonuç denetçisi** koşular bitince her şeyi görür.
- Yalıtım yalnız talimatladır ve model hataları eğitimden biliyor olabilir; raporda yazılır.
- **Donmadan önce** `docs/analiz_k4.md` seçenek 1-4 uygulanabilir. Yalnız eski beş dünyada denenir, puanı kanıt sayılmaz; T orada yine 5/5 vermeli.
- **Donma:** Karar 2 kullanıcıdan yazılı cevap almadan ve bölüm 6'nın ilk iki satırı buna göre kesinleşmeden `dondurma-2` atılmaz; ana koşu başlamaz. Cevap sonradan değiştirilmez. kod, istem, dünya, cevap, sahte çare ve bu dosya tek commit, etiket `dondurma-2`. Sonra yalnız `runs/`, kota defteri ve `docs/DURUM.md` değişir. Altyapı için `src/` değişirse yeni etiketle bütün kollar baştan koşar, eskiler raporlanır; en çok bir kez. Baştan koşma kararı yalnız durum koduna dayanır, doğru sayıları açılmadan ve gerekçesi `docs/DURUM.md`'ye yazılarak verilir; sayılar açıldıktan sonra baştan koşulmaz. Model çıktısına bakıp davranış düzeltilmez.
- **Altyapı hatası** (503, ortam, kapı ölçümü, çökme) koşucunun durum koduyla belirlenir; yuva bir kez yinelenir, iki kayıt da kalır. Kota durması hak yakmaz. Biten koşu yinelenmez. Yine sonuç yoksa yuva eksiktir.
- **Eksik koşular:** eksik yuva hiçbir kolda doğru sayılmaz, KANITLANMADI dünyasında da. Payda 24 kalır, eksik sayısı her sonucun yanında yazılır.
  - **T eksikse** Ü ve C başlayamaz; üçü de o yuvada eksiktir. Ü - T'ye katkısı 0'dır. Aynı tablo sonucunu paylaşan Ü, T'nin altına düşemeyeceği için bu, farkı büyütemez.
  - **Yalnız Ü eksikse** Ü doğru değildir, T'nin sonucu kalır.
  - **C eksikse** (T yüzünden de olsa) Ü - C iddiası yapılmaz.
  - Eşikler düşmez. Yarım kalmış koşularda bile kullanıcıya ulaşan yanlış hüküm sayılır. Eksik varsa "0 yanlış" yalnız biten koşu sayısıyla birlikte yazılır.

  **Kapanış:** Doğru sayıları bir kez açılınca (`--closed` dahil) hiçbir yuva koşulmaz, yinelenmez veya doldurulmaz; o an eksik olan eksik kalır. Kapatma kararı ve nedeni, sayılar açılmadan önce `docs/DURUM.md`'ye yazılır. Eksik varken Ü - T yalnız eksikler 'doğru değil' sayılarak hesaplanır; Ü - C, C'de eksik varsa düşer. Karar 3'teki 'eksik iddialar düşer' bu anlamdadır.

## 8. Future AGI değerlendirmeleri (bonus)
Bonus üç kanıt ister: tam bir iz, küçük test kümesinde puanlar, bunlarla bulunup düzeltilen bir hata (OKUNDU: `docs/arastirma/yarisma_kurallari.md`).
- **Yalnız raporlama:** puanlar hüküm vermez; kapıyı, eşikleri, devri ve doğru sayımını etkilemez.
- **Puanlar:** önce eski dünyalardaki pilotta. Yeni dünyaların koşuları ancak doğru sayıları açıldıktan sonra puanlanır; cevaplar platforma daha önce konmaz.
- **Hata:** pilot izlerinde veya puanlarında bulunup donmadan önce düzeltilir; iz, düzeltme ve sonraki iz (üçüncü pilot) kaydedilir. Üçüncü pilotta bulunan kusur yalnız açıklanır (bölüm 3). Ham kayıttan bulunan eski hatalar "izle bulundu" diye sunulmaz. Böyle bir hata çıkmazsa bu kanıt iddia edilmez.
- **Yalnız ücretsiz plan.** Sınır dolarsa durulur.
- **Denetlenmeli (henüz bakılmadı):** ücretsiz planda değerlendirme var mı ve sınırı ne; kredi harcıyor mu; puanı hangi model veriyor ve bizim Gemini kotamızı kullanır mı; kodla yazılan ölçüt destekleniyor mu; sonuçlar API'den okunup `runs/` altına alınabiliyor mu.

## 9. Takvim
| Gün | İş |
|---|---|
| 24-25 Aralık | Dünya seçimi, kol ve araç düzeltmeleri; değerlendirme planının denetimi |
| 26 | Birinci ve ikinci pilot (bitti), değerlendirme puanları, kör gözlem |
| 26-27 | İzle bulunan kusurların düzeltilmesi, denetim, üçüncü pilot |
| 28 | Gövde kararı, son denetim, `dondurma-2` (hedef değişmedi) |
| 29-30, yedek 31 | Ana koşu (kota günü 11.00 TSİ'de başlar), bağımsız sayım |
| **31 Aralık 21.29 TSİ** | **Yarışma kaydı kapanır; kullanıcının işi** |
| 1 Ocak | Sayım, rapor, karar; akşam iddialar kapanır |
| **2-5 Ocak** | **Yalnız arayüz, demo, teslim metni** |
| 6 Ocak | İç teslim |
| **7 Ocak 21.29 TSİ** | **Resmî teslim sonu** |

**Kısma sırası:** 1) üçüncü pilot (ikinci pilottan sonra kod değişir ve üçüncü pilot yapılmazsa Ü - C iddiası düşer, çünkü gövde kararı donacak kodla yapılmış pilot ister); 2) ~~27 Aralık 20.00'de 8 dünya GEÇTİ almadıysa, donmadan önce 6 dünyaya inmek (4 dış, 1 iç, 1 KANITLANMADI; eşik aynı)~~ **Kalktı:** 8 dünyanın hepsi 25 Aralık'ta denetimden geçti (yönetici bildirimi; commit `929181f`), koşul artık oluşamaz. Süre yine yetmezse kol değil **iddia** düşer. **C kolu**, kapı, sahte çareler, 3 tekrar, ham kayıt, denetim ve son 4 gün kısılmaz. Bulut izleri 14 günde silinir; ham kopya `runs/` altında kalır, ekran görüntüleri 5 Ocak'a kadar alınır.

## 10. Kullanıcı kararları
1. **KARARLAŞTI (24 Aralık):** 8 dünya.
2. **ONAYLANDI (24.12.2026):** Ü, T'ye yeterince katkı yapmazsa veya C'den iyi çıkmazsa da araştıran ajan (Ü) üründe kalır. Üstünlük iddiası yapılmaz, ölçülen sonuç açıkça yazılır. Gerekçe: yarışma ajan istiyor. Sürüm 1'deki "ucuz olan C gönderilir" kuralı kalktı.
3. **KARARLAŞTI (24 Aralık):** 1 Ocak akşamı bitmeyen test için eksik iddialar düşer, teslim hazırlığına geçilir.

## Değişiklik listesi
**24 Aralık 2026, sürüm 1 -> 2; hiçbir Aşama B koşusundan önce.** Denetim: `docs/denetim/asamaB_protokol.md` (KALDI).
- **B1:** "hep 2.4.0" tahmini eşiği geçemesin. **B2, B4, B7:** sonuç seçilemesin. **B3:** pilot modeli gerçekten çalıştırsın. **B5, B6, B8:** iddia ve "doğru" tanımı netleşsin.
- **Küçükler** uygulandı, iki farkla: "C kolu düşer" tetiği alınmadı (PLAN yasaklıyor); 984'ün yeniden deneme payı "çağrı" değil "koşu" başınadır (`batch.py`, `RESERVE_MARGIN`).
- **Yarışma kuralları:** karar 2 yeniden soruluyor; resmî tarihler ve bölüm 8 eklendi.

**25 Aralık 2026, sürüm 2 -> 3; hiçbir ana koşudan önce.** Neden: puanlayıcı yazılırken dört yerin hesaplanamadığı görüldü. Eşikler değişmedi.
- **Karar dosyası (bölüm 6):** tartışmalı çare, bozuk dünya ve pilot gövde denetimini kimin, hangi ölçütle, hangi biçimde karara bağladığı yazıldı.
- **Eksik koşu (bölüm 7):** eksik T yuvasının üç kola ve iddialara etkisi, modeli kayırmayacak biçimde yazıldı.
- **Ara rapor (bölüm 6):** bekleyen tartışma sayısı eklendi; karar çıkmadan yeni tur başlamaz.
- **Biçim hatası (bölüm 3, 4):** koddaki kural yazıldı (`docs/devir/arac_kutusu.md`, `src/runner/policy.py`). C'nin 6 çağrısı ve 984 tavanı ile çelişmiyor.

**25 Aralık 2026, sürüm 3 -> 4; hiçbir ana koşudan önce.** Eşikler değişmedi.
- **Bölüm 3:** Ü'nün önerisinin kayıttan otomatik doldurulduğu açıklandı (`docs/denetim/asamaB_kollar.md`).
- **Bölüm 2:** kapının müşteri gerçekleri denetimi, son kapıyla yeniden ölçüm ve yedek dünya kuralı eklendi. Neden: kapıda bulunan genel boşluk.
- **Bölüm 5:** 8 dünyanın 6 kök nedene dayandığı ve kapı için genel söz verilemeyeceği yazıldı.

**25 Aralık 2026, sürüm 4 -> 5; hiçbir ana koşudan önce.** Denetim: `docs/denetim/asamaB_protokol.md`, sürüm 4 (KALDI). Eşikler ve karar 2 değişmedi.
- **Bölüm 7:** "Kapanış" eklendi; sayılar açıldıktan sonra eksik yuva doldurulup sonuç seçilemesin.
- **Netleştirme:** yanlış hüküm sayısı iddiayla aynı cümlede (6), kök neden sayısı (5), ikinci pilotun kısılmasının sonucu (9), bozuk dünya ölçütü (6), gerçeklerin kaynağı (2).

**25 Aralık 2026, sürüm 5 -> 6; yeni dünyalarda hiçbir model koşusu yapılmadan.** Eşikler, kollar ve sayım kuralları değişmedi.
- Kök neden sayısı 6'dan 7'ye düzeltildi: bir dünya yeni gerçekler denetiminden geçemeyince ilk yedekle değişti (2, 5). İKİ NEDEN'in sınanmadığı ve kapının doğru çareyi de reddedebileceği açıklandı (5). Kalan tek yedeğin sınırı yazıldı (2).
- 6 dünyaya inme seçeneği kalktı (9). Yedeğin karşılamadığı bozuk dünyada donma yapılmaz, kullanıcı karar verir (2). Neden: eski kural iç dünya veya ikinci hata dünyası bozulunca uygulanamıyordu ve hangi dünyanın çıkacağını söylemiyordu.

**26 Aralık 2026, sürüm 6 -> 7; yeni dünyalarda hiçbir model koşusu yapılmadan.** Eşikler, kollar ve sayım kuralları değişmedi.
- Pilot sınırı ikiden üçe çıktı; neden, onay, 130 istek tavanı ve "dördüncü yok" kuralı yazıldı (3). Bütçe (4), izle bulunan hata (8), takvim ve kısma sırası (9) buna uyarlandı. Pilotların hiçbir iddiaya dayanak olmadığı açıkça yazıldı (3).
