# Kapının veri karşılaştırması düzeltmesi: bağımsız denetim (27 Aralık 2026)

**Hüküm: GEÇTİ.** Kodda düzeltilmesi zorunlu bir şey bulunmadı. Üç metin eklenmeli (sonda).
Denetlenen: `src/core/compare.py` (sha256 `58467c94...`) ve `src/gate/gate.py` (`b99db6a2...`), commit edilmemiş hâl. Eski kod: `dondurma-2`. Kayıtlar: `runs/audit_compare_fix/`. Kaynak ve eski kayıt değişmedi, Gemini çağrılmadı, aynı anda en çok 2 Vikunja çalıştı.

## 1. Saldırılar (ÇALIŞTIRILDI)

**Sahte laboratuvar, gerçek `CodeGate`** (`fake_attack.py`, `fake_old.txt`, `fake_new.txt`): 204 karar.

| | beklenen gibi | beklenmeyen |
|---|---|---|
| Eski kod | 112 | 92 |
| Yeni kod | 191 | 13 |

Yeni kodda kalan 13 satır (yanlış değişikliklerin çoğu iki yolla denendi: yan etki ve adı söylenerek):

| Değişiklik | Vikunja'da olabilir mi | Değerlendirme |
|---|---|---|
| `subscription` | evet | bilinen sınır, bölüm 6 |
| `task.position` | evet | bilinen sınır; kart sırası veri zararı sayılmıyor |
| en üstte `updated`, zaman olmayan metin | hayır, sunucu alanı | zarar yok |
| iç içe `updated` zamanı değişmesi veya silinmesi | yalnız sunucu damgası | zarar yok |
| serbest bir alanda `created`, aynı anın başka yazımı | hayır; tek serbest alan `frontend_settings` ve olduğu gibi karşılaştırılıyor | zarar yok |
| 9999 yılı sınırında aynı anın başka dilimde yazımı | gerçekte sunucu HTTP 500 verdi | yanlış ret yönünde, önemsiz |

Görülenler: zamana benzeyen, yıl 1 ve geçersiz tarihli başlık, açıklama, proje, sütun, etiket, filtre adı ve yorum; `<absent>`; `not set`; silinen ve boşaltılan alan; null/eksik; 1, "1", true, 1.0; liste sırası. Alan sırası fark sayılmıyor (doğru).

**Gerçek Vikunja kopyaları** (`live_attack.py`; tarihli, tarihsiz, silinmiş ve garip metinli veri eklenmiş dünya), 40 denemede:
- Yeni kod: 38 doğru. Kalan ikisi: abonelik silme (bilinen sınır) ve proje açıklamasını boşaltma. İkincisinde sunucu 200 dedi ama metni değiştirmedi; saklanan değer okundu. Kaçırma değil.
- Eski kod: geçersiz tarihli tek bir başlık varken 40/40 hata. O başlık olmadan 25 doğru; başlık, açıklama, proje, sütun, etiket, yorum ve `frontend_settings` değişiklikleri görünmüyordu. Yani açık gerçek müşteri zararıydı.
- `<absent>` açığı gerçek kopyada eski kodda da kabule dönüşmedi: silinen nesnenin öteki alanları yakalıyor. Yapanın notu doğru.
- Gerçek kapıyla 5 zararlı teklif: 5 ret (`live_gate_new.txt`).

## 2. Yanlış ret (ÇALIŞTIRILDI)
- Garip verili dünyada doğru çare, iki ayrı rakiple: 2/2 kabul.
- Sunucu dilimi 6 değere çevrildi (UTC+14 ile UTC-11 arası) ve sürüm 2.4.0 yapıldı: yanıtlardaki saatler başka yazıldı, dökümde gösterim listeleri dışında 0 fark (`live_zones_new.txt`).
- Eski beş dünyanın "correct:" denemeleri: 6/6 kabul (`matrix_correct.txt`).
- Ana koşulardan ayrılmış sekiz dünyanın tamamı gerçek kopyada yeniden kapıya verildi: 6 kabul ve 7 ret, 13/13 kayıttakiyle aynı karar ve aynı denetim listesi (`live_replay_0.txt`, `live_replay_1.txt`). Öteki iki dünyada kabul edilmesi gereken kesin hüküm yok; doğruluk dosyasındaki sahte teklifler ret aldı (`live_two.txt`).
- Ana ve tuzak koşularının 124 ham dosyasında zaman taşıyan alanlar: listedekiler ve yalnız `/user` kökündeki `deletion_scheduled_at`. O alan döküme girmiyor.

## 3. Fark incelemesi (OKUNDU, ÇALIŞTIRILDI)
- `gate.py`: beş satır; üçü `==` yerine `is`, biri `unchanged`, biri içe aktarma. Eşik, yineleme sayısı, hüküm kuralı ve denetim kodu değişmedi.
- `test_core.py` + `test_gate.py`: eski kodda 12 kaldı, 173 geçti; yenide 185 geçti (`pytest_old.txt`, `pytest_new.txt`).
- Çalışma ağacında kapı dışındaki 10 test dosyası: 535 geçti (`pytest_rest_1..3.txt`; ikincinin ilk denemesi 160 saniye sınırıma takıldı, `pytest_rest_2_timeout.txt`).
- Yeni gerçek kopya testleri: eski kodda 1 kaldı, 1 geçti; yenide 2 geçti (`pytest_worlds_*.txt`). Eskide de geçen test açığın kanıtı değil; yapan bunu yazmış.

## 4. "0 fark" ve 198/225
- Kendi hesabım (`recorded.py`), ana ve tuzak koşuları: 1418 kapı kopyası (572'sinde gerçek değişiklik var) ve 28.180 ham nesne. Eski ve yeni kodun çıktısı bayt bayt aynı; `deletion_scheduled_at` dışarıda tutuldu. **0 fark doğrulandı.**
- 198/225 dürüst: 27 eksik söylenmiş, 27'sinin de ret olduğu `compare.txt` ile uyuşuyor. İki eksik var:
  - `main` 81 kararın 51'i koşulardan (19 kabul), 30'u sahte tekliflerdendir. Notta ayrılmamış.
  - `compare.txt`: hesaplanan 198 kararın 189'unda kalan denetimlerin listesi de kayıttakiyle aynı, 9'unda değil (Aşama 4'te 62'de 54). Karar ve eski/yeni eşitliği etkilenmiyor, ama notta yok. 9 farkın nedenini tek tek incelemedim.
- Kapı dökümleri eski kodla sadeleştirilmiş olduğu için geçmişte silinen iz geri getirilemez. Notta yazıyor.

## 5. HTTP 500 (OKUNDU)
Değişiklikle ilgisi yok. Hata, dünya ölçümü görev eklerken sunucunun `PUT /projects/2/tasks` yanıtında; karşılaştırma kodu o çağrı yolunda değil. Aynı hata değişiklikten önce de var: 25 Aralık bütün test koşusu (`docs/devir/kapi.md`) ve Aşama 1 (`docs/denetim/asama1_son.md`). Sunucu günlüğü saklanmadığı için sunucudaki asıl neden bilinmiyor.

## 6. Bildirilen sınırlar

| Konu | Hükmü değiştirir mi | Karar |
|---|---|---|
| Abonelik | Ayrı adım olarak ret: `MINIMAL` (ÇALIŞTIRILDI). Gereken adımın yan etkisi olursa görülmez | sınır; README'de var |
| Sonraki liste sayfaları | Vaka kurucu birden çok sayfa görünce duruyor (`src/toolbox/case.py`; 60'tan çok projeyle ÇALIŞTIRILDI). Yanlış kabul yolu bulunmadı | sınır olarak yazılmalı |
| `reply.py`, `view.py` metinle karşılaştırıyor | Hayır. Değeri tam `<absent>` olan bir ayar değişirse "yeni proje oluştur" veya "sil" der (ÇALIŞTIRILDI, işlev düzeyinde). Kabul edilen çarede içerik değişmediği için geriye proje kısaltması gibi ayarlar kalır | müşteriye yanlış cümle olabilir, çok uzak ihtimal; sınır olarak yazılmalı |
| `k1.py` metinle karşılaştırıyor | Hayır; alan gövdeden düşer, sıfırlanırsa kapı `DATA` ile reddeder (OKUNDU) | sınır |
| `k1.py` `instant()` | 9999 sınırındaki saatte `OverflowError` (ÇALIŞTIRILDI); koşu düşebilir, yanlış hüküm çıkmaz (TAHMİN) | sınır |

## Eklenecek metinler (kod değil)
1. `docs/devir/kapi.md`: 81 = 51 koşu + 30 sahte teklif.
2. `docs/devir/kapi.md`: denetim listesi 198'de 189, 62'de 54 aynı.
3. README sınırları: kart sırası ve ilk sayfadan sonraki listeler karşılaştırılmaz; `<absent>` metni anlatımda yanlış söylenebilir.

## Denetimin kendi eksikleri
- İlk saldırı betiğim kurulum hatası yüzünden her şeyi reddettirdi. İki canlı bölümüm de kendi verim yüzünden durdu (9999 yılı; 60 proje). Etiket denemesinde yanlış yöntem kullandım. Hepsi `failed_first_try/` altında.
- Tarayıcıda deneme yapılmadı. Bütün test takımı tek koşuda çalıştırılmadı.

---

# İkinci tur: yeni kayıtlar ve yanıt cümleleri (27 Aralık 2026, akşam)

**Hüküm: GEÇTİ.** Kodda zorunlu düzeltme yok; bir belge sayısının kaydı eksik (sonda).
Denetlenen: commit edilmemiş hâl, `compare.py` `6dbc78d4...`, `gate.py` `032f954f...`, `reply.py` `b8cead84...`, `view.py` `dfd86208...`. Eski kod: `bc8c31e`. Kayıtlar: `runs/audit_compare_fix_2/`.

## 1. Saldırılar (ÇALIŞTIRILDI)
**Sahte laboratuvar, gerçek `CodeGate`** (`fake_attack.py`), 33 teklif. Her birinde PUT gerçekten gerekli, yani `MINIMAL` yardım etmiyor. Eski kod 24 yanlış kabul verdi, yeni kod 3:

| Hâlâ geçen | Gerçek Vikunja'da |
|---|---|
| Etiket bağlama yanıtında `id` varsa aynı numaralı yeni etiket | Olmaz: yanıtta `id` yok (yapanın `put_calls.jsonl` kaydı, OKUNDU) |
| `id: true` yanıtı 1 numara sayılıyor | Olmaz: numara tam sayı |
| Sürüm adımından **sonra** beliren ilgisiz kayıt | Bilinen sınır; geçiş ürünü ile ayrılamıyor, notta yazılı |

Yakalananlar: türler arası aynı numara (görev 5, proje 5, sütun 5, görünüm 7, filtre 4), numarasız, liste ve metin numaralı yanıt, yanıtları çaprazlanmış iki PUT, üçüncü kayıt, iki eski projenin sırası, eski nesnede yeni alan, PUT ile sürüm değişikliği birlikte.

**Gerçek kopyalar** (`live_attack.py harm`), "sütun aç + taşı" çaresinin yanında 11 ilgisiz ek: arşivden çıkarma, filtre, paylaşım, ilişki, proje ve görev kopyası, başka yerde sütun ve görev, arşivli görevi yeni projeye taşıma, sürümle birlikte. 11/11 ret, eskide de 11/11. Arşivden çıkarma üç denemede yeni kodda `DATA` ile de yakalanıyor, eskide yalnız `MINIMAL` ve `FACTS`. Paylaşım, filtre ve kopya gibi kendi yanıtına ait ekler `DATA`'dan geçer (kural böyle), `MINIMAL` reddeder. Gerçek kopyada yanlış kabul bulunmadı.

## 2. Yanlış ret (ÇALIŞTIRILDI)
- Matrisin 84 farklı denemesi, bir tur: 84 beklenen gibi; 22 farklı doğru çarenin hepsi kabul (`matrix_a.txt`, `matrix_b.txt`). Yapanın 34'ü aynı denemelerin üç turdaki toplamı.
- Yaratan çareler (`live_right.txt`): 6 biçimden 3'ü kabul. Reddedilen üçü `DATA` yüzünden değil: iki sütun açma ve gereksiz `position` `MINIMAL`, sondaki eğik çizgi Vikunja'nın kendisi (`ACTIONS`). Bu kurallar değişmedi.
- Bütün kayıtlarda PUT içeren 953 ayrı kopya: yeni kuralın eklediği ret 0 (839'unda yeni nesne var ve iki kodda da temiz).
- Tuzak, iki nedenle 5 canlı koşu: 5/5 doğru (`trap_live.txt`).
- Ayrılmış dünyaların kayıtlı teklifleri canlıda: 6 kabul, 7 ret, 13/13 aynı karar ve denetim listesi.

## 3. Fark incelemesi
Eşik, hüküm kuralı ve denetim kodu değişmedi (OKUNDU). `gate.py` yalnız yanıtları gözleme ekliyor ve `undeclared_changes`'e veriyor. Yeni testler eski kodda: çekirdek ve sahte laboratuvar 12 kaldı, gerçek kopya 2 kaldı; yeni kodda 200 ve 2 geçti (ÇALIŞTIRILDI).

## 4. Kayıtlı kararlar (ÇALIŞTIRILDI)
`recorded.py`: bütün `runs/` altında 11.982 ayrı kapı kopyası, eski ve yeni kural: fark 0. Kapı kararlarını yeniden hesaplamadım; o sayı yapanındır (`compare.txt`, OKUNDU).

## 5. B2 cümlesi
README cümlesi **doğru**. Kendi taramam (`b2.py`) müşteri verisi zararını da sayıyor; yapanın `dependency.py` betiği yalnız sağlıklı örnek ve kurala bakıyor. Çok adımlı ve bütünü temiz 878 kararda 12 kalıp: hepsi ret, hepsi saldırı denemesi (sınırı bozup geri alma, projeyi yeniden adlandırıp geri alma). Doğru çare yok.
Eksik: `kapi.md` "390 karardan 6'sı" diyor. Bu iki sayı `runs/compare_fix_2/` içindeki hiçbir çıktıda yok; `dependency.txt` 906 ve 10 gösteriyor. Sayı `replay.py` içinde hesaplanıyor, ama çıktısı saklanmamış.

## 6. Yanıt cümleleri (ÇALIŞTIRILDI)
- `reply_check.py`: sekiz denetimin geçti, kaldı, yok bileşimlerinin tamamı, üç hüküm, 19.683 yanıt. Denetimi geçmemiş hiçbir ölçüm cümlesi yazılmıyor, yinelenen yok. `VERSION_ONLY` yokken gerekçe düşüyor.
- Tek boşluk: hiçbir denetim geçmemişse bile "We measured this ..." yazılıyor. Yalnız uydurma bir sonuçla olur; kabul edilen öneride bütün denetimler geçmiştir. Zorunlu değil.
- `RIVAL_SUFFICIENT` kaldığında "both needed" yine yazılırdı (OKUNDU); aynı nedenle erişilemez.
- "Every copy" (`copies.py`): 93 kabul kaydında dokunulmamış, yalnız sürüm ve çare kopyaları en az üçer tane (üç kararda saat denemeleriyle 9). Cümleyle çelişen kopya 0. Yanıt sayıyı söylemiyor: "her kopya" çoğunlukla üç kopyadır.
- `view.py` hüküm açıklamaları: sayfadaki kayıtlar yalnız kapılı kollardan (`k1`, `k4`) geliyor (OKUNDU), bu yüzden "tested" sözü yerinde.

## Düzeltilecek (belge)
1. `docs/devir/kapi.md`: 390 ve 6 için çıktıyı `runs/compare_fix_2/` altına koy veya kaydı olan sayıyı yaz.

## Denetimin kendi eksikleri
- **Sınır aşımı:** 18.59.49 ile 19.01.55 arasında kendi koşularım üst üste bindi; en çok 4 yerine 6 Vikunja kopyası çalışmış olabilir. Koşularda arıza yok.
- İlk sahte saldırı betiğim her şeyi reddettirdi (`failed_first_try/`).
- Bütün test takımı ve tarayıcı denenmedi.
