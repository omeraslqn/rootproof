# Yeni dünya adayları (GİZLİ: yalnız yönetici ve denetçi okur)

**Kolları yazan veya düzelten ajan bu dosyayı ve `runs/yeni_dunyalar/` klasörünü okumaz.** Ayrıntı başka hiçbir dosyaya yazılmaz.

Etiketler: **ÇALIŞTIRILDI** = bu Mac'te API ile koştu. **OKUNDU** = kaynak kodda veya GitHub'da okundu. **TAHMİN** = denenmedi. Tarayıcıda hiçbir şey denenmedi.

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
