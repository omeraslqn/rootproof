# Aşama 4 denetimi: 60 koşunun sonucu

23 Aralık 2026. Denetçi koşulara, koda ve puanlayıcıya katılmadı; hiçbirini değiştirmedi. Gemini çağrılmadı, `.env` açılmadı (iz denetiminde anahtarları projenin yükleyicisi okudu, yazdırılmadı).

**Sonuç: sayılar GEÇTİ. Yorum için düzeltme şart: K4 - K3 = +4 "araştırmanın değeri" diye sunulamaz; K1 15/15 genel başarı diye sunulamaz. K4 kendi ana ölçütünü (12/15) karşılamadı.**

Kısaltma: `M/` = `runs/stage4/main/`. Aksi yazmıyorsa ÇALIŞTIRILDI.

## Komutlar
| Betik (`src/scorer` kullanmaz) | Çıktı |
|---|---|
| `python3 runs/audit_stage4/recount.py` | `runs/audit_stage4/recount.txt`, `refutations.json` |
| `python3 runs/audit_stage4/checks.py` | `checks.txt` (başarısız istekler, sızıntı araması) |
| `python3 runs/audit_stage4/fairness.py` | `fairness.txt` (K3 kontrolleri, boş gövde, çürütmeler) |
| `python3 runs/audit_stage4/replies.py` | `replies.txt` (yanıt / kapı ölçümü) |
| `.venv/bin/python runs/audit_stage4/traces5.py [--all]` | `traces5.txt`, `traces_all.txt` |
| `pytest tests/test_scorer.py tests/test_arm_k1.py tests/test_reply.py` | 86 geçti. Öteki testler yeniden koşulmadı. |

## 1. Sayılar (hepsi raporla aynı)
| | K1 | K2 | K3 | K4 | Ham kaynak |
|---|---|---|---|---|---|
| Doğru hüküm /15 | 15 | 7 | 2 | 6 | `M/k*/gate.jsonl` `gate_result`; K2 `events.jsonl` |
| qvte (dünya 1) | 3 | 3 | 0 | 0 | aynı |
| hzmo (2) | 3 | 0 | 0 | 1 | aynı |
| wkdu (3) | 3 | 0 | 0 | 2 | aynı |
| rbyo (4) | 3 | 3 | 2 | 2 | aynı |
| nfgi (5) | 3 | 1 | 0 | 1 | aynı |
| Ulaşan yanlış kesin hüküm | 0 | 3 | 0 | 0 | `M/k2_case-wkdu_r{1,2,3}_*/events.jsonl` |
| Yanlış / bütün kesin öneri | 0/15 | 3/10 | 5/14 | 10/27 | `events.jsonl` `proposal` |
| Deney | 72 | 0 | 0 | 99 | `raw.jsonl` kopyaları da 72 ve 99 |
| Başarılı model çağrısı | 0 | 15 | 15 | 186 | `llm.jsonl` status 200 |
| HTTP isteği (503 ve yanıtsız dahil) | 0 | 29 | 26 | 227 | `llm.jsonl` satırları |
| Token | 0 | 218.899 | 224.128 | 4.829.760 | sağlayıcının `usage.total_tokens` alanı |
| Kapı kopyası | 336 | 0 | 218 | 222 | `gate.jsonl` `gate_copy` |

- Sahte çare 0/6: `M/fakes/*/gate.jsonl`. raise-limit 3/3 RULE + VERSION_ONLY, server-utc 3/3 VERSION_ONLY.
- Dünya 3: K4 2/3 (`k4_case-wkdu_r1`, `_r3`).
- 28 çürütme ve 28 "yeni kimlikle dönüş": doğru. İki sayı rastlantıyla eşit, **ayrı olaylardır**. Dönüşler 10 koşuda.
- **Düzeltme:** puanlayıcının "model requests 227" sayısı HTTP isteğidir; model çağrısı 186'dır. İkisi ayrı yazılmalı.
- "Çürütüldü" "yanlış" demek değildir: 28 çürütülmüş açıklamanın 12'si doğru hükmü taşıyor. Model yanlış kontrolle doğru açıklamayı kalıcı çürütüyor (ör. `k4_case-nfgi_r3`: e3 ve e4 belirti sürüyor, e7 ve e11 aynı ayarla belirti yok, iki öneri de HYPOTHESIS reddi).

## 2. Donma ve bütünlük
- `git diff dondurma-1 -- src tests docs`: boş. 60 koşunun hepsinde commit `df6657c`, `uncommitted_source: false`, tek motor özeti, tek kol özeti, kol başına tek istem özeti ve tek politika. Donma 21.18.09, süreç 21.18.14 TSİ.
- İzlenen tek değişiklik kota defteri; yalnız satır eklenmiş (677), silinen yok.
- 60 klasör = 60 yuva; hepsi `attempt 1`, tekrar yok, eksik yok, tek süreç (pid 1049). Sıra: tekrar > dünya > K1..K4, plandaki gibi.
- Dünya başına tek tohum ve tek vaka özeti; koşu sonrası tohum özeti değişmemiş. K2, K3, K4 aynı vaka metnini aldı; K2 ve K3 istemi aynı.
- Uzun süren üç koşu (`k4_case-hzmo_r1`, `k4_case-wkdu_r1`, `k3_case-rbyo_r2`) `llm.jsonl` içindeki 503'lerle açıklanıyor. Süre karşılaştırması bu yüzden anlamlı değil.

## 3. K1 15/15 gerçek mi?
Ölçüm gerçek: her hüküm gerçek kopyalarda ölçüldü, bütün kapı kontrolleri geçti, ilk öneride 15/15.

Sızıntı arandı, cevap anahtarı bulunmadı (OKUNDU, `src/arms/k1.py`): vaka kimliği, varlık numarası, sürüm numarası veya kategoriye bağlı hüküm yok; hüküm işe yarayan çarenin türünden çıkıyor. Bütçe K4 ile aynı (10 deney, 2 öneri), araç kutusu aynı.

Ama K1 bu beş vakaya **biçilmiş**:
- Üç kategorisi tam olarak üç şikâyet cümlesini karşılıyor; başka şikâyet doğrudan KANITLANMADI olur.
- Dallar görülen veriden geliyor: boş `identifier`, aynı görevin ikinci satırı, eksi numaralı proje. "Sınır yükseltme ve sabit tarih yalnız rakiptir, önerilmez" kuralı dünya 1'in tuzağını baştan kapatıyor. K4'ün istemi bunu yalnız genel ilke olarak söylüyor; K4 dünya 1'de üç koşuda da sınıra takıldı.
- K1, API notlarında olmayan `?expand=buckets` okumasını kullanıyor (yalnız qvte, koşu başına 12 okuma). K4 de çağırabilirdi ama ona söylenmedi. qvte hükmü buna dayanmıyor: sürüm tek başına yetiyor.
- Sonuç donmadan önce biliniyordu: aynı beş vakada 5/5 (`runs/stage3/tests/k1_check_20261223T144740Z.txt`, `runs/audit_stage3/k1/trial/`).
- Belirlenimci: 15 koşu 5 bilgi taşır.
- **Doğrulanamadı:** yazan modelin bu açık hataları eğitimden hatırlamadığı; yalıtım yalnız talimatla sağlandı (`asama3_k1.md`).

Adil okuma: K1, "vakaları önceden gören birinin yazdığı uzman betik"tir. Beş vakanın bu bütçeyle çözülebildiğini gösterir. Görülmemiş vakada başarı göstermez; "kurallar modelden iyidir" de dedirtmez. Yine de K4'ün bu vakalarda basit betiğin çok gerisinde kaldığı gizlenmemeli.

## 4. K4 - K3 = +4 neyi ölçüyor?
**İlk öneride fark sıfır: K4 2/15, K3 2/15.** K4'ün ilk öneride kabulü yalnız `k4_case-nfgi_r1` ve `k4_case-rbyo_r2`. Dört ek doğrunun hepsi kapının reddinden sonraki **ikinci** öneriden:

| Koşu | İlk ret | Not |
|---|---|---|
| wkdu_r1, wkdu_r3 | GOAL, SYMPTOM_AFTER | ölçülmüş geri bildirim |
| rbyo_r1 | RIVAL | rakip etkisiz |
| hzmo_r3 | FORM | aynı hüküm, biçim düzeltmesi, yeni deney yok |

"K3 11 koşuyu yalnız FORM ile kaybetti" ifadesi yanlış adlandırma. Kapı kodları: 6 ACTIONS, 4 RIVAL, **1 FORM**. "Hükümle ilgisiz, biçimsel ret" denebilir. 7'sinde hüküm doğruydu:
- **4'ünde (qvte x3, rbyo_r1) RIVAL dışındaki bütün kontroller geçti**, sürüm ve yeniden başlatma dahil. Tek kusur: rakip çarenin istek gövdesi boş, sunucu 412 verdi (`M/k3_case-qvte_r*/gate.jsonl`).
- 3'ünde (hzmo_r1, nfgi_r2, nfgi_r3) seçilen çarenin gövdesi boştu; yani çalışır bir çare yoktu.

Boş gövde sistematik: K2 ve K3'ün yazdığı API eylemlerinin **hepsi** boş (8/8 ve 10/10), K4'ünkilerin **hiçbiri** (0/171). İstem gövdenin tam yazılmasını istiyor; neden (şema mı, tek çağrı mı) DENENMEDİ.

HESAP, ölçüm değil: o 4 koşuda rakip geçerli olsaydı K3 en çok 6 olurdu, yani K4 ile eşit.

Kapının K3'teki rolü de abartılmamalı: 5 yanlış hükmün yalnız biri (hzmo_r2) ölçülen etkiyle reddedildi; 4'ü biçimsel nedenle durdu. K4'ün 10 yanlış iddiası: 5 ölçümle, 3 HYPOTHESIS, 2 FORM.

## 5. Sızıntı uyarıları: ikisi de yanlış alarm
- `M/k3_case-hzmo_r3_*/events.jsonl:9`: "remedy changes the same thing as the remedy" kapının kendi biçim mesajı (`src/toolbox/tools.py:139`); `docs/pilot.md:111` aynı mesajı alıntıladığı için eşleşti. K3'ün tek çağrısı bitmişti, model görmedi.
- `M/k4_case-nfgi_r3_*/events.jsonl:48`: "misconfig" ve "misconfig_v2" modelin kendi hipotez kimlikleri; yalnız `hypothesis_status` anahtarlarında geçiyor.
- Ek arama: modele giden sistem, kullanıcı ve araç metinlerinde hata numarası, dünya adı, yerel yol veya düzeltme ipucu 0. Bütün `runs/stage4/` içinde `AIza...` ve `Bearer ...` biçimi 0. Gerçek anahtar değerleriyle karşılaştırma YAPILMADI.

## 6. Müşteri yanıtları
Kapıdan geçen 23 yanıt (K1 15, K3 2, K4 6) kapı kopyalarıyla karşılaştırıldı; ölçüm cümleleri doğru:
- belirti çaresiz 3/3 var, çareyle hep yok; yeniden başlatma etkisiz; sürüm cümlesi ölçümle aynı; sağlam örnekler (`healthy`) ve DATA her birinde geçti; istenmeyen alan değişikliği yok.
- wkdu yanıtındaki kalıcılık cümlesi `durability: HOLDS` kaydına dayanıyor; ötekiler "ölçülmedi" diyor.

Kusurlar:
1. "The rule you ran into stayed the same" cümlesi, kural içermeyen dünyalarda (rbyo, nfgi, wkdu) da yazılıyor. Yanlış ölçüm değil, ama müşteriye anlamsız.
2. K2'nin 3 yanlış yanıtı "nothing was tested... unchecked assessment" diyor, sonra nedeni kesin dille yazıyor. "Ulaştı" sayısı doğru; bu uyarı da raporda anılmalı.

## 7. Future AGI izleri
API'den 5 örnek yeniden okundu, 5/5: span sayıları ve sunucudaki token toplamı ham kayıtla aynı (`traces5.txt`). Sonra 45'in hepsi okundu: 45/45 (`traces_all.txt`). Sunucu yereldir (`http://localhost:8000`); "yerel Future AGI" yazılmalı.

## Ne söylenebilir, ne söylenemez
Söylenebilir:
- Kapılı kollarda müşteriye yanlış kesin hüküm ulaşmadı (0/45 koşu); kapısız K2'de 3/15.
- K4, K3'ten 4 fazla doğru hüküm verdi; bu fark araştırma + ikinci öneri + kapı geri bildirimi paketinindir.
- K4 12/15 hedefini tutturamadı (6/15).

Söylenemez:
- "+4 araştırmanın değeridir" veya "ajan tek çağrıdan iyi muhakeme ediyor".
- K1 15/15'in genellendiği.
- Yüzde veya anlamlılık: 5 dünya x 3 tekrar, 15 bağımsız örnek değil.
- K4'ün toplam doğruda K2'yi geçtiği (6'ya 7).
