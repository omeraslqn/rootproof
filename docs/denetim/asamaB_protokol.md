# Aşama B protokolü denetimi (taslak 1)

24 Aralık 2026. Denetçi protokolü yazmadı, değiştirmedi. Gemini çağrılmadı, `.env` açılmadı, `docs/yeni_dunyalar/` ve `runs/yeni_dunyalar/` içeriği açılmadı. Etiketler: ÇALIŞTIRILDI / OKUNDU / HESAP / TAHMİN.

**Sonuç: KALDI.** Eski sayılar tutuyor. Eşikler bugünkü haliyle "hep 2.4.0'a yükselt" tahminiyle de geçilebilir; pilot, yönlendirici yüzünden modeli hiç çalıştırmaz; donma sonrası üç kaçış yolu açık. Sekiz zorunlu düzeltme aşağıda, metniyle.

## 1. Sayılar
Komut: `runs/stage4/main/k*/llm.jsonl` ve `runs/stage3/quota/gemini-3.5-flash-lite.jsonl` üzerinde tek seferlik Python sayımı (kaydedilmedi); `recount.txt`, `asama4_sonuc.md`, `src/runner/{quota,llm,batch,policy}.py` OKUNDU.

| İddia | Kontrol | Sonuç |
|---|---|---|
| Ü koşu başına 15 istek | K4 227/15 = 15,13; 24 x 15,13 = 363. En az 6, en çok 30 | Doğru, ama "24 x 15 = 363" yazımı aritmetik olarak yanlış (360) |
| C koşu başına 4 istek | K3 26/15 = 1,7; C daha uzun, ölçülmedi | TAHMİN, makul |
| 505 istek, 2 gün | 363 + 96 + 46; günde en çok 479 | Doğru |
| Tavan 984 | 24 x (25 + 5) + 24 x (6 + 5). 5 = kodun yeniden deneme payı | Doğru. Mutlak tavan değil: 503'te bir çağrı 10 kez denenebilir (`MAX_ATTEMPTS`) |
| 8,4 milyon token | K4 321.984/koşu x 24 = 7,73 M; C TAHMİN; tekrarlar görünmüyor | Yaklaşık doğru; tekrarlarla 9 M dolayı |
| Pilot 190 istek | 2 x 5 dünya x (15 + 4) | Doğru, ama bulgu B3 |
| Durma 480, dakikada 15 / 12 | `quota.py` | Doğru |
| Token/dakika | Sınır 250.000, kodda 200.000. Ana koşuda en yoğun 60 sn: 193.230 token, 10 istek. En büyük çağrı 44.864 | **Protokolde yok.** Ajanda hızı istek değil token belirliyor; 9 M token en az 45 dk. Güne sığar |
| Eski 503 oranı | Defterde 383 denemenin 88'i 503, 2'si yanıtsız | 15,13 ortalamasının içinde |
| p = 0,125; %31 | 0,5^3; 1 - 0,05^(1/8) = 0,312 | Doğru |

## 2. Eşikler
Benzetim (ÇALIŞTIRILDI, 40.000 tekrar; tablo dış 5 dünyada 0, iç dünyada 3/3 varsayıldı; parantez: iç dünyada 0). p = modelin kesin dünyada koşu başına başarı olasılığı.

| Durum | Ü - T geçer | Ü - C geçer |
|---|---|---|
| Ü = C, p = 0,3 | 0,04 (0,09) | 0,04 (0,04) |
| Ü = C, p = 0,5 | 0,43 (0,63) | 0,05 (0,06) |
| Ü = C, p = 0,7 | 0,92 (0,98) | 0,03 (0,04) |
| Ü 0,8, C 0,4 | 0,99 (1,00) | 0,66 (0,75) |
| Ü 0,7, C 0,4 | 0,92 (0,98) | 0,45 (0,53) |
| Ü = C, tam 3 dünya hep çözülüyor, ötekiler 0,1 | 1,00 | 0,00 |

- **Gürültü:** Ü - C eşiği sağlam (yanlış alarm en çok yaklaşık %6). Tek kolay dünya en çok 3 verir; 8'e yetmez.
- **Tek yönlü yapı:** dış dünyalarda tablo yapısı gereği 0'dır (`k1.py`: başka tür doğrudan KANITLANMADI). "Ü - T en az 8" gerçekte "model 15 dış koşunun en az 8'ini çözdü" demektir. Karşılaştırma değil, mutlak başarı ölçütüdür; böyle yazılmalı.
- **B1, asıl açık:** Çare her YAZILIM HATASI'nda aynı: 2.4.0. Kapı, hiç deney yapmamış bir koldan bunu kabul eder; rakip olarak herhangi bir sunucu ayarı RIVAL'i geçer (`gate.py` 204-208). Ham örnek: `runs/stage4/main/k3_case-rbyo_r2_*/events.jsonl` 4. olay, tek çağrı, 0 deney, "2.4.0" + rakip `service.timezone`, kabul. Bölüm 2 dış YAZILIM HATASI sayısına üst sınır koymuyor. 3 dış hata dünyası olursa "hep yükselt" 9 koşu ve 3 dünya ile eşiği **modelsiz** geçer.

## 3. Ü - C
Şema, kip, döküm, ret iletisi ve öneri hakkı eşitlenmiş; eski K3 kusuru gideriliyor. Kalan karışım: araç ve deney, 25'e 6 çağrı, yaklaşık 10 kat token, hipotez kaydı. Kayıt ters yönde de işler: çürütme kilidi yalnız Ü'yü bağlar. Protokol "paket" diyor, ama eşik satırının adı "Araştırmak tek çağrıdan iyi". C tek çağrı da değil (B5).

## 4. Açık kapılar
- **B2 Bozuk dünya:** koşudan sonra dünya çıkarmak, C'nin önde olduğu veya yanlış hüküm geçen dünyayı silebilir. "İki türlü yazılır" deniyor, hangisinin karar verdiği yazılmıyor.
- **B4 Tartışmalı çare:** kapının kabul ettiği, listede olmayan çare "yanlış kesin hüküm" sayılmıyor. Kapının gerçek hatası burada saklanabilir. Kimin karara bağladığı yazılmamış.
- **B6 KANITLANMADI puanı tanımsız:** "Doğru" çare listesi istiyor; bu hükmün çaresi yok. Bütçesi biten koşu da "doğru" olur. Eşikler bu dünyaları da içerebilir.
- **B7 Turlar arası:** sayıyı kimin nasıl açtığı yazılmamış; ham kayıt herkese açık. "En çok bir kez baştan" hakkı, sonuç görüldükten sonra kullanılabilir.
- Sağlam olanlar: biten koşu yinelenmez, iki kayıt kalır, Ü'de eksik "doğru değil" sayılır; `batch.py` `why_skip` bunu uyguluyor. Kolun kendi hatası `completed` olur, yinelenmez.

## 5. Devir kuralı
Kodla ve doğru cevap olmadan uygulanabilir: koşu `completed` ve kabul edilmiş **kesin** öneri yoksa devret. Dikkat: K1 sonda `NOT_PROVEN` önerir ve bu da "acc" kaydedilir; koşul `accepted and verdict.definite` olmalı. Ayrıca kapı, dünya başına cevabı bilen birinin yazdığı `probe` ile ölçer (B8): yönlendirici cevabı okumaz, ama yeni şikâyette ölçüm kendiliğinden yoktur.

## 6. Takvim
22-24 Aralık hızı (5 dünya, kapı, kollar, 60 koşu; `git log`) göz önünde sığabilir. En dar yer 26-28: 8 dünya, elle ölçüm, denetim, pilot, donma. Eski aşamalarda birden çok KALDI çıktı. Kısma sırası var, **tetik tarihi yok**. Koşu süresi sorun değil: 45 LLM koşusu yaklaşık 113 dk sürdü.
**B3 Pilot çalışmaz:** eski beş dünyanın hepsini tablo çözer (15/15). Yönlendirici açıkken model aşaması hiç başlamaz; C ön koşulu da ölçülemez.

## 7. PLAN ve CLAUDE.md
- PLAN "K3-K4 karşılaştırması kısılmaz" der; protokol C kolunu 3. sırada kısıyor. C, K3'ün yerine geçiyor. Plan değişikliğidir, kullanıcıya açıkça sorulmalı.
- PLAN'daki İKİ NEDEN ölçütünün yeni dünyalarda karşılığı yok; söylenmemiş (küçük).
- Başka çelişki bulunmadı: ücretsiz model, eşik değişmez, başarısız koşu saklanır, Bulut hedefi `DURUM.md`'de kayıtlı.

## Zorunlu düzeltmeler (metin aynen)
**B1.** Bölüm 2 ilk madde: "**5:** tablonun üç şikâyet türü dışında, cevabı kesin; **tam 2 YAZILIM HATASI, en az 2 YANLIŞ AYAR**." Bölüm 5 "Model tabloya değer katıyor" eşiği: "Ü, T'den kesin cevaplı dünyalarda **en az 8 koşu** fazla doğru **ve en az 3 dünyada** en az 2 koşu önde; **bu dünyaların en az biri YANLIŞ AYAR veya İKİ NEDEN**." Altına: "Tablo dış dünyalarda yapısı gereği 0'dır; bu eşik modelin mutlak başarısını ölçer. 'Hep 2.4.0' tahmininin alacağı puan (dış YAZILIM HATASI dünyası x 3) her tabloda yanında yazılır."

**B2.** Bölüm 6 "Dünya bozuk": "Bozukluk incelemesini yalnız kol sonuçlarını görmemiş dünya denetçisi, yazılı gerekçeyle başlatabilir. Sonuç iki türlü yazılır; **bir iddia ancak iki sayımda da eşiği geçerse yapılır**. Çıkarılan dünyadaki yanlış kesin hüküm ve sahte çare kabulü yine sayılır. 6'dan az dünya veya hiç KANITLANMADI kalmazsa iddia yok."

**B3.** Bölüm 3 "Ön koşul" başına: "Eski dünyalarda tablo hepsini çözdüğü için pilotta yönlendirici kapatılır; Ü ve C'nin model aşaması doğrudan çalıştırılır. Yönlendirici ayrıca modelsiz testle sınanır."

**B4.** Bölüm 5 "Çare listede yoksa ..." cümlesi yerine: "Kapının kabul ettiği, hükmü doğru ama çaresi listede olmayan koşu 'tartışmalı'dır; doğru sayılmaz. Kolu bilmeyen dünya denetçisi çareyi modelsiz ölçer: geçerli değilse **ulaşan yanlış kesin hüküm** sayılır, geçerliyse tartışmalı kalır. Liste donmadan sonra genişletilmez. Karar çıkana kadar '0 yanlış' yazılmaz."

**B5.** Bölüm 5 eşik adı: "**'Araştırma paketi, araştırmasız kısa koldan iyi'**". Bölüm 3'te C: "T, sonra araştırmasız kısa kol + kapı". Ü - C maddesine: "Çağrı sayısı (25'e 6), token ve yalnız Ü'yü bağlayan çürütme kaydı da farkın içindedir; 'araştırmak' veya 'muhakeme' tek başına neden gösterilemez."

**B6.** Bölüm 5 "Doğru" tanımı: "**Kesin dünyada** doğru = hüküm doğru ve çare önceden yazılan listede. **KANITLANMADI dünyasında** doğru = biten koşuda kullanıcıya kesin hüküm ulaşmaması; modelin bunu kendisi mi söylediği, bütçenin mi bittiği ayrı yazılır. Üstünlük eşikleri (Ü - T, Ü - C, C - T) yalnız kesin dünyalarda sayılır."

**B7.** Bölüm 6 son cümle: "Her tekrar turundan sonra bir betik yalnız 'yanlış kesin hüküm: var / yok' yazar. Son koşu bitene kadar kimse başka sonuç saymaz, ham kayıt okumaz." Bölüm 7 Donma'ya: "Baştan koşma kararı yalnız durum koduna dayanır, doğru sayıları açılmadan ve gerekçesi `docs/DURUM.md`'ye yazılarak verilir; sayılar açıldıktan sonra baştan koşulmaz."

**B8.** Bölüm 5 "Söylenemez"e: "Kapı her dünyada, cevabı bilen birinin elle yazdığı ölçümü kullanır. Sonuç, ölçümü hazır şikâyetler içindir; 'ürün herhangi bir yeni şikâyeti çözer' denemez."

## Küçük düzeltmeler
1. Bölüm 4: "Ü 24 x 15,1 = 363". Ekle: "Token sınırı dakikada 250.000 (kod 200.000'de tutar); ajanda hızı bu belirler. 984, çağrı başına yeniden deneme payı 5 iken geçerlidir."
2. Bölüm 1: "Kapı tablonun **kesin** hükmünü kabul ederse" koşulunun kodda `accepted and definite` olduğunu yaz; tablonun kabul edilen KANITLANMADI önerisi devirdir.
3. Bölüm 6, ilk satır: "Ü - T tutmadı (C - T tutsa bile)". Şimdi bu durum tanımsız.
4. Bölüm 8 kısma sırasına tetik: "27 Aralık 20.00'de 8 dünya GEÇTİ almadıysa 6'ya inilir; 29 Aralık 11.00'de `dondurma-2` yoksa C kolu düşer." "Yalnız senin kararların"a: "**4. C kolunu kısmak** PLAN'daki 'K3-K4 karşılaştırması kısılmaz' kuralını değiştirir; izin veriyor musun?"
5. T aşaması her tekrar için bir kez koşulup üç kolda paylaşılsın; yoksa Ü - T'ye ortam oynaklığı girer.
6. "Yeni dünyalarda İKİ NEDEN sınanmadı" cümlesi Söylenemez'e.

## Doğrulanamayan
- Protokolün yeni dünyalar görülmeden yazıldığı: yalnız beyan. Denetim başında `docs/yeni_dunyalar/` listede yoktu.
- C'nin 4 istek ortalaması ve yeni dünyalarda Ü'nün 15 istekte kalacağı.
- Konsoldaki gerçek kota: yalnız koddaki not ve defter okundu.

---

# Sürüm 2 denetimi (24 Aralık 2026, commit `0d131a6`)

**Sonuç: KALDI, tek zorunlu düzeltme (Z1).** Protokol, `yarisma_kurallari.md`, `policy.py`, `DURUM.md` ve çalışma ağacındaki koşucu farkı OKUNDU. Yeni dünya klasörleri açılmadı. Yarışma sitesi yeniden açılmadı; tarihler yalnız proje notuyla karşılaştırıldı.

| Konu | Sonuç |
|---|---|
| B1-B8 | Hepsi istenen anlamda girmiş |
| Küçük 1, 2, 3, 5, 6 | Girmiş |
| Küçük 4 (tetik) | 27 Aralık tetiği girmiş; "C düşer" bilerek alınmamış |
| Sapma 1: C hiç kısılmaz | Doğru. PLAN'la uyumlu; benim önerdiğim tetik uyumsuzdu |
| Sapma 2: pay koşu başına | Doğru. **Hata benimdi:** "çağrı başına 5" yazmıştım; `reserve(run, llm_calls + RESERVE_MARGIN)` koşu başınadır, 24 x (25+5) + 24 x (6+5) = 984 |
| Değerlendirmeler (bölüm 8) | Hüküm, kapı, eşik ve sayımı etkilemiyor; yeni dünya puanı sayım açıldıktan sonra; düzeltme yalnız donmadan önce. Açık yok |
| Takvim | 23.59 IST = 21.29 TSİ, iki tarih de nota uyuyor. 28 Aralık çok dolu (TAHMİN) |

## Zorunlu
**Z1. Karar 2 açıkken donma yasak değil.** Bölüm 6'nın ilk iki satırı onaya bağlı. Onay koşulardan sonra gelirse karar sonuca bakılarak verilmiş olur; ön kaydın amacı bozulur. Bölüm 7 "Donma" maddesinin başına aynen:

"Karar 2 kullanıcıdan yazılı cevap almadan ve bölüm 6'nın ilk iki satırı buna göre kesinleşmeden `dondurma-2` atılmaz; ana koşu başlamaz. Cevap sonradan değiştirilmez."

## Küçük (şart değil)
1. Karar 2 sorusu yalnız "Ü - T tutmazsa" durumunu soruyor, ama ikinci satır da ona bağlı. Soruya ekle: "Ü tabloyu geçer ama C'den iyi çıkmazsa, daha ucuz olan C yerine yine Ü mü gönderilsin?" Eski onayın "ajan demeden teslim" olduğu ve bunun değiştiği de açıkça söylensin.
2. Bölüm 8'e: "Gemini anahtarı değerlendirme için platforma girilmez; gerekirse önce kullanıcıya sorulur."
3. Çalışma ağacındaki `k3b` şu an 2 çağrıyla sınırlı; protokolde C en çok 6 çağrı. Donmadan önce eşitlenmeli. Kod denetimi yapılmadı.

---

# Sürüm 4 denetimi (25 Aralık 2026, commit `8acceba`)

**Sonuç: KALDI, tek zorunlu düzeltme (S1).** Kapsam: `git diff e7071ea -- docs/ASAMA_B_PROTOKOL.md`, `src/scorer/{protocol,truth,fakes,__main__}.py`, `src/runner/policy.py`, `docs/denetim/{kapi_genel_bosluk,asamaB_puanlayici}.md`. Yeni dünya klasörleri açılmadı. `pytest tests/test_scorer_protocol.py tests/test_scorer.py`: 127 geçti (ÇALIŞTIRILDI). Kapı kodu değişiyor, denetlenmedi.

| Konu | Sonuç |
|---|---|
| Eşikler | Tablo değişmemiş. Kod aynı: Ü - T 8 koşu / 3 dünya / biri başka neden; Ü - C 4 / 2 / C hiçbirinde 2 önde değil; en az 6 dünya; iz hedefi bulut |
| Karar 2 | Anlamı aynı, onay işlenmiş (`19b7a45`). Onayın kendisi yalnız proje kaydından okundu |
| Karar dosyası | Kim, ölçüt, körlük yazılı; şüphede modelin aleyhine. Kod şemayı ve `auditor_saw_results: true` reddini uyguluyor. Dosya git'te izlenebilir |
| Eksik T / Ü / C | Kod metinle aynı; hiçbir yönde Ü'yü kayırmıyor |
| Ara rapor | Üç sayı, bekleyen tartışma turu durduruyor; kod aynı |
| Biçim kuralı | `form_repairs=4` iki kolda da; C 6, Ü 25 çağrı |
| Otomatik doldurma | Açıklanmış, farkın içinde sayılmış |
| Kapı gerçekleri, yedek | Yalnız donmadan önce, yalnız ölçümle. Açık yok |
| T | `git diff dondurma-1 -- src/arms/k1.py` boş |

## Zorunlu
**S1. Sayılar açıldıktan sonra eksik yuva doldurulabiliyor.** Metin yalnız "baştan" koşmayı yasaklıyor. `scorer protocol --closed` eksikleri sayıp toplamı gösteriyor; koşucu bundan sonra aynı grupta kalan yuvaları yine koşabilir (`runner` içinde `scores` veya `closed` denetimi yok, OKUNDU). Sonuç az farkla kaldıysa devam etmek seçimdir. Ayrıca karar 3 "eksik iddialar düşer" derken bölüm 7 ve kod, Ü - T'yi eksiklerle de hesaplıyor. Bölüm 7 "Eksik koşular" sonuna aynen:

"**Kapanış:** Doğru sayıları bir kez açılınca (`--closed` dahil) hiçbir yuva koşulmaz, yinelenmez veya doldurulmaz; o an eksik olan eksik kalır. Kapatma kararı ve nedeni, sayılar açılmadan önce `docs/DURUM.md`'ye yazılır. Eksik varken Ü - T yalnız eksikler 'doğru değil' sayılarak hesaplanır; Ü - C, C'de eksik varsa düşer. Karar 3'teki 'eksik iddialar düşer' bu anlamdadır."

## Küçük (şart değil)
1. Önceki denetimlerimde atladığım: yanlış kesin hüküm geçse de kod "model tabloya değer katıyor" iddiasını MET gösterebilir. Bölüm 6'ya: "Yanlış kesin hüküm varsa sayısı her üstünlük iddiasıyla aynı cümlede yazılır."
2. "6 ayrı kök neden" yedek girerse değişir; donmada güncellensin. İddia tutarsa önde olunan dünyaların kaç kök neden taşıdığı da yazılsın.
3. Gövde kararı "donacak kodla son pilot" istiyor; kısma sırası ise önce ikinci pilotu siliyor. İlk pilottan sonra kod değişir ve ikinci pilot yapılmazsa Ü - C iddiası düşer; bölüm 9'da söylensin.
4. Bölüm 6 "Dünya bozuk" satırı ölçütü "bölüm 2 şartları" diyor, karar dosyası tablosu daha dar liste veriyor. "Karar dosyasındaki liste geçerlidir" densin.
5. Bölüm 2'ye: gerçekler yalnız kolun da gördüğü şikâyet, `customer_facts` veya kurulum verisinden çıkar (`docs/devir/kapi.md`'de var, protokolde yok).

---

# Sürüm 6 denetimi (25 Aralık 2026, commit edilmemiş fark, taban `8a129f6`)

**Sonuç: GEÇTİ.** `git diff HEAD -- docs/ASAMA_B_PROTOKOL.md` ve sürüm 4 -> 5 farkı OKUNDU. Yeni dünya klasörleri açılmadı; kod değiştirilmedi.

| Konu | Sonuç |
|---|---|
| Sürüm 4'teki S1 | "Kapanış" sürüm 5'te aynen girmiş; beş küçük not da işlenmiş |
| Eşik, kol, sayım | Farkta bölüm 3, 4, 6, 7 ve eşik tablosu yok; değişmemiş |
| Kök neden 7 | Geçerli metinde tek yerde, 7. Kalan "6"lar değişiklik geçmişi. p = 0,125 (3 dünya) ve %31 (8 dünya) kök nedenden türemiyor, "iyimser" kaydı duruyor; değişmemeleri doğru |
| İKİ NEDEN | "Aşama 4, tek dünya, K4 2/3" `recount.txt` ile aynı (wkdu: OK, NOT_PROVEN, OK). Eşikteki "veya İKİ NEDEN" etkisiz kalıyor, çelişki değil |
| Kapının doğru çareyi reddi | Yazılı doğru çare yine 3/3 kabul edilmek zorunda (bölüm 2); sınır başka çareler için. Bölüm 5 ile çelişmiyor |
| Yedek ve durma | Seçim ana koşudan önce, ölçüme bağlı; karşılanamazsa kullanıcı karar veriyor ve yazılıyor. Sonuç seçme yolu açmıyor |
| 6 dünyanın kalkması | Bölüm 6'daki "6'dan az dünya" koşu sonrası bozuk dünya içindir, ayrı kural; `MIN_WORLDS = 6` ile uyumlu |

**Küçük:** `src/scorer/truth.py` `MIXES` hâlâ 6 dünyalık cevap dosyasını kabul ediyor ve kalkan bölüm 9 seçeneğine atıf yapıyor. Sonucu değiştirmez; donmada 8 dünya olduğu elle de doğrulanmalı.

**Doğrulanmadı:** 7 kök neden, değişimin gerekçesi, yedeğin türü ve 8 dünyanın geçtiği. Bunlar dünya denetçisinin kaydına ve yönetici bildirimine dayanıyor; klasör bana yasak. "Hiçbir model koşusu yapılmadı" ifadesi de bağımsız sınanmadı.

**Puanlayıcı (farkı OKUNDU, test yeniden koşulmadı):** eşik sabitleri aynı; kapanış kilidi, iddianın yanında yanlış hüküm sayısı ve önde olunan dünyaların kök neden sayısı eklenmiş, metinle uyumlu. Kök neden sayısını rapor cevap dosyasından hesaplıyor; 7 ile aynı çıktığı donmada bakılmalı. `src/scorer/heldout_truth.json` cevap içerdiği için bilerek açılmadı.

---

# Sürüm 7 denetimi (26 Aralık 2026, commit edilmemiş fark, taban `c3e813c`)

**Sonuç: GEÇTİ, dört küçük not.** Yasaklı klasörler açılmadı. Gemini çağrılmadı. Sayımlar `runs/stageB/pilot{1,2}/**/llm.jsonl`, `events.jsonl` ve kota defteri üzerinde tek seferlik betikle yapıldı (ÇALIŞTIRILDI, betik kaydedilmedi).

| Konu | Sonuç |
|---|---|
| Eşik, kol, sayım | Farkta bölüm 5, 6, 7 yok; bölüm 3'te kol tablosu ve biçim kuralı aynı |
| Pilot 1 | 10/10 bitti, 61 HTTP isteği (C 8, Ü 53) |
| Pilot 2 | 10/10 bitti, 85 HTTP isteği (C 9, Ü 76) |
| Kota günü | İkisi de aynı günde: defterde 146 = 61 + 85 |
| Toplam | 505 + 146 + 75 = 726 (yaklaşık 725); 505 + 146 + 130 = 781. Doğru |
| Gövde kararı | Çelişmiyor: son pilot ve donacak kod şartı duruyor. Bilgi: C'nin POST/PUT eylemlerinde boş gövde pilot 1'de 0/5, pilot 2'de 0/8; karar üçüncü pilotundur |
| Donma, bölüm 8 | Çelişmiyor; düzeltme donmadan önce, üçüncü pilotta bulunan yalnız açıklanıyor |
| Yeni dünyalara göre ayar | Yol açmıyor: pilotlar eski dünyalarda, yeni dünyalardan bilgi gelmiyor, bölüm 7 körlüğü sürüyor, tur sayısı kapalı |
| Açıklık | "Araçlar pilotlar görüldükten sonra iyileştirildi" ve "hiçbir iddiaya dayanak olmaz" açıkça yazılı |

## Küçük (şart değil)
1. "Yerel kayıtlar açılmadan commit edildi" kanıtlanmış gibi yazılmış. `docs/IKINCI_PILOT_IZ_YORDAMI.md` bunun beyan olarak yazılmasını istiyor; commit saati (10.13.58) yalnız notun o an var olduğunu gösterir. "(gözlemci ve yönetici beyanı)" eklensin.
2. Üçüncü pilottan sonra kullanıcı kararıyla teknik düzeltme yapılırsa: "kod değiştiği ve dördüncü tur olmadığı için gövde kararı `false` olur, Ü - C iddiası düşer." Karar dosyası kuralından çıkıyor, açık yazılsın.
3. Giriş ve sürüm notu "yeni dünyalarda hiçbir koşu yapılmadan" diyor; dünyalar kapıyla modelsiz ölçüldü. Sürüm 6'daki "hiçbir model koşusu" daha doğru.
4. 130 tavanına varılınca kalan koşuların ne olacağı yazılmamış (çağrı sınırları toplamı 155). "Tavana varılırsa tur eksik sayılır; C'nin koşuları eksikse gövde kararı `false` olur" denebilir.

**Doğrulanmadı:** kullanıcının üçüncü pilot onayı (yönetici bildirimi; `docs/DURUM.md` içinde kaydını bulmadım), kör gözlemin gerçekten kör olduğu, yeni dünyalarda hiçbir model koşusu yapılmadığı.
