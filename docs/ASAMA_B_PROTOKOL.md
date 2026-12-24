# Aşama B: yeni dünyalarda sınama protokolü

24 Aralık 2026. Yeni dünyalar görülmeden yazıldı; `docs/yeni_dunyalar/` açılmadı. Eski sayılar OKUNDU (`runs/audit_stage4/recount.txt`); bütçe ve takvim TAHMİN. Yönlendirici ve C kolu henüz yazılmadı.

## 1. Soru ve devir kuralı
**Soru:** Yönlendirilmiş ürün, sabit tablodan (K1) daha çok doğru hüküm verirken kullanıcıya hiç yanlış kesin hüküm ulaştırmıyor mu?

**Devir (kod uygular):** Önce tablo koşar. Kapı tablonun kesin hükmünü kabul ederse koşu biter; başka her sonda (kapsam dışı, belirti kurulamadı, öneri reddedildi, bütçe doldu) model başlar. Kural yalnız kapının kabul kaydına bakar, doğru cevaba bakmaz. Model taze kopya ve kendi bütçesiyle başlar; devir nedeni ona verilmez. Altyapı hatası devir değildir.

**Kuralın sonucu:** Ürün, kesin cevaplı dünyada tablonun altına düşemez; yalnız KANITLANMADI dünyasında zarar verebilir. Bu yüzden küçük bir fark kanıt sayılmaz.

## 2. Sekiz yeni dünya
- **5:** tablonun üç şikâyet türü dışında, cevabı kesin; en az 2 YAZILIM HATASI, en az 2 YANLIŞ AYAR.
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
| **C** | T, sonra adil tek çağrı + kapı | 0 deney, 2 öneri, en çok 6 çağrı (fazlası yalnız biçim düzeltmesi) |

C ve Ü aynı modeli, vaka dökümünü, API notunu, gövde şemasını, çağrı kipini ve ret iletilerini alır.
- **Ü - T:** model aşamasının ürüne kattığı. **C - T:** araştırmadan, dökümü okuyup kapıya sormanın kattığı.
- **Ü - C:** araştırma paketinin (araç, deney, hipotez kaydı, fazla çağrı) kattığı; muhakemeyi tek başına ölçmez.
- **Kapısız kol yok:** C ve Ü'nün ilk önerileri "kapı olmasa kaç yanlış ulaşırdı?" sorusunu ek istek harcamadan yanıtlar.

**Ön koşul:** Eski dünyalardaki pilotta C'nin gövde isteyen bütün eylemleri dolu gövdeyle gelmeli. Yoksa Ü - C iddiası yapılmaz.

## 4. Bütçe (ücretsiz, `gemini-3.5-flash-lite`)
Ana koşu: Ü 24 x 15 = 363, C 24 x 4 = 96, tekrarlar 46; **yaklaşık 505 istek, 2 kota günü**, 8,4 milyon token. Eski dünyalarda en çok iki pilot turu: 190 istek, 1 gün. **Toplam yaklaşık 700 istek, 3 kota günü + 1 yedek.** Çağrı sınırları tümüyle dolarsa ana koşu 984 istek, 3 gündür. Günde 480'de durulur; hız dakikada en çok 15 (kod 12'de tutar).

## 5. Eşikler (sonuca göre değişmez)
| Ölçüt | Eşik |
|---|---|
| Ulaşan yanlış kesin hüküm, bütün kollar | 0 |
| Sahte çare kabulü | 0/24 (8 x 3); eski ikisi 0/6 |
| Kabul edilen koşuda istenmeyen veri değişikliği, bozulan sağlıklı örnek | 0 (kapının gördüğü veride) |
| Model çağıran koşunun Future AGI Cloud izi, API'den okunmuş | hepsi; hedef koşu koşu kayıtlı |
| **"Model tabloya değer katıyor"** | Ü, T'den **en az 8 koşu** fazla doğru **ve en az 3 dünyada** en az 2 koşu önde |
| **"Araştırmak tek çağrıdan iyi"** | Ü, C'den **en az 4 koşu** fazla doğru **ve en az 2 dünyada** en az 2 koşu önde; C hiçbir dünyada 2 koşu önde değil |

**Doğru** = hüküm doğru ve çare önceden yazılan listede. Çare listede yoksa "tartışmalı" diye ayrı sayılır, doğruya eklenmez. Ü en çok 18 koşu öne geçebilir (6 kesin dünya x 3); 3 dünya şartı başarının tek kolay dünyadan gelmesini önler. T'nin KANITLANMADI doğruları bedavadır; toplam onlarsız da verilir. Bu eşik, tutmayan eski 12/15 hedefinin yerine geçmez.

**Söylenemez:** Tekrarlar bağımsız değil, örnek 8 dünyadır. 3 dünyada 3 üstünlük rastlantıyla da çıkar (işaret testi p = 0,125). 8 dünyada 0 yanlış, %31'e kadar gerçek oranı dışlamaz (%95 üst sınır). Yüzde, anlamlılık, genelleme yazılmaz.

## 6. Önceden yazılmış kararlar
| Durum | Karar |
|---|---|
| Ü - T tutmadı | Ürün tablo + kapıdır; "ajan" denmez, sonuç olduğu gibi yazılır |
| Yalnız Ü - T tuttu | Model kalır, "araştırmak daha iyi" denmez. C de T'yi aynı eşikle geçtiyse ucuz olan C gönderilir |
| İkisi de tuttu | Ü gönderilir; "bu 8 dünyada" kaydıyla ajan denir |
| Yanlış hüküm veya sahte çare geçti | Koşular durur, kapı düzeltilir. Koşulmuş dünyalar artık görülmemiş sayılmaz; yeni kapı yeni dünya ister. Yetişmezse "0 yanlış" denmez, olay raporlanır |
| Dünya bozuk | Kol sonuçlarını görmeyen denetçi, bölüm 2 şartlarını modelsiz ölçerek karar verir. Dünya bütün kollardan çıkar, sonuç iki türlü yazılır, eşik düşmez. 6'dan az dünya veya hiç KANITLANMADI kalmazsa iddia yok |

Her tekrar turundan sonra yalnız yanlış kesin hüküm sayısı açılır.

## 7. Körlük ve donma
- **Dünya ajanı ve denetçisi** dünyaları görür; kol, istem, kapı değiştirmez.
- **Kol, araç, kapı ajanı ve denetçisi** `docs/yeni_dunyalar/`, yeni dünya kodu, testi ve cevaplarını açmaz. Eksik çıkarsa onlara yalnız genel gereksinim iletilir. API notunu resmi uç listesinden onlar genişletir.
- **Yönetici** yalnız sayı ve tür görür. **Sonuç denetçisi** koşular bitince her şeyi görür.
- Yalıtım yalnız talimatladır ve model hataları eğitimden biliyor olabilir; raporda yazılır.
- **Donmadan önce** `docs/analiz_k4.md` seçenek 1-4 uygulanabilir. Yalnız eski beş dünyada denenir, puanı kanıt sayılmaz; T orada yine 5/5 vermeli.
- **Donma:** kod, istem, dünya, cevap, sahte çare ve bu dosya tek commit, etiket `dondurma-2`. Sonra yalnız `runs/`, kota defteri ve `docs/DURUM.md` değişir. Altyapı için `src/` değişirse yeni etiketle bütün kollar baştan koşar, eskiler raporlanır; en çok bir kez. Model çıktısına bakıp davranış düzeltilmez.
- **Altyapı hatası** (503, ortam, kapı ölçümü, çökme) koşucunun durum koduyla belirlenir; yuva bir kez yinelenir, iki kayıt da kalır. Kota durması hak yakmaz. Biten koşu yinelenmez. Yine sonuç yoksa Ü'de "doğru değil" sayılır; C'de eksik varsa Ü - C iddiası yapılmaz.

## 8. Takvim
| Gün | İş |
|---|---|
| 24-25 Aralık | Onay, dünya seçimi, kol ve araç düzeltmeleri |
| 26-27 | Dünyaların modelsiz ölçümü; yönlendirici, C kolu; denetimler |
| 28 | Eski dünyalarda pilot, denetim, `dondurma-2` |
| 29-30, yedek 31 | Ana koşu (kota günü 11.00 TSİ'de başlar), bağımsız sayım |
| 1 Ocak | Rapor ve karar; iddialar kapanır |
| **2-5 Ocak** | **Yalnız arayüz, demo, teslim metni** |
| 6 Ocak | İç teslim |

**Kısma sırası:** 1) ikinci pilot; 2) donmadan önce 6 dünyaya inmek (4 dış, 1 iç, 1 KANITLANMADI; eşik aynı); 3) C kolu ve onunla araştırma iddiası. Kapı, sahte çareler, 3 tekrar, ham kayıt, denetim ve son 4 gün kısılmaz. Bulut izleri 14 günde silinir; ham kopya `runs/` altında kalır.

## Yalnız senin kararların
1. **Kapsam:** 8 dünya mı, 6 mı? Önerim 8.
2. **Model değer katmazsa:** "ajan" demeden tablo + kapı ile teslim mi, vazgeçmek mi? Önerim teslim. Kulvar 02'nin ajan şartı var mı bilmiyorum; önce kurallar okunmalı.
3. **Süre:** Test 1 Ocak akşamı bitmezse eksik iddialar düşürülüp teslim hazırlığına geçilsin mi? Önerim evet.
