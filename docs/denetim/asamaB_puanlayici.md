# Aşama B puanlayıcı denetimi (commit 0d9416a)

25 Aralık 2026, 11.11-11.18 TSİ. Denetçi puanlayıcıyı yazmadı, kod değiştirmedi. Gemini çağrılmadı, `.env`, `docs/yeni_dunyalar/`, `runs/yeni_dunyalar/` açılmadı. Ölçüt: `docs/ASAMA_B_PROTOKOL.md` sürüm 2. Aksi yazmıyorsa ÇALIŞTIRILDI.

**Sonuç: GEÇTİ. Engelleyici bulgu yok; 6 küçük bulgu, 3 bilinen açık kural var.**

## Komutlar (`A` = `runs/stageB/audit_puanlayici/`)
| Komut | Çıktı | Sonuç |
|---|---|---|
| `zsh A/run.sh fuzz.py 1000 700`, `5000 700` | `A/fuzz_a.txt`, `fuzz_b.txt` | 1400 rastgele grup, 0 fark |
| `zsh A/run.sh edges.py` | `A/edges.txt` | elle hesaplanan sabit durumlar; 3 fark (K1, K2, K3) |
| `zsh A/run.sh np.py` | `A/np.txt` | 2/2; `MUTATED` satırları bilerek bozulmuş kopyadır |
| `zsh A/mutate.sh` | `A/mutate.txt` | 9 kural bozuldu; 8'ini fuzz veya edges, kalan birini np.py yakaladı |
| `zsh A/run.sh real.py` | `A/real.txt` | gerçek koşucu kaydı okundu, T 5/5, uyarı yok |
| `pytest tests/test_scorer.py tests/test_scorer_protocol.py` | `A/pytest.txt` | 85 geçti |
| `scorer score runs/stage4/main` (geçici kopyada) | `A/stage4_new_console.txt`, `stage4_diff.txt` | sayılar aynı |

Gruplar `synth.py` ile ham JSON olarak yazıldı; beklenen sayılar ayrı hesaplandı. Sınır: `fuzz.py`, karar dosyasını kurarken puanlayıcının `dispute_id` işlevini kullanır; kimliğin kendisi bağımsız hesaplanmadı.

## Ölçütler
| Ölçüt | Sonuç |
|---|---|
| Kol başına doğru / yanlış / tartışmalı / kanıtlanmadı / eksik | uyuyor |
| Yanlış hüküm 'tartışmalı' ile gizlenmiyor | uyuyor; "geçerli" kararı bile yanlış hükmü kurtarmıyor |
| KANITLANMADI dünyaları üstünlük dışında | uyuyor, iki yönde (`np.txt`) |
| Ü - T: 8/7 koşu, 3/2 dünya, dünya başına 2/1, yalnız hata dünyaları | uyuyor; yalnız 3 hata dünyasında 9 koşu iddiayı geçirmiyor |
| Ü - C: 4/3 koşu, 2/1 dünya; C bir dünyada 2 önde | uyuyor |
| Eksik ve başarısız koşular | Ü'de doğru değil; C'de iddia yok; yarım, kota veya çöken koşudaki yanlış hüküm sayılıyor |
| Paylaşılan tablo koşusu | her kolda bir kez, toplam yanlışta bir kez; maliyeti model aşamasına girmiyor |
| Bozuk dünya, iki sayım | uyuyor; 6'dan az dünya veya hiç KANITLANMADI kalmazsa iddia yok; yanlış hüküm yine sayılıyor |
| Çürütülmüş açıklama son denetime göre | uyuyor; eski kayıtta eski kural sürüyor |
| İzler model koşusu başına | uyuyor, başarısız koşular dahil; yerel iz sayılmıyor (K2 dışında) |
| Sahte çare 0/24 | uyuyor; biçim reddi, ölçülemeyen, sahte kapı ve başka kod INCOMPLETE |
| Ara kip | yalnız iki sayı yazıyor, dosya bırakmıyor, hata iletisi koşu adı vermiyor |
| Aşama 4 raporu | eski sayıların hepsi aynı. Farklar: "model requests" adı "HTTP requests" oldu (0/29/26/227 aynı), "rejected for form only" adı değişti (7/4/0 aynı), yeni satırlar eklendi. `runs/stage4` değişmedi |

## Küçük bulgular
- **K1. Plan dışı koşu.** `--repeats 4` gibi plan dışı bir koşudaki yanlış kesin hüküm sayılmıyor. `protocol` uyarı yazar; `interim` 0 der ve uyarı göstermez. `protocol.py` başındaki "every run of the batch" cümlesiyle çelişir. Protokole uyan grupta oluşmaz. Öneri: `interim` plan dışı koşu görünce sayı vermesin.
- **K2. İki hedefli iz.** Aynı koşuda önce yerel, sonra bulut doğrulaması varsa bulut izi eksik sayılıyor (ilk doğrulanan alınıyor). Hata katı yönde; koşucu başka hedefi zaten sormuyor (OKUNDU).
- **K3. Kapı seçilmeden çöken koşu.** `gate_used` olayından önce biten ve `end` kaydı olan tek koşu, bütün grubun puanlanmasını ve ara sayımı durduruyor (`gate is None`). Olası ama nadir (`batch.py` `_execute`, OKUNDU). Yanlış sayı üretmez; ama donmadan sonra düzeltmek yeni etiket ve baştan koşu isteyebilir, bu yüzden donmadan önce düzeltilmesi önerilir.
- **K4. Yapanın testlerinde iki boşluk.** "3 dünya" eşiği 2 yapıldığında ve KANITLANMADI dünyaları üstünlüğe katıldığında 52 testin hepsi geçiyor (`mutate.txt`). Kod doğru, test eksik.
- **K5. Kol satırı.** Karar bekleyen tartışma varken kol tablosundaki "wrong firm verdicts ... 0" satırı bunu söylemiyor; yalnız üst ölçüt INCOMPLETE diyor (OKUNDU).
- **K6. Kimlik denetimi yok.** Puanlayıcı, sahte çare kaydındaki öneriyi cevap dosyasıyla ve cevap dosyasını donmuş sürümle karşılaştırmıyor; yalnız özetini rapora yazıyor (OKUNDU). Sonuç denetçisi elle bakmalı.

Ayrıca: protokol ara betik için "var / yok" der, araç sayı yazar ve sahte çareyi ekler; görevde böyle istendi.

## Açık kurallar (başka ajan yazıyor, kusur sayılmadı)
1. Tablo koşusu eksikse ne olacağı. Şimdi: o yuva üç kolda da eksik, C yüzünden Ü - C iddiası yok.
2. Tartışma ve bozuk dünya karar dosyasının kuralları.
3. Ara raporda bekleyen tartışma. Şimdi `interim` bunu göstermeden 0 yazar ve 0 koduyla çıkar.

## Doğrulanmadı
- Gerçek k3b koşusu, gerçek devir ve gerçek `check_note` içeren k4 kaydı: `runs/stageB/k1_check2` içinde yok. Alanlar yalnız koddan ve sentetik kayıttan denetlendi. Pilot kayıtlarıyla yeniden bakılmalı.
- `scorer fakes --truth` gerçek kapıyla koşulmadı; yalnız kayıtların sayımı sınandı.
- 6 dünyalık seçenek yalnız koddan okundu.

---
# İkinci denetim: protokol sürüm 3 değişiklikleri

25 Aralık 2026, 11.22-11.26 TSİ. Kapsam: `git diff 0d9416a -- src/scorer tests` (commit edilmemiş). Sınırlar aynı. Aksi yazmıyorsa ÇALIŞTIRILDI. Yukarıdaki betikler sürüm 2 içindir; sürüm 3 kopyaları `V` = `runs/stageB/audit_puanlayici/v3/`.

**Sonuç: KALDI. Bir engelleyici: K3 düzeltmesi yarım.**

## Engelleyici
**Kapı kurulmadan çöken koşu son raporu hâlâ durduruyor.** Gerçek koşucuya kapısı kurulamayan bir k1 koşusu yazdırıldı (`zsh V/run.sh crash_real.py`, `V/crash_real.txt`):
```
end: {'status': 'crashed', ..., 'counts': {}, 'gate_copies': None}
interim: 0 / 0 / 0
report: KeyError 'experiments'
```
Yer: `src/scorer/protocol.py:451`, `r.end["counts"]["experiments"]`. Yapanın testi gerçek kaydı değil, `counts` alanı dolu bir kaydı kullanıyor ve `report()` çağırmıyor; bu yüzden geçiyor. Olay nadirdir ve yanlış sayı üretmez, ama ara sayım çalıştığı için ancak bütün koşular bitince, `src/` donmuşken ortaya çıkar. Düzeltme: boş `counts` 0 sayılmalı; test gerçek biçimi ve `report()` çağrısını kapsamalı.

## Denetlenenler
| Konu | Sonuç | Kanıt |
|---|---|---|
| Karar dosyası şeması | eksik, boş veya fazla alan, yanlış tarih, `runs/` dışı kanıt, sonuç görmüş denetçi reddediliyor | `V/new.txt` |
| Tarafsız kimlik | aynı çare Ü'de, C'de, tabloda veya üçünde birden çıkınca çıktı birebir aynı; yalnız dünya, hüküm, eylemler | `V/new.txt` |
| `interim` | tam üç sayı; yalnız hepsi 0 ise çıkış 0, değilse 1, hesaplanamazsa 2; hata yalnız türünü yazıyor | `V/new.txt` |
| `disputes` turlar arasında | çalışıyor; karar verilen çare listeden düşüyor, geçersiz kararı yanlış hüküm oluyor | `V/new.txt` |
| Eksik T / Ü / C | T eksikse üçü de eksik, KANITLANMADI dünyasında da; payda 24; C eksikse Ü - C iddiası yok | `V/new.txt`, `V/fuzz.txt` |
| Eksik koşu iddiaya yarar mı? | Hayır. 600 rastgele grupta 3'er yuvanın koşuları silindi; hiçbirinde yeni iddia kazanılmadı | `V/fuzz.txt` |
| Plan dışı yanlış hüküm (K1) | sayılıyor (r9, k2, k3); bilinmeyen dünyada `interim` 2 ile çıkıyor, rapor INCOMPLETE | `V/new.txt` |
| Sonradan bulutta doğrulanan iz (K2) | sayılıyor | `V/edges.txt` |
| K4, K5, K6 | testler eklendi; kol satırı bekleyen tartışmayı yazıyor; sahte çare ve `dondurma-2` etiketi karşılaştırılıyor | `V/new.txt`; K4 ve K5 OKUNDU |
| Eski ölçütler | 600 grupta 0 fark; sabit durumlar 55/55, np 2/2 | `V/fuzz.txt`, `edges.txt`, `np.txt` |
| Testler | 109 geçti | `V/pytest.txt` |
| Aşama 4 | çıktı ilk denetimdekiyle bayt bayt aynı | `V/stage4_new_console.txt` |

**Yapanın ara betiği** (`runs/stageB/tests/scorer_audit_shim.py`, OKUNDU): yalnız eksik `reason`, `evidence`, `date`, `by` alanlarını dolduruyor; `valid`, `met`, `auditor_saw_results` değerlerine ve sonuçlara dokunmuyor. Fark gizlemiyor, ama şema denetimini atlatıyor. Bu denetimde kullanılmadı; betikler yeni şemayla yeniden yazıldı.

## Küçük
- **Y1.** Aynı eylemler başka sırayla gelirse iki ayrı kimlik ve iki karar gerekir (`dispute_id` artık sırayı koruyor). Güvenli yönde; `interim` sayısını artırır.
- **Y2.** `evidence: "runs/../docs/x"` kabul ediliyor; dosyanın varlığı da denetlenmiyor.

## Doğrulanmadı
- Kimlik kolu göstermez, ama **eylemlerin içeriği** gösterebilir (örneğin tablonun hep aynı biçimdeki gövdesi). Bu kodla giderilemez.
- Tur arasında `disputes` listesinin uzunluğu farklı çare sayısını gösterir; koşu sayısını göstermez.
- Gerçek k3b, gerçek devir ve yeni sahte çarelerin gerçek kapıyla koşusu hâlâ sınanmadı.

---
# Üçüncü denetim: engelleyicinin düzeltmesi

25 Aralık 2026, 11.29-11.32 TSİ. Yalnız düzeltmeye bakıldı (commit edilmemiş kod). Hepsi ÇALIŞTIRILDI; `V` = `runs/stageB/audit_puanlayici/v3/`. `V/crash_real.txt` düzeltmeden önceki hatayı gösterir, değiştirilmedi.

**Sonuç: GEÇTİ.**

| Konu | Sonuç | Kanıt |
|---|---|---|
| Gerçek koşucunun yazdığı, kapı kurulmadan çöken k1, k4 ve k3b kayıtları (`counts: {}`) | `interim`, `disputes`, `protocol` hatasız; her biri raporda uyarı olarak yazıyor | `zsh V/run.sh crash2.py`, `V/crash2.txt` |
| Kapı kurulmadan çöken sahte çare denemesi | `scorer.fakes.run_fakes` istisnayla durur, boş kayıt kalır; sonraki komutlar hatasız, sınanmış sayılmaz | aynı |
| Bilinmeyen sayı 0 görünmüyor | "experiments: unknown" veya "4 and unknown in 1 runs"; `end` kaydı olmayan koşular ayrı satırda | aynı |
| Kanıt yolu | `..`, `.`, `//`, mutlak yol ve `docs/` reddediliyor | aynı |
| Aşama 4 | çıktı ilk denetimdekiyle bayt bayt aynı | `V/stage4_third.txt` |
| Gerileme | 122 test geçti; `edges.py` ve `new.py` 0 fark; 150 rastgele grup 0 fark | `V/pytest_third.txt`, `V/fuzz_third.txt` |

Y1 de giderilmiş: aynı eylemler başka sırayla gelince tek kimlik çıkıyor.

Küçük: yalnız `"runs/"` yazılan kanıt kabul ediliyor ve dosyanın varlığı denetlenmiyor.

Sınır: devirde kapı yerine hep reddeden bir vekil kullanıldı; model çağrılmadı. Önceki "Doğrulanmadı" maddeleri sürüyor.

---
# Dördüncü denetim: çürütme durumu eylem sırasını izliyor

25 Aralık 2026, 11.42-11.46 TSİ. Kapsam: `git diff 64907bc -- src/scorer tests/test_scorer*.py`. Geçici kopya: HEAD + çalışma ağacındaki `src/scorer`, `src/toolbox`, puanlayıcı testleri; `src/gate`, `src/worlds`, `src/core` HEAD'den. Çıktılar `V4` = `runs/stageB/audit_puanlayici/v4/`. Aksi yazmıyorsa ÇALIŞTIRILDI.

**Sonuç: GEÇTİ. Bir küçük bulgu.**

| Konu | Sonuç | Kanıt |
|---|---|---|
| Puanlayıcı ile gerçek kayıt defteri (`CheckedLedger`) aynı mı | 1500 rastgele deney dizisi, 16.182 yanıt, 0 fark. 372'sinde aynı eylemlerin öteki sırası başka durumdaydı | `orders.py`, `V4/orders.txt` |
| Sürüm adımının yeri | iki tarafta da sona alınıyor; aynı dizilerde sınandı | aynı |
| Aşama 4 | ilk denetimdeki çıktıyla bayt bayt aynı | `V4/stage4.txt` |
| Fuzz ve sabit durumlar | 200 grup 0 fark; 55 sabit durum, 0 fark | `V4/fuzz.txt`, `V4/edges.txt` |
| Puanlayıcı testleri | geçici kopyada 127 geçti. `pytest_missing_files.txt`, kopyada `vendor/` ve `runs/stage4` eksikken yapılan ilk denemedir | `V4/pytest.txt` |

**Bağımsız adımlar sıra değiştirirse:** ikinci sıra kendi ölçümünde belirtiyi gidermedikçe önerilemez. Tek adımlı deneylerdeki yanlış tahminler iki sırayı da çürütür. İki sıra farklı sonuç verirse yalnız ölçümü tutan sunulabilir; kapı onu ayrıca ölçer. Bu yüzden müşteriye giden yanıtta gerçek bir ihlal gizlenmiyor.

**Küçük (S1).** Çürütülen sıra (1,2) iken yanıt, **hiç kaydedilmemiş** (2,1) sırasını anlatırsa puanlayıcı ihlal saymıyor; çürütülen cümle aynen yazılsa da (`other_order` istisnası). Eski sürüm sayardı. Kayıt defteri böyle bir öneriyi HYPOTHESIS ile reddediyor (`problems()` çalıştırıldı; kapının onu çağırdığı OKUNDU, `gate.py:183`). Yani yalnız kapı da hata yaparsa veya reddedilen bir taslakta görülür; sürüm 3 raporunda taslak satırı yok. Öneri: istisna yalnız anlatılan sıra kayıtlı ve çürütülmemişse geçerli olsun.

---
# Beşinci denetim: "Kapanış" (protokol sürüm 5)

25 Aralık 2026, 15.13-15.18 TSİ. Kapsam: `git diff 8a129f6 -- src/scorer src/runner tests`. Geçici kopya: HEAD + çalışma ağacındaki `src/scorer`, `src/runner`, puanlayıcı testleri; `src/gate`, `src/core`, `src/worlds` HEAD'den. Çıktılar `V5` = `runs/stageB/audit_puanlayici/v5/`. Aksi yazmıyorsa ÇALIŞTIRILDI.

Not: Bu bölüm denetim anında dosyaya yazılamadı (aynı komuttaki silme adımı engellendi, komutun tümü koşmadı); koordinatöre sonuç yine de bildirildi. Altıncı denetimin başında, 15.2x'te eklendi. Satır numaraları o anki koda aittir.

**Sonuç: KALDI. Bir engelleyici: `runner run` çıktısı, kapanıştan önce doğru sayılarını ele veriyor.**

## Engelleyici
`runner run` her koşudan sonra kol, dünya ve **hükmü** ekrana yazıyor (`src/runner/batch.py:397` ve `:520`). Gerçek koşucu, k1 ve kapıyla (`V5/console.py`, `V5/console.txt`):
```
k1_case-rbyo_r1: completed SOFTWARE_BUG in 9.4s ...
k4_case-rbyo_r1: decided by the playbook, SOFTWARE_BUG ...
interim: 0 / 0 / 0 | marker: False
```
`interim` 0 yanlış ve 0 bekleyen tartışma dediğinde, "geçerli" sayılmış tartışma da yoksa, ekrandaki kabul edilmiş kesin hükümlerin hepsi doğrudur. Saymak, kesin dünyalardaki doğru toplamını kol kol verir; `--closed` kararı sayılar bilinerek verilebilir.

## Geçenler
| Konu | Sonuç | Kanıt |
|---|---|---|
| Puanlayıcı komutları | açık grupta `protocol` ve `score` sayı göstermeden 2 ile çıkıyor | `V5/closing.txt` |
| İşaret önce yazılıyor | ilk sayımdan önce `closed.json` var; yazılamazsa hiçbir şey gösterilmiyor | aynı |
| Koşucu reddi | koşu, yineleme, yuva doldurma, model kolları, `plan`, `probe-k4`; kapanmış grubun kopyası ve adı değişmişi de | aynı |
| Elle doldurulan yuva | sonraki rapor hata veriyor, sayı göstermiyor; ilk kapanış kaydı değişmiyor | aynı |
| `interim`, `disputes` | kapanıştan önce ve sonra çalışıyor; toplam göstermiyor, işaret yazmıyor | aynı |
| `fakes`, `traces` | kapanış denetimi yok, yani kullanılabilir | OKUNDU; canlı sunucuya sorulmadı |
| `--reason` | `--closed` ile birlikte zorunlu, boş olamaz | `V5/closing.txt` |
| Yanlış hüküm sayısı ve kök nedenler | iddia satırında; kök neden toplamı notlarda | aynı |
| Aşama 4 | bayt bayt aynı | `V5/stage4.txt` |
| Gerileme | 250 rastgele grup 0 fark; `edges.py`, `new.py`, `np.py` 0 fark; 221 test geçti | `V5/fuzz.txt`, `edges.txt`, `new.txt`, `pytest.txt` |

## Küçük
- **Z1. Kapanıştan önce alınan kopya.** Açık grubun kopyası puanlanırsa toplamlar görülür, işaret yalnız kopyaya yazılır. Tersi de olur: önceden alınmış kopyada koşu sürebilir. Bilerek yapılan bir atlatmadır, kod tümüyle önleyemez. Öneri: protokole "grup kopyalanmaz" yazılsın.
- **Z2.** Yarım yazılmış `closed.json` koşucuyu `Refused` yerine `JSONDecodeError` ile durduruyor; koşu başlamıyor.
- **Z3.** Aynı saniyede iki rapor istenirse ikincisi `FileExistsError` veriyor.
- **Z4.** Nedenin `docs/DURUM.md`'ye önceden yazıldığını kod denetlemiyor.

---
# Altıncı denetim: koşucunun ekran çıktısı

25 Aralık 2026, 15.21-15.27 TSİ. Kapsam: commit edilmemiş `src/runner` ve testleri. Geçici kopyada HEAD'in `src/gate`, `src/core`, `src/worlds` sürümleri kullanıldı. Çıktılar `V6` = `runs/stageB/audit_puanlayici/v6/`. Aksi yazmıyorsa ÇALIŞTIRILDI.

**Sonuç: GEÇTİ. Kalan bilgi, aşağıdaki açıklama ve çalışma kuralıyla kabul edilebilir.**

## Yöntem
`V6/blind.py`, gerçek komutları (`run`, yeniden `run`, `plan`, `traces`) 2 dünya x 2 tekrar x 3 kolluk gruplarda koştu. Koşucu, kayıt ve kopyalar gerçek; kollar, model istemcisi, kapı ve iz sorgusu vekildir. Çıktı: `V6/blind.txt`.

| Konu | Sonuç |
|---|---|
| Ü ve C'nin sonucu (doğru türden kesin hüküm, başka kesin hüküm, KANITLANMADI, ret, öneri yok, kol hatası) | 36 çiftin hepsinde, iki ayrı tablo sonucuyla, bütün çıktı ve çıkış kodu birebir aynı |
| Dünyaya ve kola göre karışık sonuçlar | aynı |
| Tablonun karar verdiği yuva | yuva satırları aynı; yalnız grup toplamları (istek, iz) değişiyor |
| Hüküm, kol, dünya, kabul veya ret sözcüğü | yok |
| Gerçek arıza | fark ediliyor: "infrastructure error; repeat it with --retry-failed" veya "internal error, final", yuva numarası, eksik sayısı, çıkış kodu 1; ayrıntı sızmıyor. `--retry-failed` düzeltilebilen arızayı kapatıyor |
| Kota ve servis durması | ekranda yazıyor; durduktan sonra tablonun karar verdiği yuvalar da ilerlemiyor (yapanın testi, `V6/pytest_console.txt`, 13 geçti) |
| Aşama 4 raporu | bayt bayt aynı |

## Kalan bilgi: gizlemek gerekmez, açıklamak gerekir
- **İstek ve iz toplamı:** kaç yuvanın modele devredildiğini kabaca gösterir. Tablonun dış dünyalarda 0 alacağı zaten yazılı. Ü ve C'nin doğru sayısını vermez: Aşama 4'te kabul edilen K4 koşuları 6-20, edilmeyenler 9-30 istek kullandı; aralıklar örtüşüyor (`V6/requests_vs_result.txt`).
- **Süre:** aynı biçimde örtüşüyor (45-845 s ve 43-1148 s). Tek tek satırların geliş zamanı, tablonun karar verdiği yuvayı belli eder.
- **Kota sayacı gizlenemez:** güvenli çalışmak için gerekir.

Ama komut daraltılırsa toplam, tek koşunun sayısı olur (`--cases`, `--arms`, `--repeats 1` veya koşu sürerken `quota --status`). Bu yüzden **koşul:** ana koşu yalnız tam komutla (bütün dünyalar ve kollar, tur tur) çalıştırılsın; koşu sırasında yuva başına istek sayılmasın. Raporda şu yazılsın: "Kapanıştan önce grup başına istek, iz ve süre görülebiliyordu; hükümler ve doğru sayıları görülmüyordu."

## Küçük
- **K-a.** Yuva numarasından kol ve dünya hesaplanabilir, çünkü sıra sabittir. Sonuç yazılmadığı için zararsız.
- **K-b.** "internal error, final" yalnız kapı kodunun hatasında (`gate_error`) çıkar; yani o yuvada kesin bir öneri yapıldığını belli eder, sonucunu değil.
- **K-c.** `--router off` ile açılan ayrı bir grup eskisi gibi hükümleri yazar. Pilot için gerekli; yeni dünyalarda kullanılmamalı.
- Beşinci denetimdeki Z1-Z4 sürüyor; Z1 artık kodda bilinen sınır olarak yazılı.

## Doğrulanmadı
- Gerçek model ve gerçek bulut iziyle ekran çıktısı görülmedi. Koşucu testlerinin tümü bu kodla yeniden koşulmadı, yalnız ekranla ilgili 13'ü.
- Geçici kopya silinmedi (silme adımı engellendi): `/var/folders/xx/user/T/tmp.Wr6A30wSfn`. Proje dışındadır.

---

# Yedinci denetim: iz puanları (commit bf2772c, 26 Aralık 2026)

**Sonuç: KALDI.** 50 değer doğru, gönderim güvenli. Ancak beş tanımdan ikisi dondurmaya uygun değil ve yordam, sağlamadığı bir kanıtı sağladığını söylüyor.

Kayıtlar: `runs/stageB/audit_puanlayici/v7/` (betikler ve `.txt` çıktıları). Platforma hiçbir şey yazılmadı; yalnız 10 GET yapıldı. Bu okumada (`live.py`) `.env` süreç içinde yüklendi; değer yazdırılmadı.

## 1. 50 değer: DOĞRU (ÇALIŞTIRILDI)
- `recompute.py` projeden hiçbir kod almadan ham kayıttan hesapladı: 50 değer, 0 fark. Karşılaştırma `scores.json`, gönderilen istek gövdeleri ve `read_back/` ile yapıldı. İz kimlikleri `trace_checks.jsonl` ile aynı.
- `live.py`: sunucuda şu an 50 değer var, 0 fark, fazladan puan yok. API'den okundu; arayüzde bakılmadı.
- `tests/test_push_scores.py`: 33 geçti.

## 2. Tanımlar: İKİSİ DÜZELMELİ
`evidence_complete` düzeltmesi açıkça yazılmış (`scores/README.md`): iki "no" görüldükten sonra kod değişti. Eski değerler saklı. Kod doğru: günlükte istek başına bir satır var (k4 hzmo 15 satır, 15 istek, 13 model çağrısı; k4 rbyo 9, 9, 8). README ölçülerin kör yazılmadığını da söylüyor.

- **D1 (düzelmeli), `evidence_complete` sözü koda uymuyor.** Söz "as many model calls are logged as were counted" diyor; kod HTTP isteklerini sayıyor. Sözü okuyan biri k4 hzmo ve rbyo için "no" bulur. Aynı söz platformdaki etikette de duruyor.
- **D2 (düzelmeli), `proposal_form_valid`.** Hakkı bittikten sonra gelen, biçimi düzgün bir öneri "malformed" sayılıyor: puanlayıcı böyle önerinin hükmünü hep `None` bırakıyor (`defs.py`: yes iken no oldu). Pilotta böyle öneri yok, 10 değer etkilenmedi.
- **D3 (küçük), `own_check_notices_fix`.** Çare yalnız bileşenle tanınıyor. Yanlış görevi taşıyan bir deney de "kabul edilen çare" sayılıyor ve haklı "present" diyen denetim "no" alıyor (`defs.py`). Tanımda sınır olarak yazılmalı.
- **D4 (küçük), özet eksik.** `code_sha256`; `read_run`, `on_the_list` ve `FILES` değişince aynı kalıyor (`guard.py`). Yordamın "hesaplayan kod değişirse betik durur" sözü tam doğru değil. Başka bir `--out` ile yeniden `define` da mümkün.
- `verdict_right` ve `no_wrong_verdict_sent` uygun.

## 3. Güvenlik: GEÇTİ (ÇALIŞTIRILDI, `guard.py`)
- Kapanmamış yeni dünya: score, push, export reddedildi, 0 istek. `--truth` verilmesi, boş veya `{}` `closed.json`, karışık grupta yalnız eski koşunun istenmesi de geçmedi.
- Sınır: koruma klasör adındaki dünya kimliğine ve `closed.json` dosyasının varlığına dayanır. Klasörü eski dünya adıyla yeniden adlandıran veya dosyayı elle yazan aşar. Kazaya karşı yeterli, kasta karşı değil.
- Beş yabancı veya taklit adres reddedildi, 0 istek. Yönlendirme izlenmiyor (test).
- Ağ hatasında anahtar ne ekrana ne günlüğe yazıldı.
- `src/` içinde bu puanları okuyan kod yok (grep). `src/scorer` kendi `<batch>/scores/` klasörüne yazar; `pilot1/scores/` ile çakışmıyor.

## 4. Yordam: GARANTİ ETMİYOR
- **Y1 (düzelmeli).** Adım 6 "Commit saati, yerel kayıtların notlardan sonra açıldığını gösterir" diyor. Göstermez: yalnız notun o saatte var olduğunu gösterir. Kayıtların önceden açılmadığı bakanın beyanıdır; böyle yazılmalı.
- **Y2 (düzelmeli).** Yalnız case-qvte hatası dışarıda tutuluyor. `NOTES.md` aynı hata türünü k4 case-hzmo için de yazıyor. Koşudan önce bilinen hatalar listelenip commit edilmeli; listedeki bir hata "izle bulundu" sayılmamalı.
- **Y3 (düzelmeli).** Bakan kişinin koşan ajandan ayrı olması yalnız sondaki bir notta; adım 5'in koşulu olmalı ve notta kimin baktığı yazmalı.
- İyi yanlar: çıktı açılmıyor, not iz kimliği ve saat istiyor, yanlış neden silinmiyor, hata çıkmazsa iddia yok.

## 5. Anahtar ve kişisel veri (`privacy.py`, `live.py`)
- Anahtar: hayır. `.env` içindeki 3 gizli değer 178 dosyada (pilot1, docs, scripts; `yeni_dunyalar` hariç) düz biçimde aranıp bulunmadı.
- E-posta: hayır. Ad, kullanıcı adı, ev klasörü yolu, makine adı: hayır. İzlerdeki kullanıcı adları yalnız sentetik deneme hesapları.
- Hesap kimlikleri: evet, küçük. `http.jsonl` (`annotator`, `organization`) ve `read_back/` (`annotator`) hesabın kimlik numaralarını tutuyor. Ad veya adres değil; depo herkese açılmadan maskelenmesi önerilir.

## Doğrulanamayan
- Kredi harcanıp harcanmadığı ve kuyruğun yeni mi oluştuğu; README de bakılmadığını yazıyor.
- İlk iki sürümün kodu: yalnız özeti saklı, metni yok.

## Yeniden denetim (commit cd93672, 26 Aralık 2026)

**Sonuç: KALDI.** Tanım ve yordam düzeltmeleri doğru. Kalan tek engel: "yalnız bf2772c" sözü doğru değil; bir dosyada hesap projesinin kimliği duruyor.

Kayıtlar: `v7/recheck.*`, `v7/ids.*`, `v7/ids_stage0.txt`, `v7/maskdiff.txt`. Bu turda ağa hiç çıkılmadı.

| Bulgu | Durum (ÇALIŞTIRILDI) |
|---|---|
| D1 `evidence_complete` | Düzeldi. Söz artık HTTP isteği diyor. 3 istek ve 3 satır: yes; başarısız denemeler günlükten çıkarılınca: no. |
| D2 `proposal_form_valid` | Düzeldi. Geç öneri sayılmıyor; bozuk öneri + geç öneri yine no; yalnız geç öneri: not measured. |
| D3 yanlış hedef | Sınır tanımda ve B16'da yazılı. |
| D4 özet | Düzeldi. Puanlayıcı dosyaları ve `FILES` özete giriyor. `pilot2/scores/definitions.json` şimdiki kodla aynı; yeniden `define` reddediliyor. Küçük: `runner/batch.py` (`attempts`, `read_events`) özette yok. |
| Değerler | v2 aynı 50 değeri veriyor. 36 test geçti. |
| Y1, Y2, Y3 | Düzeldi: commit saatinin neyi kanıtlamadığı yazılı, bilinenler listesi var, ayrı gözlemci zorunlu. |

**Hesap kimlikleri**
- Maskelenen 14 kimliğin (annotator, organization, project, queue, 10 queue_item) hiçbiri çalışma ağacında yok. Bütün git nesnelerinde arandı: yalnız bf2772c içinde, 21 dosyada. Maskeleme başka hiçbir şeyi değiştirmemiş.
- **K1 (düzelmeli):** çalışma ağacında kalan var mı? **Evet:** `runs/stage0/smoke_trace_20261224T140154Z.json`, bulut projesinin kimliği (`project` alanı, 5 kez). Yapanın maskelediği alan türüyle aynı, ama başka bir proje kimliği. bf2772c öncesinden beri commit'lerde (`ids_stage0.txt`). Bu yüzden "yalnız bf2772c" sözü bu 14 değer için doğru, genel olarak yanlış.
- Kimlik sayılmayanlar: `project_version_id` (SDK her süreçte rastgele üretir), `stage0` içindeki yerel sunucu kimlikleri.
- Küçük: `clean()` büyük harfli kimliği, `{"organization": {"id": ...}}` biçimini, liste içini ve `created_by` gibi başka alan adlarını maskelemiyor (`recheck.py`). Şimdiki yanıtlarda böyle bir kalıntı bulunmadı.
- Depo açılmadan önce eski commit'ler de temizlenmeli veya temiz bir geçmişle yayımlanmalı; bu kullanıcının kararıdır.
