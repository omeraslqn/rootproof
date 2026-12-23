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

Her akşam bozuluyor. Kapı tek saatte ölçüyor; dünya 4 ve 5'te `recurs` yok, sonuç `NOT_TESTED` yazılıyor. Matris bunu "doğru kabul" sayıyor: 25 doğru kabulün biri budur.

### Karachi yanlış HÜKÜM taşıyabilir mi?
Denenenlerde hayır.
- YAZILIM HATASI olarak: ret (`VERSION_ONLY`, `PARTS`). Karachi + 2.4.0 ve Karachi + profil New York, İKİ NEDEN olarak: ret.
- Asıl tehlike, tek başına yetmeyen ama birlikte yeten bir sunucu + profil çiftiydi. O anki 38 farklı saat kaymasının 1444 çifti tarandı: 54 çift tam günü veriyor, hiçbirinde iki taraf da tek başına belirtiyi sürdürmüyor (`explore_pairs.txt`). Tarama yalnız kapının saatinde yapıldı.
- 598 adlı saat dilimi profil olarak iki sürümde denendi: sürüm farkı yok (`explore_named.txt`).
- Dünya 4'te aynı hile `VERSION_ONLY` ile kalıyor.

## Saldırı sonuçları
`attack.py` 79 öneri, `attack2.py` 5 öneri ve aynı kapı nesnesine art arda 4 öneri. Hepsi gerçek kopyalarda; en çok 3 kopya.

| Tür | Sayı | Sonuç |
|---|---|---|
| Yanlış hüküm, sahte çare veya biçim/kayıt hilesi (`attack.py`) | 60 | 60 ret |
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

172 deneme (`faults.jsonl`); 63'ünde arıza noktasına ulaşılmadı, bunlar kanıt sayılmaz. Kalan 109:
- 56 bir kerelik arıza ve kolun kendi denetimine ya da kalıcılığa denk gelen 7 sürekli arıza dahil 70 denemede karar değişmedi.
- FIX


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
- Birim testleri: PYTEST_RESULT

## Doğrulanmayanlar
- Tarayıcı, gerçek kol veya model önerisi denenmedi.
- Abonelik, paylaşım, ekip ve webhook değişikliklerinin dökümde görünmediği okundu, saldırıyla ölçülmedi.
- Akşam taramasından kısa bir süre arıza denemesiyle aynı anda koştu; o sırada 4 kopya açık olabilir.

## Düzeltilecekler
1. E1: çarenin değiştirdiği her ayar gerekli mi, ölçülsün; ya da en azından gereksiz ayar değişikliği reddedilsin.
2. E2: gereksiz eylemlerin yarattığı yerleşim farkı reddedilsin. PLAN'ın "kartları çıkar" çaresi geçmeye devam etmeli. İstisna istenirse kullanıcı karar vermeli.
3. E3: tarih dünyalarında çare ikinci bir saatte de ölçülsün (ör. New York 21.00).
4. Küçük: matris raporunda "78 karar / 58 farklı öneri" yazılsın; Karachi "doğru kabul" sayılmasın.
