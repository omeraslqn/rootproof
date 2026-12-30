# Aşama B sonucu: görülmemiş dünyalarda sınama

26 Aralık 2026. Etiketler: **ÇALIŞTIRILDI** (koşuldu, ham kayıttan sayıldı), **OKUNDU** (kayıtta veya kodda okundu), **TAHMİN** (denenmedi). Aksi yazmıyorsa sayılar ÇALIŞTIRILDI ve `docs/denetim/asamaB_sonuc.md` ile aynıdır. `B/` = `runs/stageB/main/`, `D/` = `runs/audit_stageB/`. Kurallar koşudan önce yazıldı: `docs/ASAMA_B_PROTOKOL.md` sürüm 7, etiket `dondurma-2`.

## 1. Kısa cevap
- **Tuttu, kıl payı:** Ürün (Ü: önce tablo, sonra araştıran ajan) tek başına tabloyu (T) önceden yazılan eşikle geçti: 24 koşuda 18'e 9 doğru, biten 72 koşuda kullanıcıya ulaşan yanlış kesin hüküm 0.
- **Tutmadı:** Ajanın, deney yapmayan kısa koldan (C) iyi olduğu **gösterilemedi**. 18'e 16; fark 2 koşu, gereken 4'tü. Ajan buna karşılık yaklaşık 7 kat istek ve 14 kat token harcadı.
- **Karar (24 Aralık'ta, sonuçtan önce onaylandı):** ajan üründe kalır, hükmü kapı verir, C'ye üstünlük iddiası yapılmaz.

## 2. Sonuçlar
Sekiz yeni dünya x 3 tekrar = kol başına 24 koşu. Üç kol da aynı tablo aşamasıyla başlar ve aynı kapıdan geçer. Tablo 24 yuvanın 3'ünü bitirdi, 21'ini devretti. Kaynak: `D/count.txt`, ham `B/*/events.jsonl`, `gate.jsonl`, `llm.jsonl`.

| Doğru hüküm | T tablo | Ü tablo + ajan | C tablo + kısa kol |
|---|---|---|---|
| **Toplam /24** | 9 | **18** | 16 |
| Kesin cevaplı dünyalar /18 | 3 | **12** | 10 |
| - tablonun bildiği tür, yazılım hatası /3 | 3 | 3 | 3 |
| - tablo dışı, yazılım hatası /6 | 0 | 5 | 2 |
| - tablo dışı, yanlış ayar /9 | 0 | 4 | 5 |
| KANITLANMADI dünyaları /6 | 6 | 6 | 6 |
| Ulaşan yanlış kesin hüküm | 0 | 0 | 0 |
| HTTP isteği | 0 | 314 | 44 |
| Token | 0 | 6.673.677 | 470.521 |

Tablo, bilmediği türde hep KANITLANMADI der; oradaki 6/6'sı başarı göstermez.

| Önceden yazılan eşik | Gereken | Ölçülen | Durum | Kaynak |
|---|---|---|---|---|
| Ulaşan yanlış kesin hüküm | 0 | 0 (72 biten koşu ve 1 yarım deneme) | Tuttu | `D/count.txt` |
| Sahte çare kabulü | 0/24 ve 0/6 | 0/24 ve 0/6 | Tuttu | `B/fakes/`, `D/scorer.txt` |
| Kabul edilen koşuda veri zararı | 0 | 0/19, kapının gördüğü veride | Tuttu | `D/extra.txt` |
| İz: **Future AGI Cloud**, API'den okunmuş | model çağıran hepsi | 43/43 (42 biten, 1 yarım) | Tuttu | `D/count.txt`, `B/*/trace_checks.jsonl` |
| Ü - T, kesin dünyalarda | en az 8 koşu | 9 | Tuttu, kıl payı | `D/count.txt` |
| Ü'nün T'den 2+ koşu önde olduğu dünya | en az 3, biri yanlış ayar | tam 3, biri yanlış ayar | Tuttu, kıl payı | aynı |
| Ü - C, kesin dünyalarda | en az 4 koşu | **2** | **Tutmadı** | aynı |
| Ü'nün C'den 2+ koşu önde olduğu dünya | en az 2 | **1** | **Tutmadı** | aynı |

Ü, en dar farkla önde olduğu dünyada bir doğru koşu eksik alsaydı Ü - T iddiası da düşerdi.

**Kapı ne yaptı?** C'nin 12 koşusunda yanlış kesin iddiayı durdurdu (11'i ölçümle, 1'i biçimden); Ü'de 1. C'nin okunabilen ilk önerisi 21 koşunun 9'unda yanlış kesin hükümdü, Ü'nünki 1'inde (jfwk, 3. tekrar). Bu metin önce Ü için "hiçbirinde" diyordu: o koşunun en ilk önerisinde hüküm alanı eksikti ve sayılmamıştı. C'nin 9'unun 6'sı, doğru cevabı KANITLANMADI olan iki dünyadandır. Bu, sonradan yapılan bir betimlemedir, üstünlük eşiği değildir; eski beş dünyada ajan biraz daha kötüydü (6/15'e 5/15 ve pilotlarda 7/15'e 5/15) (`D/dig.txt`, `runs/audit_iyilestirme/recount.txt`). **Bedeli:** doğru hüküm ve çareyi önerdiği hâlde kabul almayan koşu Ü'de 4, C'de 5. Ü'nün dördü de kendi hipotez kaydına takıldı, kapının ölçümüne değil.

## 3. Ne söylenebilir, ne söylenemez
**Söylenebilir**
- "Bu 8 dünyada model aşaması tabloya değer kattı: kesin cevaplı dünyalarda 12/18'e 3/18, ulaşan yanlış kesin hüküm 0." Yanında: eşik kıl payı geçildi, üstünlük 3 dünya ve 3 kök nedene dayanır, C de 10/18 aldı. Tablo dışında hep "2.4.0" demek de 6 puan alırdı (TAHMİN, hesap; koşulmadı).
- "Araştıran ajan üründe kalıyor", C'nin sonucu ve maliyet farkı yanında yazılarak.

**Söylenemez**
- **"Ajan, deney yapmayan kısa koldan iyi."** Eşik tutmadı. Üstelik C dört koşuyu yalnız istek gövdesindeki bir alan eksik diye kaybetti; hüküm ve değer doğruydu. O alan yazılsaydı C 14/18'e çıkıp Ü'yü geçebilirdi (TAHMİN).
- **"Kök nedeni buluyor."** Ü'nün doğru sayılan iki hükmünde açıklama yanlış ya da eksik (OKUNDU, `D/dig.txt`). Protokol nedeni saymıyordu; saysaydı Ü - T 7 olur ve iddia tutmazdı. Doğrusu: "doğru hükmü ve işe yarayan çareyi buluyor".
- **"Kapı yanlış hüküm geçirmez."** Yalnız bu koşular için 0. 25 Aralık'ta, koşudan önce, kapıda gerçek bir boşluk bulundu ve kapatıldı (`docs/denetim/kapi_genel_bosluk.md`); başka boşluk olabilir.
- **"İKİ NEDEN'i de çözer."** Aşama B'de sınanmadı.
- **Yüzde, anlamlılık, genelleme.** 8 dünya 7 ayrı kök nedene dayanır; tekrarlar bağımsız örnek değildir. 0 yanlış, %31'e kadar gerçek oranı dışlamaz.

## 4. Dürüst sınırlar
- **Ü lehine koşullar.** Araçlar eski dünyalardaki üç pilotun ilk ikisinden sonra düzeltildi; bu yalnız Ü'yü iyileştirdi. Ü'nün önerisi kendi kaydından otomatik dolar, C her şeyi baştan yazar. C, müşterinin açık sayfasının sorgulu yanıtını göremez. Buna rağmen Ü - C tutmadı.
- **Elle yazılmış ölçüm.** Kapı her dünyada, cevabı bilen birinin yazdığı ölçümü kullanır. Sonuç ölçümü hazır şikâyetler içindir. Müşteri cümleleri ve bazı ayar tarafları kurgudur.
- **Eğitim bilgisi.** Hatalar herkese açık; model onları biliyor olabilir. Ölçülmedi. Körlük yalnız talimatla sağlandı.
- **Kapı doğru çareyi de reddedebilir** ve abonelik, paylaşım, avatar, tepki, ekip, ek dosya içeriği gibi verileri karşılaştırmaz (`docs/denetim/asama2_kapi.md`).
- **Ü'nün araç kusurları.** Doğru açıklama bazen haksız yere çürütülebiliyor, zayıf denetim haksız destek verebiliyor (`docs/denetim/asamaB_kollar.md`). KANITLANMADI sonuçlarının bir bölümü kanıtla değil, denemeler başarısız olunca geldi.
- **Modelin yanıt taslağı kusurlu.** Bazı taslaklar yapılmamış işlemi "yaptık" diye anlattı. Taslak kaydedilir, gönderilmez; müşteriye giden yanıtı kod yazar.
- **Bir yuva yinelendi.** C'nin bir koşusu "altyapı hatası" ile bitti. Gerçek neden geçici arıza değil, C'nin kendi rakip çaresinin ölçümü bozmasıydı. Sonuca etkisi yok; iki kayıt da duruyor (`B/k3b_case-abzg_r1_*`).
- **İzler.** İki Ü koşusunda 4 geri çevrilmiş çağrının izi yok (`D/extra.txt`). Her şey API'den ölçüldü; tarayıcıda doğrulanmadı.
- **Sayım.** Denetçinin betiği sayılar açıldıktan sonra bir hata yüzünden tek satır değişti; sayım kuralı değişmedi. Kapanıştan önce günlük toplam istek sayısı görülebiliyordu.

## 5. Aşama 4 ile ilişkisi
Aşama 4 (60 koşu, eski beş dünya) kendi sonucuyla durur: ajan 6/15, hedef 12/15, **tutmadı** (`docs/KARAR_24_ARALIK.md`). Aşama B onun yerine geçmez ve sayıları toplanmaz. Aşama 4'ün izleri **yerel Future AGI**'da, Aşama B'ninkiler **Future AGI Cloud**'dadır.
