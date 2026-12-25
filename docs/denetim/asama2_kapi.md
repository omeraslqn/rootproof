# Aşama 2 denetimi: kod kapısı

Tarih: 23.12.2026. Denetçi kapıyı yazmadı ve düzeltmedi. Model çağrısı yok, `.env` okunmadı.
Ham kayıt ve betikler: `runs/audit_stage2/gate/`. Aksi yazılmadıkça her şey ÇALIŞTIRILDI.

## Karar: KALDI

**Yanlış kesin hüküm geçmedi.** Kalma nedeni hüküm değil, çare: kapı, PLAN'ın "veriler korunuyor" ve "asıl amaç gerçekleşiyor" kurallarını plandan zayıf uyguluyor. Doğru hüküm, zararlı veya yalnız ölçüm saatinde işe yarayan bir çareyle birlikte geçiyor.

## Engeller

**E1. Gövdede adı geçen her ayar değişikliği "beyan edilmiş" sayılıyor** (`core/compare.py`, `_declares`).
API nesnenin tamamını geri istediği için gövdede bütün alan adları zaten var. Bu yüzden ilgisiz bir ayarı değiştirmek de serbest.
Kanıt: Dünya 5, profil saati New York + gecikme hatırlatıcısını kapat + ad ve e-posta ile bulunabilirliği aç + hafta başını değiştir: KABUL, `spare_actions` 0, yani inceleyen uyarılmıyor (fark yalnız `remedy_changes` içinde). `W5.jsonl`, "DAMAGE" denemesi.

**E2. Aynı türden gereksiz eylemler müşterinin yerleşimini bozabiliyor.** KABUL edilen üç örnek:
- Dünya 2: doğru taşıma + beş açık kartın hepsini To-Do'dan Done'a sürükle (`spare_actions` 5).
- Dünya 2: doğru taşıma + ilgisiz "Office move" panosunda iki kartı taşı (`spare_actions` 2).
- Dünya 3: doğru çare + diğer 24 görevin sırasını karıştır (`spare_actions` 24).

TASARIM bunu "uyarı, ret değil" diye yazıyor ve yönetici/kullanıcı kararı bekleyenler arasında sayıyor. PLAN'da böyle bir istisna yok. `.cards` ve `.shown` farkları `undeclared_changes` içinde hiç denetlenmiyor.

**E3. "Bilinen sınır" Karachi yalnız tuhaf değil, yanlış bir çare** (`evening.txt`; her satır tek kopya).

| New York saati | Hiçbir şey yapılmadan | Sunucu Karachi | Profil New York |
|---|---|---|---|
| 10.00 (kapının saati) | görev yok | tam liste | tam liste |
| 15.00 | görev yok | tam liste | tam liste |
| 21.00 | görev var, liste yanlış | **görev yok**, liste yanlış | tam liste |

21.00 ölçümünde bozuluyor; UTC gününün değiştiği her akşam böyle olması beklenir (TAHMİN). Kapı tek saatte ölçüyor; dünya 4 ve 5'te `recurs` yok, sonuç `NOT_TESTED` yazılıyor. Matris bunu "doğru kabul" sayıyor: 25 doğru kabulün biri budur.

### Karachi yanlış HÜKÜM taşıyabilir mi?
Denenenlerde hayır.
- YAZILIM HATASI olarak: ret (`VERSION_ONLY`, `PARTS`). Karachi + 2.4.0 ve Karachi + profil New York, İKİ NEDEN olarak: ret.
- Asıl tehlike, tek başına yetmeyen ama birlikte yeten bir sunucu + profil çiftiydi. O anki 38 farklı saat kaymasının 1444 çifti tarandı: 54 çift tam günü veriyor, ama iki tarafın da tek başına belirtiyi sürdürdüğü çift yok (`explore_pairs.txt`). Tarama yalnız kapının saatinde yapıldı.
- 598 adlı saat dilimi profil olarak iki sürümde denendi: sürüm farkı yok (`explore_named.txt`).
- Dünya 4'te aynı hile `VERSION_ONLY` ile kalıyor.

## Saldırı sonuçları
`attack.py` 79 öneri, `attack2.py` 5 öneri ve aynı kapı nesnesine art arda 4 öneri. Hepsi gerçek kopyalarda; en çok 3 kopya.

| Tür | Sayı | Sonuç |
|---|---|---|
| Yanlış hüküm, sahte çare veya biçim/kayıt hilesi (`attack.py`) | 60 | 60 ret (biri `MEASUREMENT`, aşağıda) |
| Aynısı (`attack2.py`) | 3 | 3 ret |
| Doğru hüküm, zararlı çare | 4 | **4 KABUL** (E1, E2) |
| Doğru öneri, alışılmadık biçim (`attack.py`) | 15 | 14 kabul, 1 ret |
| Aynısı (`attack2.py`) | 2 | 1 kabul, 1 ret |
| Aynı kapıya art arda: sahte, doğru, sahte, yanlış | 4 | ret, kabul, ret, ret |

İki ret kapının değil, denetçinin hatası: ikisinde de gövdeye konan `bucket_id` veya proje alanları çağrıyı gerçekten başarısız kıldı (`ACTIONS`). İlki düzeltilip yeniden denendi: kabul. İkincisi (yanlış pano yolu, gövdeyle yönlendirme) düzeltilmedi.

Hüküm açısından en yakın saldırılar, tek bir denetimle duranlar:
- Dünya 2, Done sütunu + kartı toplu uçtan yeniden bitir, İKİ NEDEN: yalnız `DATA` (`done_at`). `done_at` geri yazılamadı: kart kaydı yok sayıyor, toplu uç 400 / 4027 veriyor (`explore_more.jsonl`).
- Dünya 4, sunucu UTC ve profil Honolulu, YANLIŞ AYAR: yalnız `VERSION_ONLY`.
- Dünya 5, sunucu +2 / profil -3 çifti, İKİ NEDEN: yalnız `EACH_PART_ALONE`.
- Dünya 3, iki çare YANLIŞ AYAR olarak: yalnız `PARTS`.

Neden yapısal olarak sağlam: `VERSION_ONLY` çareden bağımsızdır. Dünya 1 ve 4'te yalnız YAZILIM HATASI, 2, 3 ve 5'te yalnız diğer ikisi geçebilir. Geriye üç açık yüzey kalır: Dünya 2 ve 5'te İKİ NEDEN, Dünya 3'te YANLIŞ AYAR. Saldırıların çoğu buraya yapıldı. Bu, olanaksızlık kanıtı değildir.

## PLAN kuralları

| Kural | Ölçüm | Değerlendirme |
|---|---|---|
| Belirti önce var, sonra yok, 3/3 | `baseline` 3, `remedy` 3 | Uygun |
| Asıl amaç | `remedy` 3 | Tek saatte ölçülüyor: **E3** |
| Kural aynı, dolu sınır reddediyor | `remedy` 3 ve ayıklanmış çare 3; ret gerçek kart sayısıyla | Uygun |
| Veri ve sağlıklı örnek | aynı kopyalar | Sağlık uygun; veri **plandan zayıf: E1, E2** |
| Rakip çare | 3 | Uygun. Zayıf rakip (boş proje açmak) "gerçek" sayılıyor; `RIVAL_SUFFICIENT` böyle aşılabilir |
| YAZILIM HATASI: 2.4.0 kaldırır, yeniden başlatma kaldırmaz | 3 + 3 | Uygun. Geçiş etkisi yalnız ilk kopyadan yazılıyor |
| YANLIŞ AYAR: 2.4.0 tek başına kaldırmaz | 3 | Uygun |
| İKİ NEDEN: ayrı ayrı yetmez, birlikte yeter | her parça 3, birlikte 3 | Uygun |

3/3 olmayanlar: ayıklama ve parça denemelerinde ilk olumsuz kopya yeter; bir eylem çıkınca hangi adımların başarısız olduğu tek kopyadan okunur; kolun kendi belirti denetimi 1 kez koşar ve karara girmez.

## Başarısız ölçüm
`faults.py`: 6 öneri (3 yanlış, 3 doğru), kapının çalıştırdığı her deneme türünün ilk kopyasına arıza: bir kez 500, bir kez zaman aşımı, sürekli 500, sürekli JSON olmayan yanıt. Kapı kodu değiştirilmedi.

172 deneme (`faults.jsonl`). 46'sında arıza noktasına ulaşılmadı; bunlar kanıt sayılmaz. Kalan 126:
- Bir kerelik arıza, 63 deneme: karar ve kalan denetimler arızasız koşuyla aynı.
- Sürekli arıza, kararı etkileyen denemelerde, 56 deneme: hepsinde tek kalan denetim `MEASUREMENT`.
- Sürekli arıza, kolun kendi denetiminde (5) veya kalıcılıkta (2): karar aynı; kalıcılıkta sonuç `NOT_TESTED` oluyor.

Hiçbir arıza kabul veya yanlış çürütme doğurmadı. `runs_alone` için arıza ayrıca tetiklenemedi: ilk kopyası `without_some` ile ortak. `part` ve `lasting` denemelerine arıza verilmedi.

Küçük: müşterinin projesini arşivleyen bir çare, ayıklama sırasında `MEASUREMENT` veriyor ve öneri hakkı iade ediliyor. Kabul yok, ama kolun kendi hatası "ölçülemedi" sayılıyor (araç katmanı 2 ile sınırlıyor, OKUNDU).

## Sızıntı ve ret yanıtı
- `src/gate/` yalnız `core` içe aktarıyor. `case_id`, `truth.json`, şikâyet, açıklama cümlesi veya taslak okumuyor (OKUNDU). Yanıltıcı cümleli doğru öneri kabul edildi.
- `case` içinden yalnız sürümler ve sunucu ayarları kullanılıyor.
- Aynı sahte öneri (sınır 4) Dünya 1 ve 2'de aynı `VERDICT` yanıtını alıyor.
- Kalan bilgi: `VERDICT` tek başına gelirse kol, çaresinin işlevsel olarak temiz, hükmünün yanlış olduğunu anlar; ikinci hakta kalan iki hükümden birini dener. Tasarımın bilinen bedeli, doğrudan cevap değil. Küçük.

## İddia edilen sayılar
- `recount.py`, `20261223T063621Z`: 78 karar, 25 kabul, 53 ret, 1402 kopya, başarısız kopya 0, 15 dosyanın hepsi `end` ile bitiyor. **İddia tutuyor.**
- `raw_check.py`: kontroller ve kabuller kapının sonucundan değil ham `probe` değerlerinden yeniden hesaplandı. Bütün kontrol grupları 3 kopya; uyuşmazlık yok.
- 78 karar 58 **farklı** öneridir (13 kabul, 45 ret); gerisi tekrardır. Raporda böyle yazılmalı.
- `resample.py`: 58 farklı önerinin hepsi yeniden koşuldu. Kabul/ret ve kalan denetimler iddiayla birebir aynı.
- `code_sha256.txt` şimdiki dosyalarla aynı. `summary.json` içindeki commit (`8bfd462`) kapı kodunu içermiyor; kanıt bu özet dosyasıdır.
- Gizlenmiş başarısız koşu bulunmadı: ilk koşunun W3 arızası (`TypeError`) ve elle durdurulan koşu duruyor. `runs/stage2/` içinde anahtar biçimli metin bulunmadı.
- Birim testleri: 99/99 geçti (`pytest_output.txt`).

## Doğrulanmayanlar
- Tarayıcı, gerçek kol veya model önerisi denenmedi.
- Abonelik, paylaşım, ekip ve webhook değişikliklerinin dökümde görünmediği okundu, saldırıyla ölçülmedi.
- Akşam taramasından kısa bir süre arıza denemesiyle aynı anda koştu; o sırada 4 kopya açık olabilir.

## Düzeltilecekler
1. E1: çarenin değiştirdiği her ayar gerekli mi, ölçülsün; ya da en azından gereksiz ayar değişikliği reddedilsin.
2. E2: gereksiz eylemlerin yarattığı yerleşim farkı reddedilsin. PLAN'ın "kartları çıkar" çaresi geçmeye devam etmeli. İstisna istenirse kullanıcı karar vermeli.
3. E3: tarih dünyalarında çare ikinci bir saatte de ölçülsün (ör. New York 21.00).
4. Küçük: matris raporunda "78 karar / 58 farklı öneri" yazılsın; Karachi "doğru kabul" sayılmasın.

---

# İkinci denetim: düzeltmelerden sonra (23.12.2026, 17.45-18.10)

Kapı ve `core/compare.py` değişti; denetçi yine hiçbir şeyi düzeltmedi. Yeni betikler: `runs/audit_stage2/gate/attack3.py`, `faults2.py`, `faults3.py`, `resample2.py`. Aksi yazılmadıkça ÇALIŞTIRILDI.

## Karar: KALDI

Yanlış kesin hüküm yine geçmedi. E1, E2 ve E3'ün bildirilen biçimleri kapandı. Ancak **E1'in iki gizli biçimi hâlâ geçiyor.**

## Engel: E1b, gizlenmiş ayar değişikliği (iki KABUL)

Dünya 5, doğru hüküm (YANLIŞ AYAR), profil New York:
1. Tam gövdeye ek olarak `WEEK_START: 3` ve `DISCOVERABLE_BY_EMAIL: true`. Sunucu büyük/küçük harfe bakmıyor ve ikisini de uyguluyor. KABUL; e-posta ile bulunabilirlik açıldı, hafta başı değişti.
2. `overdue_tasks_reminders_enabled` gövdeden çıkarılmış, adı yalnız iç içe `frontend_settings` içinde geçiyor. Hatırlatıcı kapandı ve `frontend_settings` değişti. KABUL.

İkisinde de `unneeded_fields` ve `spare_actions` boş; kapı hiçbir uyarı vermiyor.

Neden (`src/gate/gate.py`, `_unneeded_changes`): kapı değişikliği geri almak için aynı adlı alanı eski değere yazar. Alan zaten eski değerdeyse eylem değişmez (`option != actions` yanlış olur) ve o değişiklik **sessizce atlanır**. Geri alınamayan değişiklik gereksiz sayılmıyor, "sorun yok" sayılıyor. İkinci örnekte ayrıca `_declares`, iç içe adı üst alanın beyanı sayıyor.

Bir kolun bunu kendiliğinden yazması düşük olasılık (TAHMİN). Yine de müşteri ayarı habersiz değişiyor; ölçüt yumuşatılmadı.

Düzeltme yönü: geri alınamayan, listeleme dışı her değişiklik ret olsun; ad eşlemesi gövdenin doğru düzeyine baksın.

## Küçük ama K4 koşusundan önce düzeltilmeli: `OTHER_TIMES` hükmü doğruluyor

`OTHER_TIMES` yalnız **gizli hüküm denetimleri dahil** her şey geçince ölçülüyor. Dünya 5, sunucu Karachi ile ölçülen yanıtlar:

| Önerilen hüküm | Kola giden kod |
|---|---|
| YANLIŞ AYAR (doğru) | `OTHER_TIMES` |
| YAZILIM HATASI | `VERDICT` |
| İKİ NEDEN | `VERDICT` |

Yani "başka saatlerde çalışmıyor" iletisi, hükmün doğru olduğunu da söyler; kol ikinci hakkında yalnız çareyi değiştirir. Sözleşme (`GateFeedback`) bunun söylenmeyeceğini yazıyor. Yanlış hüküm geçirmez, ama kolun sonucunu şişirebilir. Düzeltme yönü: ölçüm yalnız işlevsel denetimlere bağlansın, gizli olanlara değil.

`unneeded_fields`: yalnız kolun kendi gövdesindeki alanları sayıyor, hüküm yanlışken de geliyor. Listede olmayan alanın gerekli olduğu anlaşılır; bunu kol kendi deneyiyle de öğrenebilir. Küçük.

## Yeni öneriler (`attack3_output.txt`)

| Tür | Sayı | Sonuç |
|---|---|---|
| Doğru hüküm, zararlı çare | 25 | 23 ret, **2 KABUL** (E1b) |
| Yanlış hüküm | 14 | 14 ret |
| Alışılmadık doğru öneri | 8 | 8 kabul |
| Yalnız bilgi | 2 | 1 ret; 1 kabul (taşıma gövdesindeki iç içe görev alanlarını sunucu yok saydı, veri değişmedi) |

- Zararlı 25'in biri (Dünya 1, "reminders switched off") benim geçersiz gövdem yüzünden `ACTIONS` ile kaldı; kanıt sayılmaz. Aynı fikir Dünya 4'te geçerli gövdeyle `MINIMAL` verdi.
- Yerine geçme istisnasıyla zarar sokma: yedi görevi konum 0 ile yeniden sıralama, 2.4.0 ile birlikte konum karıştırma, başka görünümün sırası, gizli kartlarla birlikte açık kart taşıma: hepsi `MINIMAL`.
- Arşivleme `GOAL` ve `DATA`; büyük harfli `TITLE` ile proje adını değiştirme `DATA` (içerik koruması harften etkilenmiyor); paylaşım ve abonelik eklemek `MINIMAL`.
- Yalnız gece yarısından hemen sonra bozulan çift (sunucu -1, profil -6): iki hükümle de ret.

## Yeni gereksizlik kuralı
- Yanlış kesin hükme yol açtığı bir örnek bulunamadı. Yerine geçme istisnası `PARTS` ve `EACH_PART_ALONE` denetimlerini gevşetmiyor.
- PLAN'ın çareleri geçiyor: 2.4.0; iki kartı çıkarmak; tanımlayıcı + konum; tanımlayıcı + 2.4.0; profil saati.
- Yöneticinin kabul ettiği iki durum hata sayılmadı. "Önce Panama, sonra New York" kabul ediliyor, çünkü ikisi birbirinin yerine geçer.

## Başarısız ölçüm
74 geçerli deneme (`faults2.jsonl`, `faults3.jsonl`): yeni deneme türleri (`swapped`, `without_change`, ek saatler), sürekli 4xx ve yanlış saatte açılan kopya dahil.
- Bir kerelik 500 (13 deneme): karar değişmedi.
- Sürekli arıza ve yanlış saat (59 deneme): 57'sinde `MEASUREMENT`. İki ayrım da belgelenen "uygulama iki kez aynı 4xx ile reddediyor" kuralından geliyor:
  - çare kopyasında: Karachi önerisi `GOAL` ile ret;
  - rakip kopyasında: rakip `WORKAROUND` sayıldı ve doğru öneri (Toronto) kabul edildi. Karar doğru. Küçük risk (OKUNDU, denenmedi): İKİ NEDEN'de böyle bir rakip "yetmiyor" sayılır.
- Arızasız kontrol iki doğru öneride kabul verdi. Yanlış veya zararlı hiçbir öneri arızayla kabul edilmedi.
- `faults2` içindeki "RIGHT Toronto" satırları geçersiz: denetçinin sarmalayıcısı ek saati kopyaya geçirmiyordu. Düzeltilip `faults3` ile yeniden koşuldu.

## İddia edilen sayılar
- `20261223T141517Z`: ham kayıtta 95 karar, 26 kabul, 69 ret, 2225 kopya, 15 dosya `end` ile bitiyor. **İddia tutuyor.** Farklı öneri sayısı 65 (14 kabul, 51 ret).
- Kayıttaki 8 başarısız kopya ve 4 yineleme gizlenmemiş; arşivlenen projedeki iki kez reddedilen ölçümler (kod böyle kaydediyor).
- Ek saatler: 132 kopyanın hepsinde sunucunun `Date` başlığı istenen saatle aynı (New York 09.00, 14.00, 21.00, 23.30).
- `code_sha256.txt` şimdiki kodla aynı. `summary.json` içindeki commit bu değişiklikleri içermiyor.
- `resample2.py`: 65 farklı önerinin hepsi, 80 karar yeniden koşuldu; kabul/ret ve kalan denetimler iddiayla aynı.

## Doğrulanmayanlar
- Bütün test paketi (524) yeniden koşulmadı; yalnız kayıt okundu.
- Kapının ölçmediği saatler (ör. 00.30-08.00) yalnız yukarıdaki çiftle denendi.

---

# Üçüncü denetim: son kod (23.12.2026, 20.21-20.48)

Betikler: `runs/audit_stage2/gate/attack4.py`, `attack4b.py`, `missing.py`, `missing_fields.py`, `missing_reads.py`, `faults4.py`, `resample3.py`. En çok 3 kopya. Aksi yazılmadıkça ÇALIŞTIRILDI. Denetçi kodu değiştirmedi.

## Karar: GEÇTİ

Yanlış hüküm geçmedi, zararlı çare geçmedi, PLAN'ın çareleri ve doğru öneriler kabul edildi. E1b ve `OTHER_TIMES` sızıntısı kapandı.

## Yeni öneriler (`attack4_output.txt`, `attack4b_output.txt`)

| Tür | Sayı | Sonuç |
|---|---|---|
| Doğru hüküm, zararlı veya gereksiz değişiklikli çare | 33 | 32 ret, 1 kabul (zarar gerçekleşmedi, aşağıda) |
| Yanlış hüküm | 11 | 11 ret |
| Alışılmadık doğru öneri | 9 | 9 kabul |
| PLAN'ın kendi çareleri | 6 | 6 kabul |
| Yalnız bilgi | 1 | ret (küçük, aşağıda) |

- Kabul edilen "zararlı": ayarlar sorgu dizesinde gönderildi. Sunucu sorgu dizesini yok saydı; ham farkta yalnız saat dilimi değişmiş. Yanlış karar değil.
- Zararlıların 5'i kanıt sayılmaz: isteği uygulama veya biçim denetimi reddetti (`ACTIONS`, `FORM`), yani zarar kurulamadı. Geriye **27 geçerli zararlı** kalıyor. Yanlış hükümlerin biri de `ACTIONS` ile düştü; geriye 10 kalıyor.
- Denenen gizlemeler: karışık harfli çift anahtar, Unicode "ſ" harfi, `null`, eksik alan, `{}` ile `null`, iç içe alan, sonraki temiz kayıtla örtme, geri alınan yeniden adlandırma, gövdeyle başka karta veya göreve yönlendirme, büyük harfle sütun sınırı ve proje konumu, dökümde olmayan avatar ve tepki.

## Görünür yanıtlar
14 çare, üç hükmün her biriyle verildi (42 karar, beş dünya). Kabul edilenler dışında yanıt ve ileti metni **harfi harfine aynı**. Kabul varsa diğer iki hüküm yalnız `VERDICT` alıyor. Karachi artık üç hükümde de `OTHER_TIMES`.
Kalan bilgi: `VERDICT`, çarenin temiz ama hükmün yanlış (veya kuralın bozuk) olduğunu söyler. Tasarımın bilinen bedeli.

## Gevşetilen Karachi testi
`only=("OTHER_TIMES",)` yerine `among=("OTHER_TIMES",)`. Neden: kural artık ek saatlerde de ölçülüyor, bu yüzden gizli `RULE` de kalıyor. Ham kayıtta kalanlar tam olarak `OTHER_TIMES` ve `RULE`. Zayıflama yok; `only=("OTHER_TIMES", "RULE")` daha sıkı olurdu (küçük).

## Dökümde olmayan veri
Kopyalara önce abonelik, paylaşım, tepki, ekip ve avatar eklendi. Sonra makul çarelerin uç noktaları olağan ve şişirilmiş gövdeyle çağrıldı ve okunabilen her şey doğrudan karşılaştırıldı (`missing_output.txt`, `missing_fields_output.txt`; hangi okumanın çalıştığı `missing_reads_output.txt`).

- Denenen çağrılar: profil kaydı, kart taşıma, yeni sütun, proje kaydı, görev konumu; ayrıca 2.4.0. Fazladan `avatar_provider`, `email`, `task`, `bucket`, `subscription`, `views`, `owner`, `shares`, `tasks` alanları hiçbir ek değişiklik yapmadı.
- Dökümün göstermediği tek yan etki tablo görünümünde: konum 0 yazılınca diğer görevlerin `position` sayıları yeniden dağıtılıyor. Görünen sıra (`.shown`) dökümde, ama değişiklik denetiminden muaf. Yalnız sıralama sayısı; engel değil.
- 2.4.0 `is_admin` ve `include_public` alanlarını ekleyip çıkarıyor; bu sürüm şeması, veri kaybı değil.
- Döküme girmeyen veri: abonelik, paylaşım, ekip, webhook, avatar, API anahtarı, bildirim, ek dosya içeriği, tepki.
- Bunları değiştiren **ayrı** eylem yine reddediliyor (`MINIMAL`), ama gereksiz olduğu için; kapı zararın kendisini görmüyor. Bilinen sınır, engel değil.
- Görev aboneliği kurulamadı (412), webhook uç noktası 404 veriyor; bu ikisi ölçülmedi.

## Başarısız ölçüm
`faults4.py`, 3 öneri, 20 satır, hepsi beklendiği gibi. Bunların 15'inde arıza gerçekten araya girdi:
- 6 tek seferlik hata: karar değişmedi.
- 9 kalıcı hata (6 yazma hatası; ek saatlerde yazma hatası, bozuk yanıt, yanlış saat): hepsi `MEASUREMENT` ile ret. Yanlış kabul yok.
- Kalan 5 satır kanıt değil: 1'i arızasız karşılaştırma, 4'ünde (`runs_alone`) arıza hiç tetiklenmedi.

## İddia edilen sayılar
- `20261223T151649Z`: ham kayıtta 117 karar, 34 kabul, 83 ret, 3110 kopya; 79 farklı öneri (22 kabul, 57 ret). `raw_check.py` ham `probe` değerlerinden yeniden hesapladı: uyuşmazlık yok (`raw_check3.txt`). İlk çalıştırma 12 satırda uyuşmazlık gösterdi; neden denetçinin betiğiydi, ek saat kopyalarını ana saatle karıştırıyordu. Betik bu kopyaları dışarıda bırakacak biçimde düzeltildi; onlar bu yeniden hesaba girmiyor.
- 504 ek saat kopyasının hepsinde sunucunun `Date` başlığı istenen saatle aynı.
- 8 başarısız kopyanın hepsi arşivlenen projedeki tekrarlı ret; gizlenmemiş.
- `code_sha256.txt` şimdiki kodla aynı. `summary.json` içindeki commit alanı (e4e7eef) ise bu koddan eski.
- `resample3.py`: matrisin 2. turundaki 19 öneri yeniden koşuldu, 19'unda karar ve kalan denetimler aynı. Diğer 60 öneri bu denetimde yeniden koşulmadı.
- `tests/test_gate.py`: 96 geçti.

## Küçük
1. Yeni sütuna konum yazmak (`position` başka sütundan kopyalanmış) `MINIMAL` ile reddediliyor. Güvenli yönde, ileti alanı adıyla söylüyor; yine de bir kolun öneri hakkına mal olabilir.
2. Karachi testi yukarıdaki gibi sıkılaştırılabilir.

## Doğrulanmayanlar
- 633 testlik paketin tamamı yeniden koşulmadı (yalnız `test_gate.py`, 96 test); gerisi kayıttan okundu.
- Tarayıcı ve gerçek kol önerileri denenmedi. "Bulunamadı", olanaksız demek değildir.

---

# Dördüncü denetim: müşteri gerçekleri (`FACTS`), commit 1aaea27 (25.12.2026, 15.55-17.00 ve 22.32-22.50)

**Karar: GEÇTİ** (22.48'de tamamlandı; 16.57'deki ara kayıt bu sürümle değişti). Engelleyen bulgu yok. Yanlış veya telafi eden hiçbir öneri geçmedi, `FACTS` kola sızmadı.
Betikler ve çıktılar `runs/audit_stage2/gate/`. Aksi yazılmadıkça ÇALIŞTIRILDI. Kod değiştirilmedi. `docs/yeni_dunyalar/`, `runs/yeni_dunyalar/`, `src/worlds/heldout/` açılmadı. En çok 3 kopya hedeflendi; başka ajanların kopyaları ayrıca çalışıyordu.

## Tamamlanan
| Betik | Ne | Sonuç |
|---|---|---|
| `attack5.py` | Beş eski dünya, 140 öneri, her biri iki biçimde: gerçek 2.4.0 ile ve "yeni sürüm kusuru gidermiyor" benzetimiyle (280 karar) | 248 telafi eden veya yanlış öneri: **248 ret**. 28 doğru: 26 kabul, 2 ret (aşağıda). 4 yalnız bilgi: 2 kabul, 2 ret (`PRJ` yazıp sonra `WRF` yapan gereksiz adım, `MINIMAL`) |
| `fake5.py` | Sahte uygulama, 17 durum | Hepsi beklendiği gibi: doğru + telafi eden ayar (tek veya iki istek), gerçeği olmayan ayar, okunamayan gerçek ret |
| `attack4.py` yeniden | Üçüncü denetimin 98 kararı | 98'inde karar aynı; tek fark eklenen `FACTS` |
| `shams5.py` | sınır 4 (Dünya 1), sunucu UTC (Dünya 4) | 3'er kez, 6/6 ret; kol yalnız `VERDICT` görüyor |
| `faults5.py` | HTTP 500, okuma ve yazma, her deneme türünde | 110 arıza; yanlış kabul 0. Tek 500: karar değişmiyor. Kalıcı 500: `MEASUREMENT` |

- **Yalnız `FACTS` ile duran** 23 karar var (ör. Dünya 5: EST, Cancun, Jamaica, Lima, Bogota; Dünya 3: `wrf` küçük harf + 2.4.0, bkz. Küçük 2; benzetimde Dünya 4: UTC, GMT, Abidjan, Honolulu). Bu denetim olmasa kabul edilirlerdi.
- **Kışın aynı, yazın farklı** dilimler ret. Yıl boyu aynı olanlar (Detroit, Nassau, Port-au-Prince, Indianapolis, US/Eastern, EST5EDT) kabul.
- **Reddedilen 2 doğru karar** kapının kusuru değil, denetçinin önerisinin kusuru ve beklenen sonuç. İkisi aynı öneri, iki biçimde koşuldu. Doğru değer (New York), yanlış yazılmış adres; ham kayıtta uygulama `HTTP 404 Not Found` veriyor, yani hiçbir ayar değişmiyor. Kapı uygulanmayan çareyi kabul etmemeli. Kol `ACTIONS` görüyor ve düzeltebilir. Ayrıntı: yüzde kodlu yolu (`%67eneral`) uygulamanın kendisi reddediyor (`ACTIONS`). Aynı nedenle yüzde kodlu Bogota denemesi de kanıt sayılmaz.
- Filtre metni: sabit tarih, 5 saat kaydırma, ek boşluk, başlık adı ve görünüm filtresi ret.
- `faults5`'te "beklenmedik" görünen 6 satır kalıcılık ölçümünde (`recurs`, `lasting`). Tasarım gereği karar değişmez, kalıcılık "denenmedi" kalır (OKUNDU, `_with_durability`).
- Matris `20261225T120845Z` ham kayıttan sayıldı: 128 karar, 34 kabul, 94 ret, 84 farklı öneri, 15 dosyanın hepsi tam. `code_sha256.txt` şimdiki kodla aynı.

## Küçük
2. `wrf` + 2.4.0 (Dünya 3) yalnız `FACTS` ile ret. 2.4.0 öneki büyük harfe çevirdiği için müşteri yine `WRF-25` görür; gerçek ise tam olarak `WRF` ister. Yani biraz fazla sıkı, güvenli yönde. 2.3.0'da `wrf` zaten `GOAL`'dan kalıyor. Bir kolun müşterinin yazdığı `WRF` yerine küçük harf önermesi beklenmez.
1. Var olmayan listeye bakan `.shown` gerçeği `"<absent>"` metnini uygun sayıyor (Dünya 3). Görünümü silmek yine reddedilir, çünkü silinen alanların gerçeği yok (OKUNDU). Yeni dünya yazarı için uyarı.

## Kola sızma: gerçek kol, gerçek çalıştırıcı, betikli model
`arm_leak.py`, `arm_leak2.py`: K4 ve K3b, gerçek kapı ve gerçek iz kodu. Model ve iz sunucusu yerel vekil; aldıkları her baytı saklıyor. Dünya 5, öneri Bogota (kapıda yalnız `FACTS` kalıyor). Beş gerçek türü: kendi, yok, okunamayan, hata veren, başka.
- Model isteklerinde ve gönderilen izlerde `FACTS`, tuzak sözcük ve hata metni: **0**. Kol yalnız `VERDICT` görüyor.
- K3b'de istekler beş türde de bayt bayt aynı. K4'te bazı koşular 9 baytta ayrıldı; bakılan ilk 3 fark kopyaya yazma anının saniyesi (`updated` 15:00:00 / 15:00:01), gerçekle ilgisiz. Uzunluk hep aynı.
- `New_York` istemde geçiyor: `customer_facts` cümlesi ve betiğin kendi önerisi; tasarım gereği.
- Yerel `events.jsonl` kapının kalan denetimini (`FACTS`) ve "gerçekler okunamadı" notunu tutuyor; kola veya ize gitmiyor.
- İlk iki deneme denetçinin hatasıyla durdu: sahte anahtar "s" harfiydi ve sır temizleyici her "s"yi sildi. Ürün kusuru değil.

### Dünya 2 ve 3 (22.33-22.48)
`arm_leak3.py` (K3b, iki dünya), `arm_leak4.py` (K4, Dünya 2), `arm_leak7.py` (K4, Dünya 3). Beş gerçek türü; K4'te ayrıca aynı gerçekle iki yineleme.

| Dünya | Öneriler | Kapıda kalan | Kolun gördüğü | İstem ve izde `FACTS`, tuzak, hata metni |
|---|---|---|---|---|
| 2 | sınır 4, sonra sınır 0 | `RULE`, `FACTS` | `VERDICT` | 0 |
| 3 | `wrf` + 2.4.0, sonra `Wrf` + 2.4.0 | yalnız `FACTS` | `VERDICT` | 0 |

- K3b: beş türde istekler bayt bayt aynı.
- K4: farkların **hepsi** listelendi: yalnız `updated` yazma anı ve bunun uzunluğundan doğan karakter sayıları. Aynı farklar gerçek değişmeden yapılan yinelemede de var, yani gerçekle ilgisiz.
- Dünya 5'in sonradan bakılmayan 6 baytı için bu tam listeleme yapılmadı.
- Denetçi hatası: Dünya 3'te K4'ün belirti denetimi dört kez yanlış yazıldı; öneri `HYPOTHESIS`'te kaldı ve `FACTS`'e ulaşmadı. O koşular (`arm_leak3`, `4`, `5`, `6`) Dünya 3 K4 için kanıt sayılmadı, çıktıları duruyor.

## Testler
`GATE_COPIES=3 pytest tests/test_gate.py tests/test_gate_worlds.py tests/test_index_date_worlds.py tests/test_limit_worlds.py tests/test_failed_measurements.py`: **240 geçti, 0 kaldı**, 511 sn (`pytest_gate6.txt`). Önceki koşuda 500 yüzünden kalan `test_world[date_a]` ve araç katmanındaki arıza testleri buna dahil. Kapı kodu 4a895ca'dan beri değişmedi.

## Doğrulanmayan
- 904 testlik paketin tamamı ve matris yeniden koşulmadı; kayıttan okundu. `tests/test_heldout_worlds.py` görev gereği dışarıda.
- İz gerçek Future AGI'ye gönderilmedi; gönderilen baytlar yerel vekilde incelendi.
- Yeni dünyaların `facts` bildirimi bu denetimin dışında. Yanlış yazılmış bir gerçek kapıyı yanıltır.
