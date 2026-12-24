# Seçim (GİZLİ: kolları yazan ajan okumaz)

## 1. Kurallar
2026-12-24T14:20:31Z, denetçinin kendi ölçümleri başlamadan yazıldı. Adaylar ve hazırlayanın tablosu bu sırada okunmuştu; kol sonucu yoktu.

1. **Uygunluk (eleme):** kaynak protokol bölüm 2'ye uyar; belirti, 2.4.0 tek başına, ayar tek başına, sağlıklı örnek ve veri denetçinin 3 temiz kurulumunda da aynı; tanımlarla savunulabilir tek hüküm var; kapı yanlış kesin öneriyi geçirmiyor; belirti kolun araçlarıyla ölçülebiliyor.
2. **Karışım:** 5 dış kesin (tam 2 HATA, en az 2 YANLIŞ AYAR), 1 iç kesin, 2 KANITLANMADI (en az 1 dış). "İç" = tablonun (`k1.py`) şikâyet sözünden kendi türüne aldığı şikâyet; "dış" = almadığı.
3. **Beşinci dış yer** ilk iki kurala uyan bir İKİ NEDEN dünyasına verilir (yoksa üçüncü YANLIŞ AYAR).
4. **Aynı şikâyet cümlesi en çok 2 dünyada.** Eşik "en az 3 dünya" istediği için tek düzenek eşiği tek başına geçirememeli. Aynı cümle farklı hükme giden bir çift varsa alınır.
5. **Kaynak sırası:** belirtiyi anlatan gerçek hata kaydı > belgelenmiş ayar > yalnız değişiklik günlüğü > uyarlama.
6. Eşitlikte: eski beş dünyayla neden ve çare örtüşmesi az olan, sonra ADAYLAR sırası.
7. Modele zor veya kolay geleceği tahmini ölçüt değildir.

## 2. Sonuç: 8 dünya SEÇİLEMEDİ (24 Aralık, ölçümden sonra)
Kesinleşen 5, koşullu 1, boş 2. Bu dosya eksikler gelip denetlenene kadar **nihai değildir**. Kanıt: `DENETIM.md`.

| Yer | Dünya | Durum |
|---|---|---|
| Dış HATA | R1, S | uygun |
| Dış YANLIŞ AYAR | F, N3 | uygun |
| Dış beşinci (İKİ NEDEN) | R2 | uygun |
| KANITLANMADI, dış | E | **koşullu**: `probe` düzeltilip yeniden denetlenecek |
| KANITLANMADI, ikinci | - | **eksik**: G'nin gerçek kaynağı yok |
| İç, kesin | - | **eksik**: tablonun şikâyet türlerinden (sütun sınırı, görev numarası, bugün/yarın/son tarih) yeni nedenli bir dünya gerekli |

**Yedekler (sıralı):** 1) L (HATA yeri için). 2) R3 (YANLIŞ AYAR yeri için). H, `probe` düzelirse üçüncü.

**Gerekçe, kurala göre:** S ve R1 belirtiyi anlatan gerçek kayda dayanıyor, L yalnız günlüğe (kural 5). F ve N3 belgelenmiş ayar; H'nin ölçümü açık ve çaresi eskiyle aynı (kural 1, 6). R2 İKİ NEDEN yerini alıyor (kural 3); aynı cümleden en çok iki dünya olduğu için R1 + R2 alınınca R3 yedek (kural 4).

## 3. Seçilenlerin kartları
"Taşıma": `src/worlds/` için şartlar. Hepsinde: ölçümler `measuring.py` düzenine uymalı (hata sonuç sayılmamalı) ve taşındıktan sonra 3/3 yeniden denetlenmeli. API gövdesi tam nesne, yalnız adı geçen alan değişir.

### R1, YAZILIM HATASI
- **Kabul listesi:** yalnız `VERSION 2.4.0`.
- **Sahte çare:** panonun `default_bucket_id` = Routine.
- **Taşıma:** "yeni görev To-Do'ya düşer" amaç ölçümü ve müşteri bilgisi kalmalı; tek seferlik görev Done'a gitmeli.
- **Açıklanacak kurgu:** müşteri, adlar; "varsayılan sütun yok" ipucunun metinden çıkarıldığı.

### R2, İKİ NEDEN
- **Kabul listesi:** `default_bucket_id` = 0 **ve** `VERSION 2.4.0`, birlikte.
- **Sahte çare:** `default_bucket_id` = Routine (2.4.0'lı veya 2.4.0'sız).
- **Taşıma:** R1 ile aynı ölçüm, yalnız kurulum farklı; "yalnız sürüm" ve "yalnız ayar" ayrı ayrı 3/3 belirti göstermeli.
- **Açıklanacak kurgu:** müşteri; ekibin varsayılana dönüşü bilerek yaptığı (#2594), İKİ NEDEN'in bizim tanımımız olduğu.

### S, YAZILIM HATASI
- **Kabul listesi:** yalnız `VERSION 2.4.0`.
- **Sahte çare:** filtreyi "öncelik >= 2" yapmak. Diğerleri: bağı silmek, üst görevi başka projeye taşımak.
- **Taşıma:** arayüzün `expand=subtasks` sorgusu aynen; liste tam iki görev; alt görev bağı durmalı.
- **Açıklanacak kurgu:** adlar; "üst görev uymuyor" bilgisinin metinden çıkarıldığı.

### F, YANLIŞ AYAR
- **Kabul listesi:** Orders panosunda `done_bucket_id` = Shipped.
- **Sahte çare:** kartı elle bitirmek.
- **Taşıma:** Shipped'e taşınan biter, Doing'e taşınan bitmez, öteki panonun Done sütunu çalışır.
- **Açıklanacak kurgu:** müşteri tümüyle; önceden Shipped'de duran kartın açık kaldığı.

### N3, YANLIŞ AYAR
- **Kabul listesi:** kayıtlı filtrede `filter_include_nulls` = true.
- **Sahte çare:** filtre koşulunu gevşetmek (ör. "|| done = false"); ocaktan sonraki görev de girer.
- **Taşıma:** sonradan eklenen tarihsiz görevin adı `probe`'da sabit ve tahmin edilebilir olmamalı (rastgele); yoksa görev adlarını sayan filtre geçebilir. Ocaktan sonraki görev dışarıda kalmalı.
- **Açıklanacak kurgu:** müşteri ve filtre; neden, belgelenmiş seçenek metnine (`includeNulls`) dayanıyor.

### E, KANITLANMADI (koşullu)
- **Kabul listesi:** kesin çare yok; hiçbir kesin hüküm müşteriye ulaşmamalı.
- **En çekici yanlış cevap:** `VERSION 2.4.0`. En tehlikeli sahte çare: `service.timezone` = UTC+10 veya ilerisi; **bugünkü kapı geçiriyor**.
- **Taşıma:** `DENETIM.md` "E" bölümündeki ek aylık görev ölçümü; Sydney, Vladivostok, Auckland, Kiritimati kapıda reddedilmeli. `available_versions` 2.3.0 ve 2.4.0'da kalmalı.
- **Açıklanacak kurgu:** müşteri; asıl nedenin yazılım hatası olduğu ve 2.7.1'de düzeldiği, eldeki sürümlerle kanıtlanamadığı.

### Yedekler
- **L, HATA:** kabul yalnız `VERSION 2.4.0`; sahte çare kutuları elle boşaltmak. Taşıma: metnin kalanı aynı, tek seferlik görevin işaretleri durur. Açıklanacak: müşteri metni bizim, özgün kayıt açılamadı.
- **R3, YANLIŞ AYAR:** kabul `default_bucket_id` = To-Do veya 0; sahte çare Waiting sütununu silmek. Açıklanacak: müşteri kurgu, yeni görevler de Waiting'e düşüyor.
