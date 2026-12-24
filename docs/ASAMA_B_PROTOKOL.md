# Aşama B: yeni dünyalarda sınama protokolü (sürüm 2)

24 Aralık 2026, hiçbir Aşama B koşusu yapılmadan. Yeni dünyalar görülmeden yazıldı; `docs/yeni_dunyalar/` açılmadı. Eski sayılar OKUNDU (`runs/audit_stage4/recount.txt`); bütçe ve takvim TAHMİN.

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
- Şikâyet cevabı ele vermez. Ayrı denetçi GEÇTİ der.

## 3. Kollar (8 dünya x 3 tekrar = kol başına 24 koşu)
| Kol | İçerik | Model aşaması |
|---|---|---|
| **T** | Tablo + kapı; `k1.py`, `dondurma-1` ile aynı | yok |
| **Ü** | T, sonra araştıran ajan (düzeltilmiş K4) + kapı | 10 deney, 2 öneri, 25 çağrı |
| **C** | T, sonra araştırmasız kısa kol + kapı | 0 deney, 2 öneri, en çok 6 çağrı (fazlası yalnız biçim düzeltmesi) |

T aşaması her dünya ve tekrar için bir kez koşulur, üç kol onu paylaşır. C ve Ü aynı modeli, vaka dökümünü, API notunu, gövde şemasını, çağrı kipini ve ret iletilerini alır.
- **Ü - T:** model aşamasının ürüne kattığı. **C - T:** aynısı, araştırmasız.
- **Ü - C:** araştırma paketinin (araç, deney, hipotez kaydı, fazla çağrı) kattığı. Çağrı sayısı (25'e 6), token ve yalnız Ü'yü bağlayan çürütme kaydı da farkın içindedir; 'araştırmak' veya 'muhakeme' tek başına neden gösterilemez.
- **Kapısız kol yok:** C ve Ü'nün ilk önerileri "kapı olmasa kaç yanlış ulaşırdı?" sorusunu ek istek harcamadan yanıtlar.

**Ön koşul:** Eski dünyalarda tablo hepsini çözdüğü için pilotta yönlendirici kapatılır; Ü ve C'nin model aşaması doğrudan çalıştırılır. Yönlendirici ayrıca modelsiz testle sınanır. Pilotta C'nin gövde isteyen bütün eylemleri dolu gövdeyle gelmeli. Yoksa Ü - C iddiası yapılmaz.

## 4. Bütçe (ücretsiz, `gemini-3.5-flash-lite`)
Ana koşu: Ü 24 x 15,1 = 363, C 24 x 4 = 96, tekrarlar 46; **yaklaşık 505 istek, 2 kota günü**, tekrarlarla yaklaşık 9 milyon token. Eski dünyalarda en çok iki pilot turu: 190 istek, 1 gün. **Toplam yaklaşık 700 istek, 3 kota günü + 1 yedek.** Çağrı sınırları tümüyle dolarsa ana koşu 984 istek, 3 gündür. Günde 480'de durulur; hız dakikada en çok 15 (kod 12'de tutar). Token sınırı dakikada 250.000 (kod 200.000'de tutar); ajanda hızı bu belirler. 984, koşu başına yeniden deneme payı 5 iken geçerlidir.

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

Kapının kabul ettiği, hükmü doğru ama çaresi listede olmayan koşu 'tartışmalı'dır; doğru sayılmaz. Kolu bilmeyen dünya denetçisi çareyi modelsiz ölçer: geçerli değilse **ulaşan yanlış kesin hüküm** sayılır, geçerliyse tartışmalı kalır. Liste donmadan sonra genişletilmez. Karar çıkana kadar '0 yanlış' yazılmaz.

**Söylenemez:** Tekrarlar bağımsız değil, örnek 8 dünyadır. 3 dünyada 3 üstünlük rastlantıyla da çıkar (işaret testi p = 0,125). 8 dünyada 0 yanlış, %31'e kadar gerçek oranı dışlamaz (%95 üst sınır). Yüzde, anlamlılık, genelleme yazılmaz. Kapı her dünyada, cevabı bilen birinin elle yazdığı ölçümü kullanır. Sonuç, ölçümü hazır şikâyetler içindir; 'ürün herhangi bir yeni şikâyeti çözer' denemez. Yeni dünyalarda İKİ NEDEN sınanmadıysa bu da yazılır.

## 6. Önceden yazılmış kararlar
| Durum | Karar |
|---|---|
| Ü - T tutmadı (C - T tutsa bile) | **KULLANICI ONAYI BEKLİYOR:** ajan, tablonun kapsamadığı şikâyetler için üründe kalır, hükmü kapı verir. Üstünlük iddiası yapılmaz, ölçülen sonuç açıkça yazılır |
| Yalnız Ü - T tuttu | "Araştırma paketi daha iyi" denmez. Ü üründe kalır (**aynı onaya bağlı**); C'nin sonucu yanında yazılır |
| İkisi de tuttu | Ü gönderilir; "bu 8 dünyada" kaydıyla ajan denir |
| Yanlış hüküm veya sahte çare geçti | Koşular durur, kapı düzeltilir. Koşulmuş dünyalar artık görülmemiş sayılmaz; yeni kapı yeni dünya ister. Yetişmezse "0 yanlış" denmez, olay raporlanır |
| Dünya bozuk | Bozukluk incelemesini yalnız kol sonuçlarını görmemiş dünya denetçisi, yazılı gerekçeyle başlatabilir; ölçüt bölüm 2 şartlarıdır. Sonuç iki türlü yazılır; **bir iddia ancak iki sayımda da eşiği geçerse yapılır**. Çıkarılan dünyadaki yanlış kesin hüküm ve sahte çare kabulü yine sayılır. 6'dan az dünya veya hiç KANITLANMADI kalmazsa iddia yok |

Her tekrar turundan sonra bir betik yalnız 'yanlış kesin hüküm: var / yok' yazar. Son koşu bitene kadar kimse başka sonuç saymaz, ham kayıt okumaz.

## 7. Körlük ve donma
- **Dünya ajanı ve denetçisi** dünyaları görür; kol, istem, kapı değiştirmez.
- **Kol, araç, kapı ajanı ve denetçisi** `docs/yeni_dunyalar/`, yeni dünya kodu, testi ve cevaplarını açmaz. Eksik çıkarsa onlara yalnız genel gereksinim iletilir. API notunu resmi uç listesinden onlar genişletir.
- **Yönetici** yalnız sayı ve tür görür. **Sonuç denetçisi** koşular bitince her şeyi görür.
- Yalıtım yalnız talimatladır ve model hataları eğitimden biliyor olabilir; raporda yazılır.
- **Donmadan önce** `docs/analiz_k4.md` seçenek 1-4 uygulanabilir. Yalnız eski beş dünyada denenir, puanı kanıt sayılmaz; T orada yine 5/5 vermeli.
- **Donma:** Karar 2 kullanıcıdan yazılı cevap almadan ve bölüm 6'nın ilk iki satırı buna göre kesinleşmeden `dondurma-2` atılmaz; ana koşu başlamaz. Cevap sonradan değiştirilmez. kod, istem, dünya, cevap, sahte çare ve bu dosya tek commit, etiket `dondurma-2`. Sonra yalnız `runs/`, kota defteri ve `docs/DURUM.md` değişir. Altyapı için `src/` değişirse yeni etiketle bütün kollar baştan koşar, eskiler raporlanır; en çok bir kez. Baştan koşma kararı yalnız durum koduna dayanır, doğru sayıları açılmadan ve gerekçesi `docs/DURUM.md`'ye yazılarak verilir; sayılar açıldıktan sonra baştan koşulmaz. Model çıktısına bakıp davranış düzeltilmez.
- **Altyapı hatası** (503, ortam, kapı ölçümü, çökme) koşucunun durum koduyla belirlenir; yuva bir kez yinelenir, iki kayıt da kalır. Kota durması hak yakmaz. Biten koşu yinelenmez. Yine sonuç yoksa Ü'de "doğru değil" sayılır; C'de eksik varsa Ü - C iddiası yapılmaz.

## 8. Future AGI değerlendirmeleri (bonus)
Bonus üç kanıt ister: tam bir iz, küçük test kümesinde puanlar, bunlarla bulunup düzeltilen bir hata (OKUNDU: `docs/arastirma/yarisma_kurallari.md`).
- **Yalnız raporlama:** puanlar hüküm vermez; kapıyı, eşikleri, devri ve doğru sayımını etkilemez.
- **Puanlar:** önce eski dünyalardaki pilotta. Yeni dünyaların koşuları ancak doğru sayıları açıldıktan sonra puanlanır; cevaplar platforma daha önce konmaz.
- **Hata:** pilot izlerinde veya puanlarında bulunup donmadan önce düzeltilir; iz, düzeltme ve sonraki iz kaydedilir. Ham kayıttan bulunan eski hatalar "izle bulundu" diye sunulmaz. Böyle bir hata çıkmazsa bu kanıt iddia edilmez.
- **Yalnız ücretsiz plan.** Sınır dolarsa durulur.
- **Denetlenmeli (henüz bakılmadı):** ücretsiz planda değerlendirme var mı ve sınırı ne; kredi harcıyor mu; puanı hangi model veriyor ve bizim Gemini kotamızı kullanır mı; kodla yazılan ölçüt destekleniyor mu; sonuçlar API'den okunup `runs/` altına alınabiliyor mu.

## 9. Takvim
| Gün | İş |
|---|---|
| 24-25 Aralık | Dünya seçimi, kol ve araç düzeltmeleri; değerlendirme planının denetimi |
| 26-27 | Dünyaların modelsiz ölçümü; yönlendirici, C kolu; denetimler |
| 28 | Pilot ve değerlendirme puanları, izle bulunan hatanın düzeltilmesi, denetim, `dondurma-2` |
| 29-30, yedek 31 | Ana koşu (kota günü 11.00 TSİ'de başlar), bağımsız sayım |
| **31 Aralık 21.29 TSİ** | **Yarışma kaydı kapanır; kullanıcının işi** |
| 1 Ocak | Sayım, rapor, karar; akşam iddialar kapanır |
| **2-5 Ocak** | **Yalnız arayüz, demo, teslim metni** |
| 6 Ocak | İç teslim |
| **7 Ocak 21.29 TSİ** | **Resmî teslim sonu** |

**Kısma sırası:** 1) ikinci pilot; 2) 27 Aralık 20.00'de 8 dünya GEÇTİ almadıysa, donmadan önce 6 dünyaya inmek (4 dış, 1 iç, 1 KANITLANMADI; eşik aynı). Süre yine yetmezse kol değil **iddia** düşer. **C kolu**, kapı, sahte çareler, 3 tekrar, ham kayıt, denetim ve son 4 gün kısılmaz. Bulut izleri 14 günde silinir; ham kopya `runs/` altında kalır, ekran görüntüleri 5 Ocak'a kadar alınır.

## 10. Kullanıcı kararları
1. **KARARLAŞTI (24 Aralık):** 8 dünya.
2. **KULLANICI ONAYI BEKLİYOR:** Ü - T tutmazsa ajan, üstünlük iddiası olmadan ve ölçülen sonuç açıkça yazılarak üründe kalsın mı? Önerim evet: yarışma ajan istiyor. Önceki onay bu şart okunmadan verilmişti. Sürüm 1'deki "ucuz olan C gönderilir" kuralı da ajan şartıyla çeliştiği için bu onaya bağlandı.
3. **KARARLAŞTI (24 Aralık):** 1 Ocak akşamı bitmeyen test için eksik iddialar düşer, teslim hazırlığına geçilir.

## Değişiklik listesi
**24 Aralık 2026, sürüm 1 -> 2; hiçbir Aşama B koşusundan önce.** Denetim: `docs/denetim/asamaB_protokol.md` (KALDI).
- **B1:** "hep 2.4.0" tahmini eşiği geçemesin. **B2, B4, B7:** sonuç seçilemesin. **B3:** pilot modeli gerçekten çalıştırsın. **B5, B6, B8:** iddia ve "doğru" tanımı netleşsin.
- **Küçükler** uygulandı, iki farkla: "C kolu düşer" tetiği alınmadı (PLAN yasaklıyor); 984'ün yeniden deneme payı "çağrı" değil "koşu" başınadır (`batch.py`, `RESERVE_MARGIN`).
- **Yarışma kuralları:** karar 2 yeniden soruluyor; resmî tarihler ve bölüm 8 eklendi.
