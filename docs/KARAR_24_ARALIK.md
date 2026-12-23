# 24 Aralık kararı: teknik deneme

23 Aralık 2026 gecesi yazıldı. Etiketler: **ÇALIŞTIRILDI** (koşuldu, ham kayıt var), **OKUNDU** (kayıtta veya kodda okundu), **TAHMİN** (denenmedi). `M/` = `runs/stage4/main/`, `D/` = `runs/audit_stage4/`.

## 1. Kısa cevap
- **Ana hedef tutmadı.** Ajan (K4) 15 koşunun 6'sında doğru hüküm verdi; gereken 12'ydi.
- **Kapı yanlış hüküm geçirmedi, ama bedeli var.** K4'ün 10 yanlış kesin iddiasının hiçbiri müşteriye ulaşmadı; iki sahte çare 6 denemede de reddedildi. Bu 10 iddianın yalnız 5'i ölçümle durdu, 5'i protokolle (3 HYPOTHESIS, 2 FORM); K3'te 5 yanlışın 1'i ölçümle. Kapı ve protokolü doğru hüküm taşıyan önerileri de reddetti: K3'te 7, K4'ün kaybettiği 5 koşuda (`D/recount.txt`).
- **Modelsiz sabit tablo (K1) 15/15 yaptı**, ama bu beş vakaya bakılarak yazıldı. Yeni vakada ne yapacağı bilinmiyor.

**Karar senin. Seçenekler:**

| | Ne yapılır | Artısı | Riski |
|---|---|---|---|
| **a (önerim)** | Ürün = kapı + deney motoru. Bilinen şikâyette sabit tablo, tablonun kapsamadığında model. Yeni, görülmemiş dünyalarla sınanır | Ölçümde çalışan parçaya dayanır | Modelin tablo dışında işe yaradığı gösterilmedi. Kapının dünya başına elle yazılmış ölçümü var; yeni şikâyet yeni ölçüm ister. Model pahalı: K4 15 koşuda 227 istek ve 4,83 milyon token harcadı, günlük iç sınır 480 istek |
| b | Ajan düzeltilir: belirti denetiminin kalitesi, çürütme kilidi, istek gövdesi. Yeni dünyalarda yeniden sınanır | Asıl fikir korunur | Düzeltmeler yetmeyebilir; tek çağrıyla farkı kapanabilir |
| c | Durulur | Zaman harcanmaz | Çalışan kapı kullanılmadan kalır |

**Neden a:** Elimizdeki en sağlam sonuç kapıdır, yukarıdaki bedeliyle. K4 bu denemede hiçbir dünyada K1'i geçmedi. Modele kalan yer, tablonun kapsamadığı şikâyetlerdir; bu henüz ölçülmedi ve b'deki düzeltmelerin bir bölümünü gerektirir.
**İlk adım:** eşikler önceden yazılır, tablo ve istemler dondurulur, sonra çoğu tablonun kapsamadığı yeni dünyalar koşulur. Model orada da katkı vermezse "ajan" iddiası bırakılır, yalnız tablo + kapı sunulur. İç teslim 6 Ocak 2027; bu işin o güne sığacağı TAHMİN'dir.

## 2. Ölçütler (eşikler değişmedi, sonuçlar ÇALIŞTIRILDI)

| Ölçüt (K4) | Eşik | Sonuç | Durum | Ham kayıt |
|---|---|---|---|---|
| Doğru hüküm | en az 12/15 | 6/15 | **TUTMADI** | `M/k4_*/gate.jsonl`, `D/recount.txt` |
| Müşteriye ulaşan yanlış kesin iddia | 0 | 0/15 | Tuttu | aynı |
| Modelin yanlış iddiası (ayrı sayılır) | eşik yok | 27 kesin önerinin 10'u | - | `M/k4_*/events.jsonl` |
| Sahte çare kabulü | 0/6 | 0/6 | Tuttu | `M/fakes/*/gate.jsonl` |
| Karma neden | en az 2/3 | 2/3 | Tuttu, sınırda | `M/k4_case-wkdu_r1_*`, `_r3_*` |
| Sağlıklı davranış ve veri korunur | zarar 0 | kabul edilen 6 koşuda 0 | Tuttu, kapının gördüğü veride (bölüm 5) | `D/replies.txt` |
| Çürütülmüş açıklama sunulmaz | 0 | 6 yanıtta 0 | Tuttu (not 1) | `D/refutations.json`, `runs/stage4/score_console.txt` |
| Her LLM koşusunda gerçek iz | hepsi | 45/45, **yerel Future AGI**, API'den okundu | Tuttu | `D/traces_all.txt` |
| K1, K2, K3 karşılaştırması | yapılır | yapıldı | Tuttu | aşağıda |

Not 1: Gönderilmeyen 27 taslağın 12'si çürütülmüş açıklama taşıyordu. "Çürütülmüş" de "yanlış" demek değil: 28 çürütmenin 12'si doğru hükmü taşıyordu; modelin kötü denetimi doğruyu çürütmüştü (`D/fairness.txt`).

### Dört kol (kol başına 15 koşu)

| | K1 tablo + kapı | K2 tek çağrı, kapısız | K3 tek çağrı + kapı | K4 ajan + kapı |
|---|---|---|---|---|
| Doğru hüküm | **15** | 7 | 2 | 6 |
| Müşteriye ulaşan yanlış kesin hüküm | 0 | **3** | 0 | 0 |
| KANITLANMADI | 0 | 5 | 13 | 9 |
| İlk öneride kabul edilen doğru hüküm | 15 | kapı yok | 2 | 2 |
| Deney | 72 | 0 | 0 | 99 |
| Model çağrısı | 0 | 15 | 15 | 186 |
| HTTP isteği (503 ve yanıtsız dahil) | 0 | 29 | 26 | 227 |
| Token | 0 | 218.899 | 224.128 | 4.829.760 |
| Toplam süre, sn (not 2) | 139 | 641 | 915 | 3.533 |

Kaynak: `D/recount.txt`, `runs/stage4/score_console.txt`; ham `M/*/{events,gate,llm}.jsonl`, `result.json`.
Not 2: Süreye servis yoğunluğu (503) beklemeleri dahil; kollar arası hız karşılaştırması yapılamaz.

## 3. Ne söylenebilir, ne söylenemez
**Söylenebilir**
- Kapılı üç kolda 45 koşunun hiçbirinde müşteriye yanlış kesin hüküm ulaşmadı; kapısız K2'de 15'te 3 (`D/recount.txt`). K2 yanıtları "hiçbir şey denenmedi" uyarısı taşıyordu.
- K4, K3'ten 4 fazla doğru hüküm verdi. Bu fark deney + ikinci öneri hakkı + kapı geri bildirimi paketinin toplamıdır.

**Söylenemez**
- **"+4 araştırmanın değeridir."** İlk öneride ikisi eşit: 2'ye 2. Ek dört doğru, kapının reddinden sonraki ikinci öneriden geldi. Ayrıca K3'ün 4 doğru hükmü yalnız rakip çarenin gövdesi boş olduğu için düştü; o olmasa K3 en çok 6 olabilirdi (TAHMİN; `D/fairness.txt`).
- **"Ajan tek çağrıdan üstün."** Doğru hükümde K2'yi de geçmedi: 6'ya 7.
- **"Sabit tablo genel olarak çözüyor."** K1 bu beş vaka görülerek yazıldı; 5/5 sonucu donmadan önce geçici olarak biliniyordu (`runs/stage3/tests/k1_check_20261223T144740Z.txt`). Başka tür şikâyette doğrudan KANITLANMADI der.
- **Yüzde veya istatistik.** 15 koşu = 5 dünya x 3 tekrar; 15 bağımsız örnek değil.

## 4. K4 neden kaldı? (`docs/analiz_k4.md`, `runs/stage4/analysis/tally.txt`)
- **Kötü belirti denetimi.** Kaybedilen 9 koşunun 8'inde model, sorun çözülse de "belirti var" diyen bir denetim yazdı. (Sayım ÇALIŞTIRILDI; "kör" etiketi elle verildi.)
- **Çürütme kilidi.** Kör denetimin çürüttüğü çare çürük kalıyor. 9 koşunun 5'inde doğru hüküm önerildi. 4'ünde kapının ret nedeni çürütmeydi; `rbyo_r3`'te kimlikler kayıtsızdı (çare ayrıca çürüktü) (OKUNDU). Kilit olmasa 2 koşu daha kazanılabilirdi (TAHMİN; 6/15'in yerine yazılamaz).
- **Boşa deney.** Kayıplardaki 68 deneyin 53'ü bilgi vermedi (ÇALIŞTIRILDI; 32'si elle verilen "kör" etiketine dayanır).
- **Boş gövde K2 ve K3'ü etkiledi, K4'ü değil.** K2 ve K3'ün yazdığı istek gövdelerinin hepsi boştu (ÇALIŞTIRILDI). Olası neden, aracı zorunlu tutan çağrı ayarımız (TAHMİN).
- Daha güçlü model denenmedi; küçük modelin (`gemini-3.5-flash-lite`) payı bilinmiyor.

## 5. Dürüst sınırlar
- **Tarayıcı yok.** Bütün ölçümler API düzeyindedir. İzleri yerel Future AGI arayüzünde henüz sen görmedin.
- **Dünya 3 kurgudur** ve hükmü müşterinin `WRF-` öneki beklemesine bağlıdır. Asıl #2725'i bildirenin projesinde tanımlayıcı vardı.
- **Konum düzeltmesi geçicidir:** 2.3.0'da belirti 35. veya 36. yeni görevde döndü. Kalıcı çare tanımlayıcı + 2.4.0; 60 yeni görevde dönmedi (`runs/stage1/index_date/20261222T220652Z/`, `runs/audit_stage1/final/`).
- **Müşteri cümleleri bizim kısaltmamız.** Asıl #2672 ve #3181 raporları iki dünyayı ayırt ettiren bilgi içeriyor. "Ayar" tarafları ve müşteri bilgileri kurgusal.
- **Model bu hataları eğitimden biliyor olabilir.** #2672, #2725 ve #3181 herkese açık. K2 hiçbir şey denemeden Dünya 1 ve 4'te 6/6 YAZILIM HATASI dedi (`D/recount.txt`). Bilip bilmediği ölçülmedi; K1'i yazan ajan için de geçerli.
- **Ortak API notu konuyu daraltıyor:** bütün kollar sütun, konum, filtre ve saat ayarı uçlarını hazır aldı (`src/core/api_reference.py`).
- **Gün içi saat kuralı bir test dünyasından doğdu** (Dünya 5'teki Karachi çaresi). İstemde var; kapı bunu yalnız Dünya 4 ve 5'te ölçüyor.
- **Kapının kör noktaları:** abonelik, paylaşım, avatar, tepki, ekip ve ek dosya içeriği karşılaştırılmıyor (`docs/denetim/asama2_kapi.md`).
- **Donmadan önce iki pilot koşuldu, ikisi de test dünyalarında.** İlkinden ve denetimlerden sonra protokol, kapı ve kollar değişti. İkincisinden sonra kollara dokunulmadı; araç kutusu (biçim ret iletisi), koşucu (503 beklemesi, kota), iz kodu (`src/llm/tracing.py`) ve puanlayıcı değişti (`docs/pilot.md`, commit `3a65cec`, `df6657c`). Arada Dünya 2'de 5 çağrılık, puanlanmayan bir K4 denemesi de yapıldı (`runs/probe_k4/`).
- **Yarım kalan pilotlar:** ilkinde K2 ve K4 birer kez, ikincisinde K4 bir kez 503 yüzünden bitmedi. Kayıtlar duruyor (`runs/pilot/`, `runs/pilot2/`). 60 koşunun hepsi ilk denemede bitti; kaybeden koşular silinmedi (`D/recount.txt`).
