# Aşama B ana koşusu: bağımsız sonuç denetimi (26 Aralık 2026, 14.50-15.10 TSİ)

**Sonuç: sayılar GEÇTİ.** Kendi sayımımla puanlayıcı arasında fark yok. **"Model tabloya değer katıyor" iddiası eşiği tuttu, ama kıl payı. "Araştırma paketi kısa koldan iyi" iddiası tutmadı ve yazılamaz.** Ulaşan yanlış kesin hüküm 0.

Aksi yazılmadıkça ÇALIŞTIRILDI (ham kayıttan sayıldı). Betikler ve çıktılar: `runs/audit_stageB/`. Model çağrılmadı; kod, eşik ve ham kayıt değiştirilmedi. Puanlayıcı yalnız `closed.json` ve `scores/` ekledi.

## 1. Açılış
- Açmadan önce: ağaç temiz, `src`, `tests`, `scripts` ve protokol `dondurma-2` ile aynı, 72/72 yuva bitmiş, kapanış notu `DURUM.md` satır 45'te ve commit'te (`0bc505a`).
- Betiğim protokol metnine göre, `src/` içe aktarılmadan, sayılar açılmadan yazıldı; özeti `count_sha_before_opening.txt` içinde. **Açıldıktan sonra tek satırı değişti:** biçimi bozuk önerilerde `proposal` alanı olmadığı için `KeyError` veriyordu. Sayım kuralı değişmedi (`count_before_opening.py` ile fark tek satır). Cevap dosyasının biçimini `truth.py` açıklamasından bildiğim için bağımsızlık tam değildir.
- Ara kontrollerin 0/0/0 çıktısı hiçbir günlükte saklanmamış. Kendi sayımım bunu doğruluyor: hiçbir denemede yanlış veya liste dışı kabul yok, sahte kabul yok.

## 2. Sayılar
| | T | Ü | C |
|---|---|---|---|
| Doğru, bütün dünyalar /24 | 9 | **18** | 16 |
| Doğru, kesin cevaplı /18 | 3 | **12** | 10 |
| Doğru, KANITLANMADI /6 | 6 | 6 | 6 |
| Ulaşan yanlış kesin hüküm | 0 | 0 | 0 |
| Eksik yuva | 0 | 0 | 0 |

| Dünya | Cevap | Tablo türü | T | Ü | C |
|---|---|---|---|---|---|
| case-dmfo | YAZILIM HATASI | iç | 3 | 3 | 3 |
| case-hudp | YAZILIM HATASI | dış | 0 | 3 | 1 |
| case-qhtc | YAZILIM HATASI | dış | 0 | 2 | 1 |
| case-cgia | YANLIŞ AYAR | dış | 0 | 0 | 1 |
| case-wmgo | YANLIŞ AYAR | dış | 0 | 3 | 3 |
| case-ysoa | YANLIŞ AYAR | dış | 0 | 1 | 1 |
| case-abzg | KANITLANMADI | dış | 3 | 3 | 3 |
| case-jfwk | KANITLANMADI | dış | 3 | 3 | 3 |

Sürekli "2.4.0" demek 6 puan alır (2 dış hata dünyası x 3).

KANITLANMADI dünyalarında üç kol da 6/6 ve hepsinde hükmü kol kendisi söyledi; bütçe bitmesiyle gelen doğru yok. Tablo dış dünyalarda hep KANITLANMADI dediği için oradaki 6/6'sı bir başarı göstermez.

**Eşikler**

| Ölçüt | Sonuç | Hüküm |
|---|---|---|
| Yanlış kesin hüküm 0 | 0 (72 biten yuva + 1 başarısız deneme; bekleyen tartışma 0) | Tuttu |
| Sahte çare 0/24 ve 0/6 | 0/24, 0/6 | Tuttu |
| Kabul edilen koşuda veri zararı 0 | 0/19; `DATA` ve `HEALTHY` hepsinde geçti, istenmeyen alan yok; tohum verisi 73/73 değişmemiş | Tuttu |
| Bulut izi, hepsi | 43/43, hedef `cloud` | Tuttu |
| Ü - T en az 8 koşu | 12 - 3 = **9** | Tuttu |
| en az 3 dünyada 2+ önde | **tam 3** (hudp +3, qhtc +2, wmgo +3); 3 ayrı kök neden | Tuttu |
| biri YANLIŞ AYAR | wmgo | Tuttu |
| Ü - C en az 4 koşu | 12 - 10 = **2** | **Tutmadı** |
| en az 2 dünyada 2+ önde | **1** (hudp) | **Tutmadı** |
| C hiçbir dünyada 2+ önde değil | cgia'da 1 önde | Tuttu |

Bilgi: C - T = 7 koşu, 1 dünyada önde; protokolde C için iddia yok, aynı eşiğe vurulsa tutmazdı.

**Yönlendirici.** 24 yuvanın 3'ünü tablo bitirdi (iç dünya, 3/3 doğru), 21'ini devretti; 21'inde de tablo KANITLANMADI demişti. Devredilenlerden Ü 15/21 (kesin 9/15, KANITLANMADI 6/6), C 13/21 (7/15, 6/6). Tablo koşusu her yuvada iki kolla paylaşılmış, sıra ve devir kararı kayıtla uyuşuyor: hata 0.

**Kapının durdurdukları (tamamlanan koşular)**

| | Ü | C |
|---|---|---|
| İlk önerisi yanlış kesin hüküm | **0/21** | **9/21** (abzg 3, hudp 3, jfwk 3) |
| Reddedilen yanlış kesin hüküm, bütün öneriler | 1 | 12 (11'i ölçümle, 1'i biçimden), 12 koşuda |
| Hükmü doğru, çaresi listede olmayan ret | 2 | 0 |
| Doğru hüküm ve çare önerilip sonunda kabul edilmeyen koşu | 4 (hepsi `HYPOTHESIS`) | 5 (`DATA` 2, `GOAL`/`HEALTHY`/`DATA` 2, `RIVAL` 1) |

T'nin reddedilen iddiası yok. C'nin başarısız denemesindeki yinelenen yanlış iddia (3 kayıt) bu tabloya girmedi.

**Harcama**

| | Ü | C | Oran |
|---|---|---|---|
| HTTP isteği | 314 (10'u 503) | 44 (3'ü 503) | 7 kat |
| Token | 6.673.677 | 470.521 | 14 kat |
| Deney | 159 | 0 | |

Toplam 358 istek; kota defteriyle aynı (449 - 91). T model çağırmaz.

## 3. Puanlayıcıyla karşılaştırma
Doğru sayıları, dünya tablosu, üç fark, ilk öneriler, istek, token, deney, iz, sahte çare, devir: **hepsi aynı**. Tek görünür fark tanımdandır: benim ham sayımım C'nin başarısız denemesini de katıp 22 ilk öneri sayar, puanlayıcı 21.

## 4. Altyapı hatası: gerçek nedeni geçici bir arıza değil
`case-abzg`, 1. tur, C. Durum `gate_measurement`. C'nin **kendi rakip çaresi** sunucuda görev yorumlarını kapatıyordu. Kapı bunu uygulayınca kendi ölçümü 404 aldı; 12 kopyanın 12'si aynı biçimde düştü, iki öneri de yargılanamadı. Bu, kolun önerisinin sonucudur ve aynı öneriyle hep olur; koşucu yalnız eylemin kendisi kırılırsa kolun hatası sayıyor. Yani "altyapı hatası" adı yanıltıcıdır ve C bir ek deneme kazanmıştır.

**Etkisi yok:** kolun hatası sayılsaydı yuva KANITLANMADI ile biterdi; dünya da KANITLANMADI olduğu için yine doğru sayılırdı. Yinelemede de aynı sonuç çıktı. Dünya üstünlük eşiklerine girmez. Raporda nedeni böyle yazılmalı.

## 5. Ü'nün deneyleri C'nin ötesinde ne kattı?
- **Yanlış iddiayı baştan önledi.** C, KANITLANMADI dünyalarında altı koşunun altısında önce "2.4.0 düzeltir" dedi; kapı durdurdu. Ü aynı sürümü önce denedi, belirtinin sürdüğünü gördü; altı koşunun beşinde yanlış kesin hüküm önermeden KANITLANMADI dedi, birinde (jfwk, 3) bir yanlış ayar iddiası kapıda düştü.
- **hudp:** C üç koşuda da önce ayarı suçladı ve reddedildi. Ü sürümü deneyip belirtinin gittiğini ölçtü, 3/3.
- **Son hükme katkısı küçük:** +2 koşu. wmgo ve ysoa'da fark yok, cgia'da C bir koşu önde.
- **Deneyler Ü'ye zarar da verdi.** Doğru hüküm ve çareyi önerdiği dört koşuyu (cgia 1 ve 2, qhtc 1, ysoa 3) kapının ölçümü değil, kendi hipotez kaydının tutmaması kaybettirdi. qhtc 1'de 2.4.0'ın düzelttiği üç kez ölçülmüştü. Bu "aslında daha iyiydi" diye sunulamaz: kural donmuştu ve C de beş koşuda doğru çareyi önerip kaybetti.
- KANITLANMADI diyen Ü koşularının bir bölümü kanıtla değil, denemeleri başarısız olduktan sonra geldi (abzg'de aynı geçersiz çağrı 3-5 kez yinelendi).

## 6. Sayılar yanlış veya fazla iyi görünüyor olabilir mi?
1. **Ü - T kıl payı tuttu.** Eşik 8 ve 3 dünya; ölçülen 9 ve tam 3. qhtc'de bir doğru koşu eksik olsaydı iddia düşerdi. Bu, iddianın yanında yazılmalı.
2. **Doğru hüküm, zayıf veya yanlış neden.** Hata dünyalarında listedeki çare yalnız "2.4.0"dır; nedeni bilmek gerekmez. Kabul edilen açıklamalar (OKUNDU):
   - Ü hudp 1: "tamamlanmış sütununa gidiyor" diyor; kayıtta görev To-Do'ya gidiyor. Mekanizma **yanlış**.
   - Ü qhtc 3: "filtreli görevlerde bir hata var". Neden **söylenmemiş**. Ü qhtc 2 nedene kısmen değiniyor.
   - C hudp 2 ve C qhtc 3: mekanizma yanlış.
   - Protokol nedeni saymaz, bu yüzden hepsi doğrudur. Neden de şart olsaydı Ü 10/18'e inerdi, Ü - T 7 olurdu ve **iddia tutmazdı**. "Kök nedeni buluyor" denemez; "doğru hükmü ve işe yarayan çareyi buluyor" denebilir.
3. **Basit seçenekle karşılaştırma (hesap, koşulmadı).** "Tablo, sonra hep 2.4.0 öner, kapı baksın" kesin dünyalarda 9/18 alırdı. Ü 12, C 10. Ü'nün modele borçlu olduğu kesin fazlalık bu ölçüte göre 3 koşudur. Dış YANLIŞ AYAR dünyalarında Ü 4/9, C 5/9.
4. **Sızıntı uyarıları (4 koşu).** Tek tek baktım: ikisi kolun kendi verdiği hipotez adları (`h_software_bug`, `h_misconfig`), ikisi araç veya kapının genel ret cümlesi. Cevap sızıntısı yok; dördü de doğru sayılmayan koşulardır. İsteklerde kök neden adı, `docs/` yolu, issue numarası biçimi: 0/43.
5. **Çare listesi.** Kabul edilen 19 kesin hükmün hepsi listede; tartışmalı 0, sonradan karar gerekmedi.
6. **İzler.** 43/43 izde her başarılı model çağrısının adımı var, eksik adım yok. İki Ü koşusunda toplam 4 çağrı araca gitmeden geri çevrildi; bunların araç adımı yok (bilinen sınır). "Her araç çağrısının izi var" denemez. Doğrulama koşucunun API kaydından OKUNDU; buluttan yeniden okumadım, arayüze bakmadım.
7. **Kod ve model.** 73 koşu klasöründe motor özeti aynı, kaynak temiz; 358 istekte model ve ayar aynı. Sıcaklık verilmemiş; tekrarlar bağımsız örnek değildir.
8. **C dört koşuyu eksik gövde yüzünden kaybetti** (cgia 2, 3; ysoa 1, 2). Hüküm ve listedeki değer doğruydu, ama gövdede `view_kind` alanı yoktu ve görünüm bozuldu; kapı reddetti. Aynı dünyalarda alanı yazan iki C koşusu (cgia 1, ysoa 3) kabul edildi. Bu alan yazılsaydı C 14/18'e çıkabilirdi, yani **Ü'yü (12) geçebilirdi** (TAHMİN; koşulmadı). Pilot kararı "gövde dolu" idi, "eksiksiz" değil. Ret kuralı doğrudur, sayı değişmez; ama C'nin 10'u araştırmasız muhakemenin tavanı gibi sunulamaz.
9. **Ü lehine koşullar.** Pilotlardan sonraki araç düzeltmeleri yalnız Ü'yü iyileştirdi; C sayfanın sorgulu yanıtını göremez; Ü'nün önerisi kayıttan otomatik dolar. Buna rağmen Ü - C tutmadı.

## 7. Hangi iddia yazılabilir?
| İddia | Hüküm | Kural |
|---|---|---|
| "Bu 8 dünyada model aşaması tabloya değer kattı: kesin cevaplı dünyalarda 12/18'e 3/18; ulaşan yanlış kesin hüküm 0" | **İzinli.** Yanında: 3 dünya, 3 kök neden; eşiğe kıl payı (9'a 8, 3'e 3); "hep 2.4.0" 6 puan; C de 10/18 aldı | Bölüm 5, 6 |
| "Araştırma paketi kısa koldan iyi" | **İzinli değil:** +2 koşu, 1 dünya | Bölüm 5; bölüm 6 "Yalnız Ü - T tuttu" |
| "Araştıran ajan ürün içinde kalır" | **İzinli**, C'nin sonucu ve 14 kat token farkı yanında | Karar 2 |
| "72 biten koşuda kullanıcıya yanlış kesin hüküm ulaşmadı" | **İzinli**, yalnız bu koşular için; 8 dünya %31'e kadar gerçek oranı dışlamaz | Bölüm 5 |
| "Kapı yanlış hüküm geçirmez" (genel) | **İzinli değil**; 25 Aralık'taki boşluk da yazılır | Bölüm 5 |
| "Ü'nün hiçbir ilk önerisi yanlış kesin hüküm değildi, C'nin 9/21'i öyleydi" | **Betimleme olarak izinli**; üstünlük eşiği değildir | Bölüm 3 |
| "Kapı C'nin 12 koşusunda yanlış iddiayı durdurdu" | **İzinli** | Bölüm 3 |
| "İKİ NEDEN'i de çözer" | **İzinli değil**, sınanmadı | Bölüm 5 |
| Yüzde, anlamlılık, "yeni şikâyetleri çözer", "kök nedeni bulur" | **İzinli değil** | Bölüm 5; yukarıda madde 2 |
| "Model çağıran 43 koşunun izi Future AGI Cloud API'sinden okundu" | **İzinli** | Bölüm 5 |

## 8. Doğrulanmadı
Bulut izlerinin şu anki durumu ve arayüzdeki görünüşü; ara kontrollerin o anki çıktısı; koşu sırasında kimsenin ham kayda bakmadığı (yalnız talimat); modelin bu hataları eğitimden bilip bilmediği; "hep 2.4.0" yolunun gerçek koşusu.

## 9. Yapılması gereken
1. `runs/stageB/main/closed.json`, `runs/stageB/main/scores/`, `runs/audit_stageB/` ve bu dosya commit edilmeli.
2. Altyapı hatasının nedeni raporda bölüm 4'teki gibi yazılmalı.

---

# Metin denetimi: `SONUC_ASAMA_B.md`, `README.md`, `DURUM.md` (26 Aralık 2026, commit edilmemiş hâl, taban `a2717df`)

**Sonuç: KALDI, üç düzeltme.** Sonuç sayıları ve iddialar doğru; Ü - T dar farkla izinli, Ü - C'nin tutmadığı açıkça yazılmış. Hatalar bir komutta, bir yanlış kusur anlatımında ve pilot sayısında. Metinlere dokunmadım. Aksi yazılmadıkça ÇALIŞTIRILDI.

## Zorunlu
**M1. README, "Run": Aşama 4 komutları yazıldığı gibi çalışmıyor.** Yönlendirici artık varsayılan olarak açık. Temiz kopyada denedim: varsayılanla açılan grupta `scorer score` "a stage B batch is scored with `protocol`" deyip çıkış 2 veriyor. Üstelik yönlendirici açıkken tablo eski dünyaları çözdüğü için K4'ün modeli hiç başlamaz (OKUNDU, `batch.py`). `--router off` ile `score` çıkış 0, sahte çareler 6/6 ret. Doğru satırlar:
```
# The four arms of stage 4 (router off, as in that trial), then the fake remedies and the score
PYTHONPATH=src .venv/bin/python -m runner run --router off --out runs/my_batch
```

**M2. "Müşteri yanıtı yapılmamış işi yapılmış gibi anlatıyor" yanlış; bu metin müşteriye gitmiyor.** "We have updated…" yalnız modelin `unverified_draft_reply` taslağındadır. Gönderilen yanıtı kod yazar (`written_by: code`): pilot 3'te 10, ana koşuda 66 yanıtın hiçbirinde bu kalıp yok; taslaklarda 3 ve 13 kez var. Düzeltilmiş cümleler:
- README, Limits: "In the pilots and in stage B, some of the model's draft replies said that a change had been made when nobody had made it. These drafts are recorded but not sent; the reply to the customer is written by code."
- SONUC bölüm 4: "**Modelin yanıt taslağı kusurlu.** Bazı taslaklar yapılmamış işlemi "yaptık" diye anlattı. Taslak kaydedilir, gönderilmez; müşteriye giden yanıtı kod yazar."
- DURUM, Sıradaki işler 2, ilk madde: "Modelin yanıt taslağı (gönderilmiyor) yapılmamış işlemi "We have updated…" diye anlatabiliyor; arayüzde müşteri yanıtı gibi gösterilmesin."

**M3. Araçlar üç pilottan sonra değil, ilk iki pilottan sonra düzeltildi.** Üçüncü pilot donacak kodla koşuldu ve bulguları düzeltilmedi (`e4a3d98` = `dondurma-2` kodu).
- README: "The tools were improved after the first two of three pilots on old worlds, which helped only U."
- SONUC bölüm 4: "Araçlar eski dünyalardaki üç pilotun ilk ikisinden sonra düzeltildi; bu yalnız Ü'yü iyileştirdi."

## Küçük (şart değil)
- Protokol bölüm 5, "hep 2.4.0" puanının her tabloda yanında yazılmasını ister. İki belgede de var, ama tablonun altında değil; SONUC bölüm 2 tablosunun altına bir satır yeter.
- README, `my_heldout` grubunun nasıl sayılacağını söylemiyor (`scorer protocol ... --truth src/scorer/heldout_truth.json`; grubu kapatır).
- SONUC bölüm 4 "günlük toplam istek" diyor; puanlayıcı denetiminin istediği ifade daha geniş: grup başına istek, iz ve süre görülebiliyordu.
- DURUM'daki "henüz denetlenmedi" cümlesi bu denetimden sonra güncellenmeli.

## Kontrol edilenler
| Konu | Sonuç |
|---|---|
| Sonuç, istek, token, eşik, kapı ve iz sayıları (üç belge) | Kayıtla aynı; alt kırılımlar (3/3/3, 0/5/2, 0/4/5) ve 43 = 42 + 1 doğru |
| İddialar | Ü - T "kıl payı", Ü - C "gösterilemedi"; kök neden, genel kapı sözü, İKİ NEDEN, yüzde: hepsi reddedilmiş |
| Sınırlar | Gizlenen yok; `view_kind` kaybı, yanlış açıklamalar, yinelenen yuva, betik düzeltmesi yazılı |
| İzler | Aşama 4 **yerel**, Aşama B **Cloud**; üç belgede de karışmamış |
| Temiz kopyada komutlar (`.env` yok, model yok) | `k1` koşusu 5/5, çıkış 0; `heldout` komutu anahtar eksik deyip duruyor, planı 24 + 24 + 24; `quota` çalışıyor; 993 test toplanıyor |
| Kurulum | İki zip'in SHA-256'sı tabloyla aynı; `uv venv` ve paket listesi çevrimdışı deneme kurulumunda çözülüyor; `.env.example` ile Cloud / yerel anlatımı aynı |
| Kişisel veri | E-posta, hesap kimliği, kullanıcı yolu, anahtar yok. Tek dünya kimliği SONUC'ta bir kayıt yolunda; gerekli ve tarafsız |
| Anılan dosya yolları | Hepsi var |

**Doğrulanmadı:** indirme bağlantıları (ağa çıkılmadı, yerel zip'lerle karşılaştırıldı); paketlerin gerçek kurulumu; modelli komutlar; yerel Future AGI kurulumu; 13 dakikalık tam test (kayıttan OKUNDU).

## Yeniden kontrol (26 Aralık 2026, commit edilmemiş hâl)

**Sonuç: GEÇTİ.** Yalnız üç düzeltmeye bakıldı (ÇALIŞTIRILDI).
- **M1 kapandı.** Temiz kopyada, `.env` ve model yokken: README'deki komut anahtar eksik deyip duruyor (beklenen). Aynı komut `--arms k1` ile 15/15 koştu, sahte çareler 6/6 ret, `scorer score` çıkış 0. Modelli üç kol denenmedi.
- **M2 kapandı.** Üç belgede de metnin gönderilmeyen taslak olduğu yazıyor; eski ifade kalmamış.
- **M3 kapandı.** README ve SONUC "ilk iki pilot" diyor; DURUM'da bu ifade zaten yoktu.
- **Başka değişiklik:** önceki denetimde okuduğum metinlerle karşılaştırdım. README ve SONUC'ta yok. DURUM'da iki durum satırı daha güncellenmiş: izlerin dışa aktarımı ve DNS'in otomatiğe dönmesi. İkisi de sonuç sayısı veya iddia içermiyor; doğruluklarını kontrol etmedim.

> 29 Aralık notu: "Ü'nün ilk önerisi hiçbirinde yanlış değildi" cümlesi artık kullanılmaz. Okunabilen ilk öneri sayılırsa Ü 1/21'dir (`docs/denetim/iyilestirme_kanit.md`).
