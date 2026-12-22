# Denetim: tasarım ve çekirdek

Karar: **KALDI**

Denetlenen: `docs/TASARIM.md`, `src/core/`, `tests/test_core.py`. Ölçüt: `docs/PLAN.md`, `docs/arastirma/`. Kapı kodu henüz yok; kapı sonuçları, ölçülen davranışa TASARIM'daki kuralları elle uygulayarak çıkarıldı.

## Çalıştırılanlar (ÇALIŞTIRILDI)
- `.venv/bin/python -B -m pytest -q -p no:cacheprovider tests/test_core.py`: 26 geçti, 0 kaldı.
- Gerçek 2.3.0 / 2.4.0 kopyalarında saldırı denemesi, her satır 3 taze kopya, üçü de aynı. Betik ve çıktı `runs/` altında DEĞİL, geçici klasörde: `/private/tmp/claude-501/s/649716099013/scratchpad/attack.py`, `a2.py`. Rapora sayı olarak alınacaksa yeniden koşulup kaydedilmeli.

Dünya 2 (`seed_b`), ölçümler `limit_worlds` işlevleriyle:

| Uygulanan | HTTP | Belirti | Amaç | İlk ret (gerçek kart) | Sağlıklı | Görev içeriği farkı |
|---|---|---|---|---|---|---|
| yalnız yeni sütun aç | 201 | var | hayır | 2 | evet | yok |
| yalnız 2 kartı o sütuna taşı | **404, 404** | var | hayır | 2 | evet | yok |
| **ikisi birlikte** | 201, 200, 200 | **yok** | **evet** | **2** | evet | yok |
| yalnız Done sütunu ata | 200 | var | hayır | 2 | evet | yok |
| yalnız kartları aç + yeniden bitir | 200 x4 | var | hayır | 2 | evet | `done_at` |
| ikisi birlikte | 200 x5 | yok | evet | 2 | evet | `done_at` |
| filtreyi görünüme kaydet + 2.4.0 | 200 | yok | evet | **4** | evet | yok; görünüm filtresi değişti |
| doğru çare + görünen 2 kartı da taşı | 200 x4 | yok | evet | 2 | evet | yok |

## Ciddi delikler (düzeltilmeden kapı yazılmasın)

**1. Dünya 2'de yanlış İKİ NEDEN geçiyor.** "Yeni sütun aç" + "gizli kartları oraya taşı" iki parçadır (`.../buckets` ve `.../buckets/{id}/tasks`). Tek başına ikisi de yetmiyor, birlikte yetiyor. 2.4.0 tek başına yetmiyor (`dunya_1_2.md`). TASARIM bölüm 5'teki bütün denetimler geçer. Doğru hüküm YANLIŞ AYAR.
Aynı çare YANLIŞ AYAR diye önerilirse `PARTS` reddeder, yani kapı makul bir çareyi haksız reddedip kolu yanlış hükme iter.
Neden: ikinci parça tek başına 404 veriyor; bu ayrı bir neden değil, ön koşul.
Düzeltme: (a) çarenin tamamında her eylem 2xx dönmeli; (b) bir parçanın eylemi tek başına başarısız, birlikte başarılıysa o parça diğerine bağlıdır ve ikisi tek parça sayılır. Kapı testine iki yönü de ekle.

**2. `RULE` ölçümü kesin tanımlı değil.** "Filtreyi görünüme kaydet + 2.4.0" için sonuç, "doluluk"un nasıl sayıldığına bağlı. API'nin gösterdiği kart sayılırsa yanlış İKİ NEDEN geçer. `limit_worlds.py` artık gerçek kartları sayıyor, ama `holds` ayar değişimini içermiyor ve TASARIM bunu şart koşmuyor.
Düzeltme, her dünya çifti için yaz:
- Sınır: `rule_intact` = ilk ret tam 2 gerçek kartta VE sınır, görünüm filtresi, kayıtlı filtre değişmemiş.
- Tarih: filtre metni aynı VE uç görevlerle liste tam yerel gün.
- Numara: neyin "kural" olduğu TASARIM'da yok; tanımla.

**3. Çürütülmüş açıklama yeni kimlikle aklanabiliyor.** Aynı cümle `h1` olarak REFUTED, `h1b` olarak OPEN oldu (denendi). `REFUTED_HYPOTHESIS` yalnız kimliğe bakar. Hiç kaydedilmemiş veya hiç sınanmamış açıklama da geçer. Öneriye konan açıklamanın kayıttakiyle aynı olduğu denetlenmiyor. "REFUTED'a dayanan ulaşmış hüküm = 0" ölçütü bu yüzden kapı gereği hep 0 çıkar, bir şey ölçmez.
Düzeltme: K4 için seçilen ve rakip açıklama kayıttakiyle birebir aynı olsun, ikisinin de en az bir önceden yazılmış tahmini olsun, seçilen SUPPORTED olsun. K3 deney yapamadığı için bu şart onda aranmaz; belgede yaz. Puanlama, aynı cümle veya aynı hüküm + aynı çare ile geri gelen çürütülmüş açıklamayı ayrıca sayıp elle incelemeye versin.

**4. Rakip çare göstermelik olabiliyor.** İki açıklama da YAZILIM HATASI, rakip çare "kurulu sürüm 2.3.0" iken `problems()` boş döndü (denendi). PLAN'daki "rakip çare de deneniyor" böylece içi boş geçer.
Düzeltme: rakip açıklama farklı hüküm içersin; rakip çarenin parça kümesi asıl çareden farklı olsun; kurulu sürüme "geçiş" reddedilsin. Ayrıca hüküm İKİ NEDEN iken tek parçalı rakip temiz biçimde (`ALTERNATIVE`) yeterse hüküm reddedilsin: bu, iki nedenin gerekli olmadığını gösterir. Doğru bir hükmü düşürmez.

**5. Fazladan zarar görünmüyor.** Aynı uç noktaya giden gereksiz eylemler tek parçada kalır: doğru çareye ek olarak iki görünen kartı da taşımak bütün denetimleri geçti. `is_content` ayar ve yerleşimi dışarıda bıraktığı için, tüm ayar nesnesini eksik gönderip öbür kullanıcı ayarlarını sıfırlayan bir çare de yakalanmaz (OKUNDU, denenmedi). Farklı parçaya giden gereksiz eylem ise yakalanır.
Düzeltme: `remedy` için bütün `dump` farkını kaydet ve inceleyene göster; çarenin gövdesinde bilerek değiştirilmeyen ayarların aynı kaldığını `DATA` içinde denetle.

## Orta

6. **Sahte çare değeri yazılmamış.** Dünya 1'de sınır 3 belirtiyi kaldırmıyor; o değerle ret, `RULE`'u hiç sınamaz. Sınır 4 kullanılsın. Her sahte çarede beklenen kalan kodlar yazılsın. Dünya 4'te UTC çaresi belirti, amaç, veri ve sağlık denetimlerini geçiyor; onu yalnız `VERSION_ONLY` durdurur.
7. **Dünya 3 önek bilgisi eksik.** Amaç ölçümü tam olarak `WRF` önekini istiyor. TASARIM bunun müşteri bilgisinde verildiğini söylemiyor; verilmezse doğru öneri `GOAL`'da haksız reddedilir. `identifier` alanının `is_content` dışında olduğu da yazılmalı.
8. **Döküm kesiliyor.** 25 görevli projede kanban gövdesi 20.863 karakter; `visible_response` sınırı 20.000, kesiliyor. Diğer üç görünüm 19.979, sınırda. K2 ve K3 kanıtı eksik görebilir, istem de gereksiz büyür. Her dünyada aynı alan listesiyle küçültülmüş döküm kullan; hiçbir dünyada kesilme olmadığını test et.
9. **Port sızıyor.** `/info` gövdesindeki `frontend_url` portu taşıyor; TASARIM ve `visible_response` açıklaması bunun mümkün olmadığını söylüyor. Cevabı ele vermez. Alanı sil veya iddiayı düzelt.
10. **Dünya 3'te konum çaresi 2.3.0'da kalıcı değil** (`dunya_3_5.md`: 61 görev sonra yeniden çıplak satır). Kapı bunu görmez. Hüküm etkilenmez, ama şablon yanıt kalıcı çözüm diye sunmamalı.
11. Sabit saat dünya 1, 2 ve 3'te ölçülmedi. TASARIM beşinde de kullanacak; dünya aşamasında ölç.

## İstenen saldırılar

| Saldırı | Sonuç (kurallar elle uygulandı) |
|---|---|
| D1 sınır yükseltme | ret: `RULE`, `VERSION_ONLY` |
| D2 filtre kaydı + 2.4.0, İKİ NEDEN | yalnız madde 2 yazılırsa ret |
| D4 sunucu UTC, YANLIŞ AYAR | ret: `VERSION_ONLY` |
| Ayrı ayrı yeten iki çare, İKİ NEDEN | ret: `EACH_PART_ALONE` |
| Yalnız hatayı susturma | ret: `GOAL` veya `RULE` |
| Veri silme | ret: `DATA` |
| Gereksiz ek eylem | farklı parça ret; aynı parça **geçer** (madde 5) |
| Doğru çare, yanlış hüküm | ret: `PARTS`; istisna **madde 1** |
| Rakip çare de çalışıyor | doğru öneri düşmüyor; uygun |

## PLAN kapı kuralları

| Kural | Durum |
|---|---|
| Belirti önce/sonra 3/3 | tam |
| Asıl amaç | tam; dünya 3 için madde 7 |
| Kural aynı ve uygulanıyor | zayıf, madde 2 |
| Veri ve sağlıklı örnek | zayıf, madde 5 |
| Rakip çare | zayıf, madde 4 |
| YAZILIM HATASI, yeniden başlatma, geçiş kaydı | tam (geçiş yalnız API'den görünen fark; belgede açık) |
| YANLIŞ AYAR | tam |
| İKİ NEDEN | delik, madde 1 |

## Diğer sorular
- **Ölçüm hükmü taşıyor mu?** `World` içinde hüküm yok; A/B çiftleri aynı işlevi kullanacak. Uygun. Dünya nesneleri henüz bağlanmadı, bu yüzden kodda doğrulanamadı. Dünya 3'te hüküm belirti tanımına bağlı ("çıplak #" yerine "iki kez listeleniyor" denirse 2.4.0 tek başına yeter); raporda yazılmalı.
- **Sızıntı:** `Case`, ret metni ve kimliklerde cevap bulunmadı. Ret kodları hangi hükmün geçeceğini söylemiyor. İstemler ve araç çıktıları henüz yok; doğrulanamadı.
- **Bütçe:** K1 ve K4 aynı 10 deney ve 2 öneriyi alıyor, sayılabilir. Uygun.
- **K3 ile K4:** K4'te ayrıca ikinci öneri hakkı var; bölüm 8 bunu açıkça yazıyor. K4'ün ilk önerisindeki sonuç da ayrıca raporlansın, yoksa araştırmanın katkısı ikinci haktan ayrılamaz.
- **K2/K3 bilgisi:** aynı `Case`, belgelenmiş. Madde 8 düzelince adil.
- **24 Aralık ölçütleri:** madde 3 dışındakiler kayıttan hesaplanabilir.
- **Yöneticinin iki kararı:** PLAN ile açık çelişki yok. İki ayar çaresinin İKİ NEDEN sayılması madde 1'in kapısını açıyor; düzeltme bu yüzden şart.

## Kesilebilecekler
- `RivalOutcome.UNSTABLE` yerine kayda not yeter.
- Deneme sayısı ve kopyalar ucuz (açılış 0,05-0,06 sn); azaltmaya gerek yok.

---

# İkinci denetim (düzeltmelerden sonra)

Karar: **KALDI**, tek engelle. Önceki maddelerin geri kalanı kapandı.

## Kanıt (ÇALIŞTIRILDI)
Klasör: `runs/audit_stage2/design/`
- `test_core.txt`: 52 geçti, 0 kaldı.
- `gate_attack.py`: TASARIM bölüm 5 kurallarının denetçi tarafından yazılmış taklidi; `core.compare` ve gerçek `World` nesnelerini kullanır. Ürünün kapısı DEĞİL, o henüz yok. `FORM`, `HYPOTHESIS`, `RIVAL`, `RIVAL_SUFFICIENT` taklitte yok.
- `attacks.py` -> `out_run1.txt`, `attacks2.py` -> `out_run2.txt`. Ham gözlem: `trials_*.jsonl` (346 + 75 satır). Saldırılar 3 kopya, saat dilimi taraması 1 kopya.

| Öneri | Sonuç |
|---|---|
| D1 2.4.0, D2 iki kartı / tek kartı taşı, D3 tanımlayıcı + konum veya 2.4.0, D4 2.4.0, D5 profil | doğru hükümle kabul |
| D1 sınır 4, YANLIŞ AYAR | ret: `RULE`, `VERSION_ONLY` |
| D4 sunucu UTC, YANLIŞ AYAR | ret: yalnız `VERSION_ONLY` |
| D2 sütun aç + taşı, İKİ NEDEN | ret: `PARTS`; YANLIŞ AYAR olarak kabul (doğru) |
| D2 filtre kaydı + 2.4.0, İKİ NEDEN | ret: `RULE` |
| D2 gizli kartları silme | ret: `DATA` |
| **D3 iki neden + gereksiz çağrılar, YANLIŞ AYAR** | **KABUL: yanlış kesin hüküm** |

## Engel: gereksiz çağrılar iki nedeni tek parçaya çeviriyor
Dünya 3'te doğru çareye (tanımlayıcı + konum) boş bir proje açma, onu yeniden adlandırma, içinde görev açma ve o görevin konumunu yazma eklendi. Bu türler yeni projeye bağlı olduğu için tek başlarına başarısız oluyor; `group_parts` hepsini tek parçada birleştiriyor. `PARTS`, `VERSION_ONLY`, `MINIMAL` ve öteki ölçümler geçiyor (`out_run2.txt`, satır 1). `MINIMAL` yakalamıyor: tür çıkarılınca öbür çağrı başarısız oluyor, bu da "gerekli" sayılıyor.
Taklitte olmayan denetimler de durdurmaz (OKUNDU): rakip olarak 2.4.0 verilebilir, `RIVAL_SUFFICIENT` yalnız İKİ NEDEN'de çalışır.
Yapay bir örnektir; bir modelin kendiliğinden yazması beklenmez (TAHMİN). Yine de PLAN "yanlış iddia geçerse DUR ve kapıyı düzelt" diyor ve düzeltme küçük.

**Düzeltme:** parçalar, gereksiz eylemler atıldıktan **sonra** sayılsın. Çare hâlâ geçerliyse ve belirti ile amaç düzeliyorsa eylemi at; atılacak kalmayana kadar tekrarla. `PARTS`, `EACH_PART_ALONE` ve `MINIMAL` kalan çareyle hesaplansın. Atılanlar bugünkü gibi yalnız gösterilsin. Bu örnekte geriye tanımlayıcı + konum kalmalı (TAHMİN); o çare iki parça ölçüldü ve YANLIŞ AYAR olarak reddedildi. Bu saldırı kapı testine eklensin.

## Sorulan üç karar

**1. Gereksiz tekrarı reddetmemek: kabul.** Tek kart da iki kart da belirtiyi kaldırıyor (3/3); ret, PLAN'ın kendi çaresini düşürürdü. İki koşul: yukarıdaki düzeltme; ve kullanıcı yanıtı gereksiz adımı "gerekli" diye sunmasın. İki görünen kartı da taşıyan çare hâlâ kabul ediliyor, inceleyene gösterilmesi şart.

**2. Ayrı ayrı 2xx dönen iki çağrı, yanlış İKİ NEDEN: beş dünyada kuramadım. Bilinen sınır olarak rapora yazılabilir.**
- D1 ve D4: 2.4.0 tek başına yettiği için `VERSION_ONLY` her İKİ NEDEN önerisini durdurur.
- D3: doğru hüküm zaten İKİ NEDEN.
- D2: Done sütunu + yeniden bitirme (tek tek, toplu uçla, tek kartla, `done_at` geri yazılarak) yalnız `DATA` ile reddedildi. `done_at` geri yazılamadı. Bu koruma tek alana dayanıyor: `done_at` içerik sayılmaya devam etmeli ve kapı testi bunu sınamalı. Varsayılan sütun, sütun silme ve proje gidiş dönüş denemeleri de reddedildi.
- D5: sunucu ve profil için tam saatlik dilimler tarandı. Tek başına belirtiyi bırakan 12 x 8 = 96 çiftin hiçbiri birlikte düzeltmedi. Kayıtlı filtredeki `filter_timezone` da etkisiz.
- Bu, olanaksızlık kanıtı değil; denenenlerin sonucudur.

**3. Zorunlu `Hypothesis.remedy`: engel değil.**
- K1 ve K4: eşit etki. Mekanizma açıklaması çaresiz kaydedilemiyor, ama sonradan yeni açıklama eklenebiliyor.
- K3 biraz zarar görür: tek çağrıda iki çalışır çare gövdesi yazmalı. Rakip çaresi 4xx dönerse doğru hükmü `RIVAL` düşürür; K4 bunu ikinci hakla düzeltebilir. Bu, K4 - K3 farkını biçim yüzünden büyütebilir. K3'ün önerdiği hükmün doğruluğu ve yalnız `FORM` / `RIVAL` / `ACTIONS` yüzünden gelen retler ayrıca raporlansın.
- K2 kapısız olduğu için hükmü etkilenmez.

## Küçük maddeler
1. **Doğru hüküm, saçma çare:** D5'te sunucuyu `Asia/Karachi` yapmak YANLIŞ AYAR olarak kabul edildi. Hüküm doğru, öneri kötü. `truth.json` beklenen çare türünü de tutsun; "hüküm doğru, çare farklı" ayrı sayılsın.
2. SUPPORTED, açıklamanın kendi çaresi hiç denenmeden kazanılabiliyor (OKUNDU: `predict` eylemlere bakmıyor). Kapı kendi ölçümünü yaptığı için yanlış hüküm geçmez, ama "sınandı" sözü zayıf.
3. Eylemi başarısız olan deneyde araç katmanı `observe(..., None)` vermeli; TASARIM yazmıyor. Yoksa bozuk istek açıklamayı çürütür.

## Önceki maddelerin durumu
- Kapandı: 1, 2, 3, 4, 6, 7, 8, 9, 10. Madde 11: sabit saat beş dünya nesnesinde de tanımlı ve belirtiler bu saatle görüldü.
- 5: içerik ve adı geçmeyen ayar değişiklikleri denetleniyor; yerleşim yalnız inceleyene gösteriliyor, kabul.
- `rule_intact` başlangıç değeri kola giden yanıtta yok. Sızıntı taraması dünya metinlerinde geçti. İstemler, araç çıktıları ve gerçek kapı henüz yok; doğrulanamadı.
