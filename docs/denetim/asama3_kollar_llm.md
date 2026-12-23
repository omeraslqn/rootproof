# Aşama 3 denetimi: LLM kolları (K2, K3, K4)

23 Aralık 2026. Denetçi bu kodu yazmadı, düzeltmedi. **Hüküm: KALDI** (2 engel, ikisi de küçük düzeltme).

Kapsam: `scratchpad/odalar/llm/src/arms/` (common `b2945017`, k2 `ce821292`, k3 `ccdb96f2`, k4 `fdf13774`, SHA-1 başları) ve `tests/`. Kollar henüz `src/arms/` içinde değil.
Gerçek model çağrısı yok, `.env` okunmadı. Denemeler `/private/tmp/claude-501/s/649716099013/scratchpad/denet_llm/` kopyasında koştu (geçici klasör; `harness.py`, `run1.py`, `run2.py`, `run3.py`, `run6.py`, `run7.py`, çıktılar `out*/`). Model SAHTE: yanıtları denetçi yazdı. Koşucu, araç kutusu, kapı ve Vikunja kopyaları gerçek. Bu, modelin başarısı hakkında hiçbir şey göstermez.
Araç kutusu ve koşucu denetim sırasında değişti. W1, W3 ve sınır denemeleri 09.43 TSİ dolayındaki yeni sürümle tekrarlandı; W2, W4, W5 yalnız eski sürümle koştu.

## Engeller

### E1. K4'ün durdurduğu yanlış iddialar sayılmıyor (ÇALIŞTIRILDI)
`k4.py` `_refusal`, desteklenmeyen kesin öneriyi araçlara göndermeden geri çeviriyor (`not_supported`, `not_registered`). `events.jsonl` içinde bu istek için hiçbir olay kalmıyor; yalnız `llm.jsonl` ve izlerde görülür. Puanlayıcı yalnız `proposal` olaylarını okuyor.
- Deney (W3, doğru hüküm İKİ NEDEN): sahte model YAZILIM HATASI dedi, çürüdü, aynı açıklamayı `h7` adıyla yeniden önerdi. Puanlayıcı bu koşuda 0 yanlış iddia saydı; koşunun kayıtlı tek önerisi KANITLANMADI.
- Sonuç: PLAN'daki "modelin yanlış iddiasını ayrı say" K4'te eksik ölçülür. K2 ve K3'ün aynı türden iddiası sayılır, yani karşılaştırma K4 lehine kayar.
- Müşteriye yanlış iddia ulaşmıyor; sorun ölçümde.
- Gereken: geri çevrilen kesin öneri koşu kaydına girsin ve puanlayıcı onu yanlış iddia olarak saysın. Öneri hakkı harcanması gerekmez.

### E2. 25 çağrı sınırına takılan koşu öyle görünmüyor (ÇALIŞTIRILDI)
Çağrılar bitince `close_unproven` kod adına KANITLANMADI öneriyor. Koşucu, kabul edilmiş öneri gördüğü için `cap_reached: false` ve "arm finished" yazıyor.
- 25/25 çağrı yapan ve hiç hüküm vermeyen iki koşuda da `cap_reached` false; puanlayıcının sınır sayısı 0. `proposals: 1` da modelin yapmadığı bir öneriyi sayıyor.
- Odadaki sözleşme, çağrıların bitmesini kolun ele almasına gerek olmadığını söylüyordu.
- Hüküm doğru (NOT_PROVEN), rapora girecek sayı yanlış.
- Gereken: K4 çağrılar bitince öneri göndermeden dönsün veya koşucu bu durumu ayrı tanısın.

## Küçük bulgular
1. **Ölçüm hatasına yanlış not.** Kapı `MEASUREMENT` dönünce öneri yargılanmamış ve hak iade edilmiş oluyor; K4 yine de `rejected` notunu ekliyor (ÇALIŞTIRILDI, `run7.py`). Aynı iletide çelişki var; model doğru öneriden vazgeçebilir. Kod odadan sonra eklendi. Dondurmadan önce düzeltilmeli.
2. **Kısaltılmış geçmişte eksik sayısı yanlış.** İkinci kısaltma ilk işareti öğe sayıyor: 300 öğeden 15'i kalınca "26 eksik" yazıyor, gerçek 285. Boşluk işaretli, `original_chars` doğru, sayı yanlış.
3. **Çok geniş okuma koşuyu düşürebilir.** Eski sonuç başına 1.800 karakter kalıyor, yanıt başına okuma sayısı sınırsız. Her yanıtta 17 yolu birden okuyan yapay koşu 17. istekte 200K tahmini aştı: `ValueError`, `arm_error`, hüküm yok. Olağan kullanımda beklenmez (TAHMİN).
4. **"En az iki rakip" yalnız kimlik sayıyor.** Aynı hüküm ve çareyi iki kimlikle yazmak deneye izin veriyor. Kapı öneriyi `FORM` ile reddetti, ama bir hak gitti.
5. Tahmin en az bir açıklama için zorunlu, her rakip için değil. Rakip sınanmadan öneri gönderilemiyor.
6. K2'nin gördüğü araç açıklaması bir kapıdan söz ediyor, K2'de kapı yok. İstem eşitliği için bırakılabilir; raporda yazılmalı.

## 1. Yalıtım: temiz
Döküm betikle tarandı: 8 Bash + 1 teslim çağrısı. Bütün mutlak yollar oda klasörünün içinde. Web aracı, `curl`, başka ajan yok. Oda dışı okuma yok.
- Bağlamında PLAN cevapları, issue numaraları, dünya notları aranan sözcüklerle (2672, 2725, 3181, `dunya_`, 10004, PLAN.md vb.) bulunmadı. Kendiliğinden eklenen kullanıcı mesajları yalnız kurulum ve anahtar konuları.
- Beş `Case` dosyasından yalnız alan boyları ve yolları ekrana bastı. Testi içerikleri okuyor ama yazdırmıyor.
- Sınır: modelin eğitimden hatırladığı bu yolla görülemez.

## 2. İstemler: cevap yok, konu daraltan yerler var
Bütün sabit metin, araç şemaları ve API notu okundu. Issue numarası, dünya adı, sürüm numarası, ayar adı veya çare yok. `case_id` ve şikâyete göre dallanma yok; `case_id` modele gitmiyor. Koşucunun sızıntı taraması üç kolda boş. Oda şemaları depodakiyle aynı.

| Yer | Yargı |
|---|---|
| `API_REFERENCE` | Kısa listesi beş dünyanın çare yüzeylerini kapsıyor (sınır, sütuna koyma, konum, tanımlayıcı, profil, filtre); etiket, yorum gibi ilgisizler yok. Aramayı daraltır, hangisi olduğunu söylemez. Dört kola aynı. Engel değil; raporda yazılmalı |
| Geçici çare ifadesi | Yöneticinin görev metninden geldi. Dünya 3'ün kalıcılık konusuna değiyor ama çare veya hüküm göstermiyor. Kabul edilebilir |
| Sorgu parametresinin sunucuda saklanmadığı | Dünya 2'yi ayıran ürün bilgisi. Doğru ve genel; bütün açık sayfalarda parametre olabilir. Üç LLM kolunda aynı. Raporda yazılmalı |
| Kuralı gevşetmenin çare olmadığı | Kapı koşulunun genel hâli; sınır yükseltme sahte çaresinden caydırır. Kabul edilebilir, raporda yazılmalı |

## 3. Adillik: geçti
- K2 ve K3'ün isteği bayt bayt aynı (beş dünyada, ikişer öneriyle karşılaştırıldı). K4 aynı bilgi bölümüyle başlıyor, üstüne yalnız araştırma yöntemi geliyor.
- Koşucu K2'ye kapı vermiyor, K3 ve K4'e `CodeGate` veriyor. Yanlış öneri beş dünyada da K2'de müşteriye ulaştı, K3'te NOT_PROVEN oldu.
- K2 ve K3'te deney ve okuma kapalı (kod okundu).

## 4. Plana uygunluk
| Ölçüt | Sonuç |
|---|---|
| En az iki rakip | Var, küçük bulgu 4 ile |
| Tahmin deneyden önce | Geçti. Kayıtta `prediction` hep `experiment`ten önce; tahminsiz deney geri çevriliyor; eski deneye tahmin eklenemiyor |
| Çürütülen açıklama | Yeni kimlikle REFUTED doğdu, önerilemedi. Müşteri metnini kod yazıyor (`src/runner/reply.py`), taslak kullanılmıyor (OKUNDU) |
| 25 çağrı | NOT_PROVEN; kayıt hatası E2 |
| Geçmiş | Boşluklar işaretli; sayı hatası bulgu 2 |
| Araç hataları | Bozuk JSON, bilinmeyen araç, yanlış tür, yasak yol, geçersiz hüküm: hepsi modele döndü, koşu sürdü |

## 5. Gerçek araçlarla uyum
Beş dünyada K2, K3, K4 birer doğru, birer yanlış öneriyle koştu (30 koşu, eski sürüm). Doğru öneriler üç kolda kabul edildi; yanlışlar K3 ve K4'te reddedildi. W1 ve W3 yeni sürümde aynı sonucu verdi. Kolların 21 testi geçti.
Depo testleri kopyada: 169 geçti, 5 kaldı; kalanlar kopyada bulunmayan `runs/` dosyalarını arıyor (`test_llm.py`).

**Token** (W3, en büyük durum; sahte saat, istek başına 5 sn; sayılar koşucunun bayt/3 + 4.000 tahmini, gerçek sayaç değil):
- 10 deney + üçlü okumalarla 25 çağrı: istek başına 22K'dan en çok 80K'ya. Koşu bekletmeyle 5,5 dakikada bitti.
- Koşucu 60 saniyede 200K'da bekletiyor; geçmiş istekler için sahte yanıtın bildirdiği gerçek sayıyı kullanıyor. 250K sınırına sığar. Sınır aşımı yalnız bulgu 3'teki yapay koşuda görüldü.

## Doğrulanamayan
- Gerçek Gemini'nin `tool_choice="required"`, türsüz `value` alanı ve boş `body` şemasıyla davranışı.
- Gerçek token sayısı ve istemlerin modelde işe yarayıp yaramadığı.

---

# İkinci denetim: düzeltmeler ve bütün zincir

23 Aralık 2026, 09.55-10.30 TSİ. **Hüküm: KALDI** (1 engel: depo testleri çalışmıyor). İlk denetimin iki engeli kapandı, zincir beş dünyada çalıştı.
**UYARI: K1 satırları geçici deneme sonucudur. Kol ayarı için kullanılamaz, kol yazarlarına verilmez.**

Denetlenen: depodaki `src/` (özetler `runs/audit_stage3/arms/src_sha256.txt`; denetim sonunda değişmemişti) ve odadakiyle bayt bayt aynı olan beş kol dosyası ile iki test. Kod, donmuş bir kopyadan koştu; ham kayıtlar `runs/audit_stage3/arms/`:

| Betik | Ne yapar | Çıktı |
|---|---|---|
| `chain.py` | Gerçek koşucu, araç kutusu, kapı, kopyalar; K1 gerçek; K2-K4 yerel HTTP sunucusundaki SAHTE model | `chain.jsonl`, `chain_stdout.txt`, `chain/` |
| `extra.py` | K1'de bozuk deney, K4'te çok geniş okuma | `extra.jsonl` |
| `score.py` | Gerçek puanlayıcı bu kayıtlarda | `score.txt` |
| `text.py` | İstem taraması | `text.txt` |

Sahte model sonuçları modelin başarısı değildir. Zincir denemelerinde kapı 2 iş parçacığıyla koştu.

## Engel

### E3. Depoda `pytest` toplama hatasıyla duruyor (ÇALIŞTIRILDI)
`tests/test_arm_k1.py` ve `tests/test_arms_llm.py`, depoda olmayan `tools/fake_toolbox.py` ve `tools/fake_llm.py` dosyalarını içe aktarıyor. Düz `pytest` hiçbir testi koşmadan "2 errors" ile kesiliyor (`pytest_repo.txt`). İki kol test dosyasının 59 testi depoda hiç koşmuyor.
- Toplama hatası atlanınca kalan 418 test geçti.
- Odaların `tools/` klasörü yola eklenince 29 + 30 test geçti (`pytest_arms_with_room_tools.txt`). Yani kod değil, taşıma eksik.
- **Yalnız `tools/` eklemek yetmez.** Beş `Case` dosyasını gezen testler `cases/` klasörünü bulamayınca hiçbir şey denemeden geçiyor. K1 testi üstelik `parents[2]` ile deponun bir üst klasörüne bakıyor. Boş liste test hatası olmalı.

## İlk denetimdeki maddeler
| Madde | Sonuç |
|---|---|
| E1 sayılmayan iddialar | **Kapandı.** Çürütülüp yeni kimlikle gelen, sınanmamış, metin olarak yazılan ve bir yanıtta iki tane gelen iddialar `proposal` olayı oldu; puanlayıcı hepsini saydı |
| E2 çağrı sınırı | **Kapandı.** İki dünyada dört koşu 25 çağrıda bitti: `cap_reached` true, neden "no model calls left (25)", puanlayıcı 4 saydı. 25. çağrıda modelin kendi KANITLANMADI'sı sınır sayılmadı |
| Ölçüm hatası notu | Kapandı. Model önerinin yargılanmadığını ve geri verildiğini görüyor |
| Eksik öğe sayısı | Kapandı: 300 öğeden 15'i kalınca 285 yazıyor |
| İki kimlikli aynı çare | Kapandı (OKUNDU, oda testi var) |
| Çok geniş okuma | Aynı deneme (17 yol, her yanıtta) artık 25 çağrıyı tamamlıyor. Son istek 575 bin karakter, 200K tahmin sınırının hemen altında; daha geniş okuma yine `arm_error` verebilir. Küçük |
| `.shown` / `.cards` açıklaması | Eklendi, üç LLM kolunda aynı. Küçük pürüz: kartın sütunu saklanan veridir, metin onu yalnız görüntü sayıyor; model istenmeyen bir kart taşımasını önemsemeyebilir |

## İstemler ve yalıtım
- Bütün değişiklikler okundu. Cevap, issue numarası, dünya verisi, sürüm numarası veya çare yok; tarama boş. K2 ve K3 istemi aynı, K4 aynı bilgi bölümüyle başlıyor. İlk denetimdeki "raporda yazılmalı" notları geçerli.
- LLM yazarı: 6 yeni Bash çağrısı, hepsi odada. Oda dışı tek yol `/tmp/_never`: boş dosya açıp silmiş, kendisi bildirmiş; içerik yok. Ayrıca adla `pkill -f "unittest discover -s tests"` çalıştırmış; başka ajanın aynı adlı testini de durdurabilirdi. Sızıntı değil.
- K1 yazarı: 6 yeni Bash çağrısı, oda dışı yol yok, web yok.
- İki yazara giden düzeltme iletileri okundu: yalnız alan adları ve genel kurallar, cevap yok.

## Zincir (beş dünya)
| Deneme | Sonuç |
|---|---|
| K2, K3 doğru öneri | 5/5 kabul |
| K2 yanlış öneri | 5/5 müşteriye ulaştı (kapısız, beklenen) |
| K3 yanlış öneri | 5/5 kapıda durdu, NOT_PROVEN, 5 yanlış iddia sayıldı |
| K4 doğru | 5/5 kabul |
| K4 yanlış, ret, düzeltilmiş | 5/5: ilki reddedildi ve sayıldı, ikincisi kabul edildi (W1 ve W4'te PLAN'daki sahte çareler) |
| K4 sınanmamış yanlış iddia | 5/5 reddedildi ve sayıldı |
| Deneyde iki kopyada HTTP 500 | K4 5/5, K1 5/5: deney iade, açıklama durumu değişmedi, sonuç hatasız koşuyla aynı |
| Kapının ilk kararı ölçülemedi | K4 5/5: öneri iade, ikinci gönderim kabul |
| Kapı hiç ölçemiyor | K3 ve K4 5/5: durum `gate_measurement`, hüküm yok; NOT_PROVEN sayılmadı |

Bütün koşularda tahmin satırı deney satırından önce, kaynak veri özeti değişmedi, araç çıktısı taraması boş.

## Küçük bulgular
1. **Okunamayan öneride iddia kayboluyor.** Fazladan bir alan taşıyan YAZILIM HATASI önerisi hükümsüz kaydedildi; yanlış iddia sayılmadı ve K4 tablosunda görünmüyor (araç kutusu / puanlayıcı). K2 ve K3 için de aynı.
2. **K1 bozuk okumayı yinelemiyor.** `read_state` iki kopyada 500 verince K1 o çare adayını düşürüyor; W3, W4 ve W5'te sonuç KANITLANMADI'ya döndü. Okuma ücretsiz, yinelemek mümkün. Yön güvenli ama K1'i zayıf gösterir. Kendiliğinden olması çok nadir (TAHMİN).
3. K4 araç katmanından gelen her beklenmedik hatayı modele "araç başarısız" diye veriyor; gerçek bir kod hatası `arm_error` olarak görünmeyebilir.

## K1, geçici (tek koşu, gerçek kapı)
| Dünya | Hüküm | Deney | Okuma bozulunca |
|---|---|---|---|
| W1 | SOFTWARE_BUG | 5 | aynı |
| W2 | MISCONFIGURATION | 4 | aynı |
| W3 | TWO_CAUSES | 6 | NOT_PROVEN |
| W4 | SOFTWARE_BUG | 4 | NOT_PROVEN |
| W5 | MISCONFIGURATION | 5 | NOT_PROVEN |

## Doğrulanamayan
Gerçek Gemini davranışı, gerçek token sayısı, Future AGI izi (bu denemelerde kapalıydı).

# Üçüncü denetim: ikinci pilottan önce son kollar

23 Aralık 2026. **Hüküm: GEÇTİ.** Engelleyici bulgu yok. K1 sonuçları geçicidir ve kol yazarlarına verilmemelidir.
Ham kayıt: `runs/audit_stage3/arms/third/`. Model SAHTE (yerel HTTP, yazılı senaryo); araç kutusu, kapı ve kopyalar gerçek; en çok 2 kopya. `src/gate/` ayrı denetimde, burada hakkında hüküm verilmedi.

## 1. Değişiklikler bir cevaba işaret ediyor mu?
- `git diff e4e7eef -- src/arms`: yalnız `common.py`, `k1.py`, `k4.py`. Depodaki beş dosya yazar odalarındakiyle bayt bayt aynı.
- Yazarlara giden altı ara mesaj okundu: hepsi sözleşme bilgisi; dünya, cevap veya pilot sonucu yok. Sonraki erişimler yalnız kendi odalarında, web yok.
- Gerekli değişiklik kuralı hükümler arasında tarafsız. K2, K3 ve K4 aynı metni alıyor; K2 = K3 istemi birebir aynı.
- Gün içi saat kuralı hiçbir hükmü öne çıkarmıyor ve saat diliminden söz etmiyor. Yalnız tarih dünyalarında (4 ve 5) ayırt edici. Kaynağı pilot değil, Aşama 2 kapı denetimindeki Karachi bulgusu; yani bir test dünyasından doğdu. **Raporda açıklanmalı.**
- Pilot kaynaklı değişiklikler (gövde zarfı, baştaki eğik çizgi, ücretsiz biçim hatası) `docs/pilot.md` içinde protokol kusuru olarak yazılı. Pilotta kapının ret nedeni HYPOTHESIS idi; yeni iki kural oradan çıkmıyor.
- Sızıntı taraması boş (`text.txt`).

## 2. Cümleler gerçek kodla uyuşuyor mu?
| Konu | Kanıt |
|---|---|
| Çalışmadan reddedilen kontrol ücretsiz, 10 kez | 11 denemede 10 ücretsiz, 11. ücretli |
| Çalıştıktan sonra değerlendirilemeyen kontrol ücretli | 10 -> 9 |
| İki kez bozulan ölçüm ücretli, kanıt değil | `repeated`, `measurement_failed`, `charged` doğru |
| Gereksiz alan adlandırılıyor, gereksiz eylem adlandırılmıyor | Dünya 5 dört alan adı; Dünya 2 adsız |
| Baştaki eğik çizgi isteğe bağlı | çizgisiz okuma çalıştı |
| Dışarıda bırakılan alan notu yalnız okumada | `toolbox/case.py`; ayrıca doğrudan çağrı |
| Yerine geçebilen eylem kabul, MEASUREMENT önerisi iade | yalnız kod okundu; iade ikinci denetimde çalıştırılmıştı |

## 3. Zincir
| Dünya | K4 ret türü | Sonra |
|---|---|---|
| 2 | MINIMAL, gereksiz eylem (iki ayrı öneri) | düzeltildi, kabul |
| 3 | DATA, `changed_fields` | düzeltildi, kabul |
| 5 | OTHER_TIMES | düzeltildi, kabul |
| 5 | MINIMAL, `unneeded_fields` | düzeltildi, kabul |
| 5 | DATA, `changed_fields` | düzeltildi, kabul |

- K3 de OTHER_TIMES ile reddedildi ve NOT_PROVEN kaydedildi. K2 kapısız olduğu için aynı yanlış çareyle bitti (beklenen).
- K1 gerçek kopyada 2, 3 ve 5'te tamamlandı, önerileri kabul edildi. **K1 hiç gerçek ret almadı**; ret onarımı yalnız sahte araçla sınandı.
- Tohum özeti bütün koşularda değişmedi, çıktı sızıntısı yok.
- **Başarısız koşular:** ilk denemede (`chain3_stdout.txt`) Dünya 5'in beş koşusu `gate_error` (RecursionError) verdi. Neden benim `FlakyLab` sarmalayıcımdı: kapı laboratuvarı kopyalayınca sonsuz özyineleme oluyordu. Sarmalayıcı düzeltildi, Dünya 5 yeniden koşuldu (`chain3b_stdout.txt`). Eski kayıtlar duruyor.
- Dünya 1 ve 4 bu turda koşulmadı.

## 4. Testler
- `pytest tests/test_arm_k1.py tests/test_arms_llm.py`: 70 geçti, 17 alt test geçti. Beş dünya dosyası artık depoda; eksikse test düşüyor (E3 bu iki dosya için kapandı). Bütün test takımı bu turda koşulmadı.
- Geçici kopyada 9 bilinçli bozma: 7'si yakalandı, 2'si yakalanmadı (`mutations.txt`).

## Küçük bulgular
1. K1'in `unneeded_fields` okuması ve durum yollarına eğik çizgi eklemesi bozulunca hiçbir test düşmüyor.
2. Kapı diğer saatleri yalnız Dünya 4 ve 5'te ölçüyor. İstem bunu bir koşul olarak söylüyor, ölçüldüğünü iddia etmiyor; raporda belirtilmeli.
3. Kapı denetiminin bulduğu, geri alınamayan alanların sessizce atlanması bu denetim sürerken değiştirildi; düzeltmenin yeterliliğine burada hüküm verilmedi.

## Denetim sırasında değişen kod
İlk zincirden sonra `gate.py`, `core/compare.py`, `core/types.py`, runner ve puanlayıcı değişti; `src/arms/` değişmedi. Bu yüzden yeni kopyada (`src_sha256_c.txt`) üç dünyanın bütün zinciri yeniden koşuldu: `chain3c_stdout.txt`, `chain3c.jsonl`, `chain_c/`. Kabul ve ret sonuçları aynı çıktı; tek fark, OTHER_TIMES reddinde artık HEALTHY de düşüyor. İki kol test dosyası yeni kodla da geçti (70). **Bu koşu biterken `gate.py` bir kez daha değişti** (şimdiki özet `3b39aceb8614...`, koşulan `b63e208c5087...`). Son hâliyle zincir KOŞULMADI. Kapı donunca `chain3c.py` yeniden koşulmalı.
