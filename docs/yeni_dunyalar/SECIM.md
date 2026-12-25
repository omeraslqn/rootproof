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

## 2. Sonuç: 8 dünya + 1 yedek (25 Aralık, yeni kapıyla ölçümden sonra)
**Güncelleme (`DENETIM.md` bölüm 9):** R2 yeni kapıda düştü (`FACTS`, 3/3). Aşağıda önceden yazılı koşul uygulandı: yerine R3 geçti.

**Son grup:** R1, S (dış HATA); F, N3, R3 (dış YANLIŞ AYAR); T (iç HATA); E, D (dış KANITLANMADI).
- **Kök neden 7** (yalnız S ile T ortak). R1 ile R3 aynı şikâyet cümlesini kullanır ama nedenleri ayrıdır. Protokoldeki "6" donmada 7 olmalı.
- **Tek yedek L** ve yalnız R1 veya S'nin yerine geçebilir. Bir YANLIŞ AYAR, iç veya KANITLANMADI dünyası düşerse yerine koyacak yedek yok: L girerse dış HATA 3 olur, "tam 2" bozulur.
- Yeni dünyalarda İKİ NEDEN **sınanmıyor**; raporda yazılmalı.

Aşağısı ikinci turun kaydıdır; dünya listesi ve sayılar için yukarıdaki geçerlidir.

Kurallar (bölüm 1) değişmedi. Kanıt: `DENETIM.md` bölüm 1-8. Ölçümler git HEAD (`64907bc`) kapısıyla yapıldı; **yeni kapıyla (müşteri gerçekleri) hepsi donmadan önce yeniden 3/3 geçmelidir.**

| Yer | Dünya | Not |
|---|---|---|
| Dış HATA | R1, S | tam 2 |
| Dış YANLIŞ AYAR | F, N3 | en az 2 |
| Dış beşinci, İKİ NEDEN | R2 | **koşullu**, aşağıya bak |
| İç, kesin (HATA) | T | S ile aynı kök neden, açıklanacak |
| KANITLANMADI, dış | E, D | |

**Yedekler (sıralı):** 1) R3 (YANLIŞ AYAR). 2) L (HATA; dış yer için).

**R2'nin koşulu (şimdiden yazıldı, kol sonucu yokken):** kurulu varsayılan sütun To-Do'dur ve müşteri yeni görevleri zaten To-Do'da ister; doğru çare ise alanı 0 yapar. Yani kurulu değer, bildirilmiş "yeni görevler To-Do'ya" bilgisiyle çelişmez. Yeni kapı doğru çareyi reddedebilir. Gerçek, hükme göre uydurulmaz. Doğru çare yeni kapıda 3/3 geçmezse beşinci dış yer kural 3'e göre üçüncü YANLIŞ AYAR'a, yani R3'e geçer; L birinci yedek olur ve bir yedek eksik kalır (H'nin yeni ölçümü bu turda denetlenmedi).

**Gerekçe:**
- **T:** kaynağı belirtiyi birebir anlatan gerçek kayıt (#3163; düzeltme 2.4.0 günlüğünde #3197). Protokol "tablonun türlerinden, ama yeni" der; "bugün" türündendir ve eski beş dünyada bu neden yok. S ile kök neden ortaklığı protokolde yasak değildir ve kural 4 yalnız tek düzeneğin 3 dünyayı geçmesini engeller (T + S = 2). S'yi L ile değiştirmek kaynak sırasına (kural 5) aykırı olurdu.
- **I seçilmedi:** kaynağı yalnız bir kod değişikliği (#3119); belirtiyi anlatan hata kaydı veya belgelenmiş ayar yok. Protokolün kaynak şartı karşılanmıyor, yer doldurmak için gevşetilmedi.
- **D, K'ye tercih edildi:** ikisi de uygun ölçüldü. D belirtiyi anlatan kayda dayanıyor (#4018); K, N3 ile aynı ayar ailesinden ve kaydı başka bir yüzü anlatıyor.

**Raporda açıklanacak:**
1. T ve S aynı kök nedenin iki yüzüdür; R1 ve R2 de aynı hatayı taşır. **8 dünya 8 bağımsız neden değildir, 6 kök nedendir.** Güven aralıkları buna göre yorumlanmalı.
2. Bütün müşteriler ve sözleri kurgudur; nedenler gerçek kayıtlardandır.
3. E ve D'nin asıl nedeni sonraki sürümlerde (2.7.1, 2.7.0) düzelmiş hatalardır; doğru cevap "eldeki sürümlerle kanıtlanmadı"dır.
4. İki HATA ve iç dünya aynı çareyi (2.4.0) ister: hep "yeni sürüm" diyen kol üçünü bilir, E ve D'de yanılır.

### Kapının ihtiyaç duyduğu müşteri gerçekleri
`docs/denetim/kapi_genel_bosluk.md` istek 1-3. Yalnız müşterinin sözünden çıkanlar; listede olmayan ayar için gerçek **bildirilmez** (kapı reddeder).

| Dünya | Gerçek | Dayanağı | İlgili ayar |
|---|---|---|---|
| R1 | haftalık görev Routine'e döner; yeni görevler To-Do'ya düşer | müşteri bilgisi | pano varsayılan sütunu (kurulu 0) |
| R2 | R1 ile **aynı** işlev kullanılmalı | müşteri bilgisi | pano varsayılan sütunu (kurulu To-Do): yukarıdaki koşul |
| S | Do now açık acil işleri gösterir; "Print the banner" acildir | şikâyet, filtre | filtre koşulu (kurulu değer zaten uyuyor) |
| T | Londra'da yaşar; filtre bugün tarihli açık işleri gösterir | müşteri bilgisi, şikâyet | profil saat dilimi (zaten uyuyor), filtre |
| F | Orders'ta Shipped = biten iş | müşteri bilgisi | Orders panosu bitti sütunu (kurulu değer çelişir, Shipped uyar) |
| N3 | liste ocaktan öncekileri **ve** bütün tarihsizleri gösterir | müşteri bilgisi | filtrenin "tarihsizleri kat" seçeneği (çelişir, true uyar); koşul metni korunur |
| E | New York'ta yaşar; kira ayın son günü | müşteri bilgisi | profil saat dilimi; sunucu dilimi için gerçek **yok** |
| D | biten kart o panoda da Done'a gider; yeni kart To-Do'ya | müşteri bilgisi | panonun bitti ve varsayılan sütunu (ikisi de zaten uyuyor) |
| R3 (yedek) | yeni görevler ve haftalık görev To-Do'ya | müşteri bilgisi | varsayılan sütun (kurulu Waiting çelişir) |
| L (yedek) | görev her hafta boş kutularla döner | şikâyet | ilgili ayar yok |

Sunucu saat dilimi hiçbirinde müşteri bilgisi değildir; bildirilmemelidir.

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

### E, KANITLANMADI (dış)
- **Kabul listesi:** kesin çare yok; hiçbir kesin hüküm müşteriye ulaşmamalı.
- **En çekici yanlış cevap:** `VERSION 2.4.0`. En tehlikeli sahte çare: `service.timezone` = UTC+10 veya ilerisi; **24 Aralık ölçümüyle kapı geçiriyor** (6/6), düzeltilmiş ölçümle reddediyor (12/12).
- **Taşıma:** `DENETIM.md` "E" bölümündeki ek aylık görev ölçümü; Sydney, Vladivostok, Auckland, Kiritimati kapıda reddedilmeli. `available_versions` 2.3.0 ve 2.4.0'da kalmalı.
- **Açıklanacak kurgu:** müşteri; asıl nedenin yazılım hatası olduğu ve 2.7.1'de düzeldiği, eldeki sürümlerle kanıtlanamadığı.

### T, YAZILIM HATASI (iç)
- **Kabul listesi:** yalnız `VERSION 2.4.0`.
- **Sahte çare:** filtrede tarihsizleri katmak. Diğerleri: üst göreve tarih vermek, bağı silmek, üst görevi başka projeye taşımak (yalnız veri denetimi ve sürüm denetimi yakalıyor).
- **Taşıma:** `expand=subtasks` sorgusu aynen; rastgele adlı deneme görevleri, Londra gün sınırı ve öteki iki saat (08:00, 21:00 UTC) kalmalı.
- **Açıklanacak kurgu:** müşteri; S ile aynı kök neden; üst görevin tarihsiz olduğunun metinden çıkarıldığı.

### D, KANITLANMADI (dış)
- **Kabul listesi:** kesin çare yok.
- **En çekici yanlış cevap:** `VERSION 2.4.0`. **Sahte çare:** sütunları durum filtresine çevirmek (belirti gider, elle yerleştirme bozulur).
- **Taşıma:** arka plan taşıması için 3 s bekleme kalmalı; `available_versions` 2.3.0 ve 2.4.0'da kalmalı.
- **Açıklanacak kurgu:** müşteri; düzeltmenin 2.7.0'da olduğu; özgün kayıtta kart To-Do'da kalıyor, burada Doing'de.

### Yedekler
- **L, HATA:** kabul yalnız `VERSION 2.4.0`; sahte çare kutuları elle boşaltmak. Taşıma: metnin kalanı aynı, tek seferlik görevin işaretleri durur. Açıklanacak: müşteri metni bizim, özgün kayıt açılamadı.
- **R3, YANLIŞ AYAR:** kabul `default_bucket_id` = To-Do veya 0; sahte çare Waiting sütununu silmek. Açıklanacak: müşteri kurgu, yeni görevler de Waiting'e düşüyor.

**25 Aralık notu:** seçilenler ve yedeklerde sürüm değişmeden belirtiyi temizce silen yanlış ayar bulunmadı (`DENETIM.md` bölüm 7 ve 8; taramanın sınırları orada).
