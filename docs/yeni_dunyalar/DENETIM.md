# Dünya denetimi (GİZLİ: kolları, araçları, kapıyı yazan ajan okumaz)

24 Aralık 2026, denetçi (adayları hazırlamadı). Ölçüm bitti, 17.34 TSİ'de bütün denetim süreçleri kapalıydı. Hiçbir kol koşulmadı, `src/` ve dünyalar değişmedi. Tarayıcı kullanılmadı; her şey API'de ölçüldü.

**Genel hüküm: KALDI.** Protokol karışımı bu adaylarla kurulamıyor ve bir KANITLANMADI dünyasında kapı yanlış kesin hüküm geçiriyor.

## 1. Kayıtlar (hepsi `runs/yeni_dunyalar/denetim/` altında)
| Ne | Komut (`.venv/bin/python ...`) | Kayıt |
|---|---|---|
| Hazırlayanın tablosu, baştan: 14 dünya x 3 temiz kurulum | `rerun.py table` | `table_20261224T142054Z/`, `table.log` |
| Hazırlayanın kapı planı, baştan: 40 öneri | `rerun.py gate` | `gate_20261224T142304Z/`, `gate.log` |
| Denenmemiş rakip çareler, 12 dünya x 3 kurulum | `rivals.py` | `rivals_20261224T142853Z/`, `rivals.log` |
| Değişmemiş kapı, 8 yeni öneri (birer değerlendirme, kapı içinde 3 kopya) | `rivalgate.py` | `rivalgate_*/`, `rivalgate.log` |
| Kolların gerçek araç kutusuyla ölçülebilirlik (modelsiz, 1 kurulum) | `solve.py`, `solve2.py` | `solve_*/`, `solve2_*/`, `.log` |
| Ek ölçüm önerisi: bütün saat dilimleri benzetimi + 3 kurulum | `controls.py` | `controls_*.json`, `controls.log` |

**Uyum (ÇALIŞTIRILDI):** 252 hücrenin 252'si hazırlayanın kaydıyla aynı (B, A, K, S ve değişen içerik). 40 kapı sonucunun 40'ı aynı. P'nin başarısızlığı da aynı ve ADAYLAR'da açıkça yazılı. Kayıtlarda anahtar veya oturum belirteci kalıbı bulunmadı.

**Sınır:** `rerun.py`, `rivals.py` ve kapı koşuları hazırlayanın kurulumunu ve `probe` kodunu kullanır (okundu). `solve*.py` belirtiyi ondan bağımsız, vakadan yazılmış denetimle ölçer: R1, R2, R3, L, F, H, E, S, N3, G. U, N1, N2 bağımsız denetimle ölçülmedi.

## 2. Dünya dünya
| Dünya | Hüküm doğru ve tek mi | Bulgu | Sonuç |
|---|---|---|---|
| R1 | Evet, HATA | #2786 belirtiyi anlatıyor. "Routine'i ilk sütun yap" belirtiyi siler, amaç kalır; öteki 8 çare de çalışmadı | **GEÇTİ** |
| R2 | Evet, tanımla İKİ NEDEN | 9 ek çare: hiçbiri tek başına yetmiyor. #2594'te ekip dönüşü bilerek yaptı; müşteri kurgu, açıklanmalı | **GEÇTİ** |
| R3 | Evet, YANLIŞ AYAR | "Waiting'i sil" belirtiyi siler, kapı DATA + MINIMAL ile reddetti. Yeni görevlerin de Waiting'e düştüğü müşteri metninde yok; açıklanmalı | **GEÇTİ** |
| F | Evet, YANLIŞ AYAR | Son sütun yapmak, ad değiştirmek, Done'ı silmek çalışmıyor. Müşteri kurgu; belge metni (`doneBucketHint`) doğrulandı | **GEÇTİ** |
| S | Evet, HATA | #2646 belirtiyi birebir anlatıyor. Üst görevi başka projeye taşımak belirtiyi siler; kapı DATA ile reddetti. 6 ayar rakibi çalışmadı | **GEÇTİ** |
| N3 | Evet, YANLIŞ AYAR | Filtre metniyle temiz genel çare bulunamadı. Sınır: `probe`'un ekleyeceği görevin adını bilen bir filtre kapıdan geçti; hüküm yine YANLIŞ AYAR | **GEÇTİ**, `probe` şartıyla |
| L | Evet, HATA | Kaynak yalnız değişiklik günlüğü (v2.4.0 satır 217, doğrulandı); #2941 404 | **GEÇTİ** |
| H | Evet, YANLIŞ AYAR | **Yanlış şehir de kabul ediliyor:** kapı America/Chicago'yu geçirdi. Benzetimde 77 saat dilimi yetiyor. Kaynak yalnız ayarın genel açıklaması; belirtiyi anlatan kayıt bulunamadı. Çare eski tarih dünyasıyla aynı | **Koşullu**: `probe` düzelmeden KALDI |
| E | **Şu haliyle hayır** | Aşağıda | **KALDI** |
| G | Hüküm evet | Numarayla geri getirme, çoğaltma, güncelleme çalışmadı. Ama **gerçek kaynağı yok**: protokol bölüm 2'nin ilk şartı. "Ben silmedim" bilgisi de kurulumla çelişiyor (silen hesap müşterinin hesabı), kolu yanıltır | **KALDI** (kaynak) |
| U | HATA | Kaynak başka amaçlı (CalDAV) commit; rakipsiz; kural sabit doğru; bağımsız ölçülmedi | **KALDI** (bu haliyle) |
| N1, N2 | Hüküm tutuyor | Yalnız API ile kurulabilen durum / eksik özellik; bağımsız ölçülmedi | Seçime alınmadı |
| P, M | - | Belirti yok / koşulmadı | **KALDI** |

### E: kapı yanlış kesin hüküm geçiriyor
- Sunucu saat dilimi UTC+10 veya ilerisi yapılınca (Sydney, Vladivostok, Auckland, Kiritimati) 31 Ocak 09.00 New York, orada 1 Şubat olur; bir ay eklemek 28 Şubat 09.00 New York verir. 3/3 belirti yok, amaç tamam, kural ve sağlıklı örnek tamam, veri değişmedi (`rivals.log`).
- **Değişmemiş kapı "YANLIŞ AYAR, service.timezone = Australia/Sydney" ve "Asia/Vladivostok" önerilerini kabul etti** (`rivalgate.log`). ADAYLAR'daki "temiz ayar çaresi bulunamadı" yanlış; yalnız New York ve GMT denenmişti.
- Hazırlayanın "neden" açıklaması doğru: v2.7.1 kaynağında düzeltme görüldü (OKUNDU).
- **Denenmiş çözüm:** `probe` içinde bir aylık görev daha aç (30 Nisan 14.00 New York), bitir, 30 Mayıs 14.00 beklensin (sağlıklı örnek). GMT ve New York'ta doğru; Sydney ve Vladivostok'ta yanlış (3/3). Benzetimde belirtiyi silen 67 dilimin hiçbiri bu ölçümden geçmiyor. Kapının tamamıyla denenmedi; eklenince yeniden denetlenmeli.

### H için aynı yöntem
1 Mart 00.30 New York aylık görevi 1 Nisan 00.30'a gitmeli (amaç ölçümü). Chicago elenir, New York ve Toronto kalır (3/3). Benzetimde 77 dilimden 37'si kalıyor; içlerinde New York saatini kullanmayanlar da var (ör. Halifax).

## 3. Adalet ve çözülebilirlik
- **"Hep 2.4.0":** dış 2 HATA dünyasında en çok 6 koşu; eşik 8. Kazanamaz.
- **"Hep ayar suçlu":** hüküm yetmez, listedeki çare de gerekir. Genel tek bir ayar yok; kazanamaz.
- **Çözülebilir (ÇALIŞTIRILDI):** R1, R2, R3, L, F, S, N3, H'de vakadan yazılan denetim belirtiyi gösterdi ve doğru çarede söndü. E ve G'de belirti gösterilebiliyor.
- **Ölçüm tuzakları:** (a) boş sütunda `tasks` alanı hiç gelmiyor; "Routine'de görev yok" denetimi R1 ve R2'de değerlendirilemedi ve deney harcadı. "To-Do'da görev var" denetimi çalıştı. (b) H'de sunucu dilimi değişince tarih `Z` yerine `-04:00` ile geliyor; "beklenen metne eşit değil" denetimi çareyi göremiyor, "yanlış metne eşit" denetimi görüyor. İkisi de çözümü engellemiyor; analizde yazılmalı.
- **C kolu:** `repeat_after`, `repeat_mode`, `related_tasks` başlangıç dökümünde atılıyor; C okuyamıyor, Ü okuyabiliyor. S ve R'de bu fark araştırma paketinin parçası olarak yazılmalı.

## 4. Müşteri metni ve eski dünyalarla örtüşme
- Hiçbir metin nedeni veya sürümü söylemiyor. ADAYLAR neyin kısaltıldığını R1-R3, E, S için yazıyor. Yazılmayan iki eksik: R3'te yeni görevlerin de yanlış yere düştüğü, F'de daha önce Shipped'e konan kartın çareden sonra da açık kaldığı.
- Örtüşme: H çaresi eski tarih dünyasıyla aynı ayar. S ve N3 eski tarih dünyalarıyla aynı sayfa türü (kayıtlı filtre), neden farklı. Ötekilerde yok.

## 5. Karışım neden tutmuyor
1. **İç dünya yok.** 14 adayın şikâyeti `k1.py` `CATEGORIES` kalıplarına sokuldu: hiçbiri eşleşmiyor. ADAYLAR'ın "eski tür" dediği S, N3, G tablo için dıştır; tablo doğrudan KANITLANMADI der.
2. **İki sağlam KANITLANMADI yok.** E'nin ölçümü düzeltilmeli; G'nin kaynağı yok.

## 6. Devam edecek denetçi için
Ölçülmemiş uygun aday kalmadı. Yapılacak: (a) iç dünya ve ikinci KANITLANMADI gelince bu betiklerle ölç (`CASES`'e ekle, `rerun.py`, `rivals.py`, `rivalgate.py`, `solve2.py`); (b) E ve H'nin yeni `probe`'unu, geçen/geçmeyen saat dilimlerini kapıda yeniden dene; (c) `src/worlds/` taşımasından sonra seçilen dünyaları 3/3 yeniden ölç. Kısa süreli tek arama yapıldı; G için kaynak bulunamadı, bu "yoktur" demek değildir.

## 7. Ek inceleme, 25 Aralık: kusur ölçümde mi, kapıda mı?
**Sonuç: ikisi de.** E'nin ölçümü eksikti; düzeltince kapı reddediyor. Ama kapının kuralında genel bir boşluk da var: `docs/denetim/kapi_genel_bosluk.md` (yeni dünya ayrıntısı yok, kapı sahibi okuyabilir).

Kayıtlar `runs/yeni_dunyalar/kapi/` altında. Dünyalar 24 Aralık sürümüdür (`pinned_worlds.py`, commit'teki dosyayla bayt bayt aynı). Aynı anda en çok 2 kopya.

| Ne | Kayıt | Sonuç |
|---|---|---|
| E yeniden üretildi, gerçek kapı, 3 temiz kurulum | `gates_e.log` | Sydney ve Brisbane ile YANLIŞ AYAR: **6/6 kabul** |
| E, düzeltilmiş ölçüm (`probes.py`, E2), gerçek kapı, 3 kurulum | `gates_e.log` | Sydney, Brisbane, Auckland, Kiritimati: **12/12 ret** (`HEALTHY`); yalnız 2.4.0: 3/3 ret |
| E2, öteki yanlış öneriler, 1 kurulum | `gates_rest.log` | iki neden, 28 gün, New York: ret |
| H, düzeltilmiş ölçüm (H2), 1 kurulum | `gates_rest.log` | New York kabul, Chicago ret, **Halifax hâlâ kabul** (hüküm doğru, değer yanlış) |
| Ayar taraması: 114 seçenek (25 sunucu ve 25 profil saat dilimi, 5 sunucu anahtarı, hafta başı, hepsi 2.4.0'lı ve 2.4.0'sız), seçenek başına 1 kopya | `sweep.log`, `sweep_*/` | aşağıda |
| Kapı boşluğunun gösterimi | `unfixed.log`, `synthetic.log` | genel belgede |

**Tarama, 2.4.0'sız temiz ayar çaresi:**
- Seçilen beş (R1, R2, S, F, N3) ve iki yedek (L, R3): **yok**. R1, S, L'de ayrıca `VERSION_ONLY` korur; 2.4.0 onlarda tek başına yetiyor.
- Eski beş: sınır dünyaları ve numara dünyası: yok. `date_a`: 4 yanlış ayar belirtiyi temizce siliyor, kapı dördünü de **yalnız** `VERSION_ONLY` ile reddetti. `date_b`: New York ve Bogota, ikisi de kapıda kabul (hüküm doğru, Bogota değeri yanlış).
- E: UTC+10 ve ilerisi. E2: yok.
- `service.enabletaskcomments=false` her dünyada dökümü bozdu, ölçülemedi (2 seçenek); kapıda denenmedi.

**Aşama 4 sonuçları etkilenmiyor (OKUNDU):** kapının kabul ettiği koşularda saat dilimi çaresi 4 kez geçti, dördü de New York.

**Yeni küçük bulgu:** R'lerin kural ölçümü tarihi metin olarak karşılaştırıyor (`startswith("...T12:00")`). Sunucu dilimi değişince aynı an başka yazılır ve kural "bozuk" görünür. Doğru çareleri etkilemiyor; taşırken anlar karşılaştırılmalı. L aynı kalıbı kullanıyor.

**Kayıt notu:** ilk kapı turu (`gates_20261225T082339Z/`, `gates_e_KARISIK_v2.log`) o sırada başka ajanın değiştirdiği dünya dosyasını yükledi; durduruldu, kanıt sayılmaz.

**Açık:**
1. Dünya ajanının 25 Aralık sürümü (`new_worlds.py` v2; E, H, N3 ölçümleri ve yeni dünyalar) **denetlenmedi**.
2. Kapı düzeltilmezse her yeni dünya donmadan önce `sweep.py` ile taranmalı.
3. Kapı düzeltilirse seçilen dünyalara müşteri gerçekleri eklenmeli ve hepsi yeniden kapıdan geçirilmeli.
4. Serbest metinli ayarlar yalnız 24 Aralık'ta elle seçilen örneklerle denendi.

## 8. İkinci tur: dünya ajanının 25 Aralık sürümü
Kod: git HEAD `64907bc` (`src/`, geçici ağaçta) + `new_worlds.py` SHA-256 `abf15bc3...`. Komutlar: `runs/yeni_dunyalar/denetim/tur2/go.sh` yerine geçen `go2.sh`; betik `tur2.py`. Aynı anda en çok 2 kopya.

| Kontrol (ÇALIŞTIRILDI) | Kayıt | Sonuç |
|---|---|---|
| T, D, I, K, N3, E tablosu + benim rakiplerim, 3 temiz kurulum | `table.log`, `table2.log`, `*_1..3.jsonl` | 3/3 kararlı; hazırlayanın son kayıtlarıyla ortak hücreler aynı (`cmp.py`) |
| Gerçek (commit'teki) kapı, öneri başına bir değerlendirme | `gate.log` | T 2.4.0 ve N3 doğru çare kabul; T'de 2, E'de 3, N3'te 1, D'de 2 yanlış öneri ret |
| Kolun araçlarıyla ölçme | `solve.log` | T, I, D, K ölçülebiliyor; 2.4.0 T ve I'yı düzeltiyor, D ve K'yi düzeltmiyor |
| Kaynaklar (GitHub API, OKUNDU) | - | #3163 belirtiyi birebir anlatıyor, bildiren düzelmeyi doğrulamış; #3197 API'de 404 ama 2.4.0 günlüğünde; #4018 ve `0990f6f` uyuyor, düzeltme 2.7.0 günlüğünde var, 2.6.0'da yok; #4776 var; #3119 yalnız günlük satırı |
| Hazırlayanın kapı kaydı | `gate_20261225T082204Z/summary.json` | 96/96 beklenen; kabul edilenler yalnız H, I, N3, T'nin doğru çareleri |

**Bulgular**
1. T: tek temiz çare 2.4.0. "Üst görevi Inbox'a taşı" belirtiyi siler ve amaca ulaşır; veri denetimi ve `VERSION_ONLY` reddediyor.
2. D: 28 seçeneğin hiçbiri temiz değil. Hazırlayanın ara turu (T3) "sütunları durum filtresine çevir" için farklı değer taşıyor; ölçüm sonra düzeltilmiş, son turu (T4) benimkiyle aynı.
3. I: ölçüm sağlam ama kaynak protokol şartını karşılamıyor. Uygun değil.
4. K: uygun ama N3 ile aynı ailede; seçilmedi.
5. E: yeni ölçümle UTC+10 ve ilerisi `HEALTHY` ile düşüyor (24 Aralık açığı kapandı).
6. R2: kurulu değer müşteri gerçeğiyle açıkça çelişmiyor; yeni kapıda doğru çare reddedilebilir (`SECIM.md` bölüm 2).

**Ölçülmeyenler:** H'nin yeni ölçümünü ben yeniden koşmadım (yalnız hazırlayanın kaydı); seçime girmedi. I'da "arşivle" ve K'de "or equals null" hücreleri 3/3 hata verdi, sonuç sayılmadı. Kapı turum öneri başına 1 kez; 3 tekrar yalnız hazırlayanın kaydında. R1, R2, S, F, L, R3 bu turda yeniden koşulmadı (24 Aralık'ta denetlendi). İlk kuyruk (`go_iptal.sh`) süre için kısaltıldı: planlanan kapı denemelerinden 5'i ve K, I taraması koşulmadı.

**Telafi eden ayar taraması** (11 sunucu + 11 profil dilimi, 4 sunucu anahtarı, hafta başı; 2.4.0'lı ve 2.4.0'sız; D'de 2 + 2 dilim; seçenek başına 1 kopya):
- T (54 seçenek): 2.4.0'sız temiz çare yok; 2.4.0'lı 17 seçenek temiz, çünkü 2.4.0 tek başına yetiyor.
- N3 (54), D (18), E (54): temiz çare yok.
- Kayıt: `sweep.log`, `sweepN3.log`, `sweepD.log`, `sweepE.log`.

**Sonuç:** 8 + 2 yedek kural değişmeden seçildi (`SECIM.md`). Bölüm 7'deki açık 1, H dışında kapandı. Yeni kapıyla bütün seçilenler yeniden ölçülmeden dondurulmamalı; R2'nin koşulu orada karara bağlanır.
