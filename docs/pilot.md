# PİLOT: gerçek gemini-3.5-flash-lite ile ilk küçük koşu

**Bu bir pilottur. 60 koşuya dahil değildir, puanlanmaz. Future AGI izi YOKTUR**; span'lar yalnız yerel OpenTelemetry JSONL dosyasındadır (`trace.target = none`).

23 Aralık 2026, 10:46-10:55 TSİ, commit `e4e7eef`, `src` temiz. Ham kayıt: `runs/pilot/`. Özet `runs/pilot/summary.txt`, üreten `runs/pilot/summarise.py`. Aksi yazmıyorsa sayılar ÇALIŞTIRILDI.

## Dünya seçimi
Kural koşudan önce yazıldı (`runs/pilot/SELECTION.md`): A = alfabetik ilk `case_id` (`case-hzmo`); B = şikâyet grubu A'dan farklı olanların alfabetik sonuncusu (`case-wkdu`).

## Koşular
| Koşu (klasör zamanı) | Durum | HTTP isteği (503) | Toplam token | Süre (hız beklemesi) |
|---|---|---|---|---|
| K2 A `074639` | llm_error (503) | 1 (1) | 0 | 1,9 s |
| K3 A `074641` | completed | 1 (0) | 14.891 | 22,4 s (3,0) |
| K2 A `074710`, tekrar | completed | 1 (0) | 15.407 | 20,5 s (0) |
| K4 A `074731` | llm_error (art arda 3 kez 503) | 7 (3) | 56.402 | 44,5 s (2,6) |
| K4 A `074958`, tekrar | completed | 17 (0) | 345.278 | 111,9 s (44,1) |
| K4 B `075158` | completed | 19 (3) | 534.498 | 215,1 s (126,5) |

Toplam 46 istek (sınır 60), 7'si 503; 429 yok. Yarım kalan iki koşu `--retry-failed` ile birer kez tekrarlandı. İkisi de hükümden önce, yalnız 503 yüzünden bitmişti; kayıtları duruyor.

## Mekanik
- Araç şemaları kabul edildi (K2/K3 1 araç, K4 5 araç). `required` K2/K3'te çalıştı. K4'te bütün istekler `auto` idi; son iki çağrıdaki `required` yolu DENENMEDİ.
- 39 başarılı yanıtın hepsi `finish_reason=tool_calls`; bozuk JSON ve araçsız yanıt yok. Bozuk olan, argümanların biçimi (aşağıda).
- Düşünce imzaları geçmişte korundu (16/16 ve 15/15 mesaj); imza kaynaklı ret yok.
- K4 girdisi büyüyor: A 13,1k -> 27,9k; B 18,1k -> 41,1k token.
- Girdi tahmini / gerçek = 0,97-1,24. K2/K3'te düşünme 4,9-5,2k token, ayrılan 4.000'i aşıyor; toplam tahmin %5-8 düşük kaldı.
- Hız: 60 saniyede en çok 11 istek ve 193.014 token (iç sınır 12 ve 200.000). B'de süreyi dakika başına token sınırı belirledi.
- Gecikme: K4 turu 1,1-12,4 s; K2/K3 19-20 s.
- 25 çağrı sınırına ulaşılmadı. Bitiren iki K4 koşusu da 10 deney ve 2 önerinin tamamını harcadı.
- Kayıtlar tam: her klasörde `end`, bütün istekler defterde kapanmış, tohum koşu sonrası değişmemiş. Klasörlerde Google anahtarı biçimi (`AIza`) bulunmadı.
- Kapı iki öneriyi ölçümden önce HYPOTHESIS aşamasında reddetti (`gate_copies = 0`). **Kapının ölçüm yolu gerçek modelle denenmedi.**

## Kusurlar: protokol / altyapı (düzeltilebilir)
Gerekçe araç ile doğrulayıcının uyuşmazlığıdır, bu dünyaların cevabı değil. Düzeltme bütün kollara aynı uygulanmalı ve 60 koşudan önce dondurulmalı.

K4'te ücretlenen 21 deneyin 12'si hiçbir ölçüm üretmedi (yarım koşu 1/1, A 8/10, B 3/10).

1. **`summary` zarfı.** Başlangıç durumu modele `{"omitted_fields", "summary"}` içinde gösteriliyor (`core/logic.py`, `summarise`), kontrol ise zarfsız tam gövdede değerlendiriliyor. Zarfın yola yazılmayacağı modele söylenmiyor. Model `body.summary...` yazdı: K2 tekrarı, K4 A e1-e2, K4 B e1. K1 zarfı kendi kodunda açıyor.
2. **Baştaki `/`.** Şema "Path relative to the API root" diyor, kod `/` ile başlamayanı aynı cümleyle reddediyor. 5 okuma ve 1 deney boşa gitti; yarım koşuda aynı hata üç kez üst üste geldi.
3. **Hata metinleri yeri söylemiyor.** "wrong fields for a API action" hangi hipotez veya alan olduğunu belirtmiyor; A'da aynı hata 3 deney yaktı (model rakip çare için `"value": "..."` yer tutucusu yazmıştı).
4. **Şema doğrulayıcıdan gevşek.** Çare çağrısında `GET` enum'da var ama reddediliyor; API eyleminde `call` zorunlu görünmüyor. K2 tekrarının tek önerisi bu `GET` yüzünden biçimsiz sayıldı.
5. **Biçim hatası deney harcıyor.** Hiçbir kopya ölçülmeden reddedilen istek de ücretli. Bu bir tasarım kararıdır; değişecekse sonuçlara değil ilkeye dayanmalı.
6. **503 çağrı sınırından düşüyor.** K2/K3 sınırı 1 olduğu için tek 503 koşuyu bitiriyor. K4'ün 1 s + 2 s beklemesi yoğunluk dalgasına kısa kaldı.
7. Küçük: sızıntı taraması modelin kendi kimliğini (`h_misconfig`) "verdict word" diye işaretledi (yanlış alarm). Aynı dünyanın `case_sha256` değeri süreçler arasında 1 saniyelik `created` farkıyla değişebiliyor.

## Kusurlar: model muhakemesi (bu dünyalara göre AYARLANMAZ)
Bu dünyalar test setidir; istem veya eşik bunlara bakarak değiştirilmez.
- Belirtiyi yakalamayan veya hep doğru olan kontrol yazma.
- Kontrolü doğrulamadan sürüm deneyi yapma.
- Kayıtlı hipotez kimliğini farklı metinle yeniden kullanma (A e9, B e8).
- B'de yanlış kontrolle doğru çareyi çürütme. Aynı hüküm ve çare sonradan REFUTED doğdu; bu `TASARIM.md` satır 38'deki bilinçli kuraldır, hata değildir.

## Hükümler (PİLOT, sonuç değildir)
| Koşu | Kayıtlı hüküm | Not |
|---|---|---|
| K2 A tekrar | NOT_PROVEN | SOFTWARE_BUG önerisi biçimsiz sayıldı |
| K3 A | NOT_PROVEN | modelin kendi önerisi |
| K4 A tekrar | NOT_PROVEN | önce SOFTWARE_BUG, kapı reddetti |
| K4 B | NOT_PROVEN | önce MISCONFIGURATION, kapı reddetti |

## 60 koşu tahmini (TAHMİN; bitiren yalnız 2 K4 koşusuna dayanır)
5 dünya x 3 tekrar x 4 kol; K1 model çağırmaz.
| | Beklenen | Aralık |
|---|---|---|
| İstek | ~310 (K4 15 x 18 = 270; K2/K3 30; tekrar ~10) | 290-405; 405 tekrarsız en kötü durum |
| Token | ~7,1M (K4 15 x 440k; K2/K3 30 x 15k) | 5,6-8,5M |
| Süre | ~55 dk (K4 41 dk; K2/K3 11 dk; tekrar) | 40-70 dk |

Süreye K1 ve kapı ölçümü dahil değil. İstekler bir günlük kotaya (iç durma 480) sığar, ama düzeltmeden sonraki yeni pilot aynı günün kotasını paylaşır. Düzeltmeler K4'ün tur sayısını değiştirebilir. 503 oranı 7/46 idi ve kümeli geldi; gün içinde değişebilir.

## Kota
Defter 10:55'te 60 gösterdi: ekrandan okunan 14 + bu pilotun 46 isteği. Kullanıcının ekranıyla KARŞILAŞTIRILMADI.

---

# İKİNCİ PİLOT (protokol düzeltmelerinden sonra)

**Pilottur; 60 koşuya dahil değildir, puanlanmaz. Future AGI izi YOKTUR** (anahtarlar hâlâ yok); yalnız yerel OpenTelemetry JSONL.

23 Aralık 2026, 20:21-20:31 TSİ, commit `3a65cec`, `src` temiz, komut `zsh runs/stage3/pilot2.sh`. Dünyalar, kollar ve sıra ilk pilotla aynı. Ham kayıt `runs/pilot2/`, özet `runs/pilot2/summary.txt`. Aksi yazmıyorsa sayılar ÇALIŞTIRILDI.

| Koşu | Durum | Çağrı / HTTP isteği (503) | Toplam token | Süre (bekleme) |
|---|---|---|---|---|
| Şema denemesi | kabul edildi | 1 / 1 (0) | - | 1,8 s |
| K2 A | completed | 1 / 1 (0) | 12.525 | 17,6 s (2,3) |
| K3 A | completed | 1 / 1 (0) | 12.963 | 17,1 s (0) |
| K4 A | completed | 20 / 33 (13) | 512.840 | 387,4 s (172,3) |
| K4 B | **llm_error**: tek çağrıda art arda 4 kez 503 | 9 / 12 (4) | 215.751 | 186,7 s (98,0) |

Toplam 32 çağrı, 48 istek, 17'si 503; 429 yok. Betik B'de çıkış kodu 1 ile durdu. **B tekrarlanmadı:** 25 çağrılık yeni koşu, izin verilen 53 çağrıyı aşabilirdi (32 + 25 = 57). Yani B'nin bitmiş koşusu yok.

## Beş kusur gitti mi?
| Kusur | Durum | Kanıt |
|---|---|---|
| Ölçümsüz ama ücretli deney | Büyük ölçüde gitti | 12 ücretli deneyin 1'i ölçümsüz (önce 21'in 12'si). 7 istek ücretsiz geri çevrildi |
| Yol / zarf uyuşmazlığı | Gitti | `body.summary` hiç yazılmadı. Tek ölçümsüz deneyde (A e2) yol, o yanıtta bulunmayan bir alanı gösteriyordu |
| Baştaki `/` | Gitti | `/` olmadan yazılan yollar kabul edildi |
| Şema ve hata metni | Araçlarda gitti, **kapıda sürüyor** | Araç hataları alanı adıyla söylüyor. Kapının FORM reddi hâlâ yalnız "The proposal is incomplete or malformed." |
| 503 | Kısmen | Yeniden denemeler çağrı sınırından düşmüyor ve A'yı 13 adet 503'e rağmen bitirdi; B'yi kurtarmadı |

## Sorulan öteki noktalar
- **K4'ün zorunlu son turları: yine DENENMEDİ.** A 20. çağrıda bitti (sınır 25), B yarım kaldı. Bütün K4 istekleri `auto`.
- **Kapı ölçümü: yine DENENMEDİ.** Kapıya giden üç öneri (K3'te 1, K4 A'da 2) ölçümden önce FORM veya HYPOTHESIS aşamasında reddedildi; `gate_copies = 0`. Gerçek modelle **kapı süresi ölçülemedi**.
- Yeni şema anahtarları (`anyOf`, `minItems`, `minimum`, `pattern`) canlı uçta kabul edildi. Ama kabul, uyma garantisi değil: K4'ün yazdığı 32 hipotezin 8'inde zorunlu `statement` yoktu.
- İmzalar korundu (19/19, 8/8). 60 saniyede en çok 9 istek, 183.989 token.
- Kayıtlar tam; `AIza` biçimi K4 klasörlerinde bulunmadı.

## Kalan kusurlar: protokol / altyapı
1. **503 dalgası.** 5/15/45 s aralar yaklaşık 95 saniyelik bir dalgayı aşamadı. İki pilotta K4 denemelerinin 2/5'i bu yüzden yarım kaldı. Koşu başına en çok 2 deneme olduğundan 60 koşuda kayıp beklenir. Seçenekler: daha uzun ara, 503'te bitmiş koşuya ek deneme hakkı, başka saat.
2. **Kapının FORM mesajı nedeni söylemiyor.** Kayıtta "rival remedy changes the same thing as the remedy" yazıyor, modele gitmiyor; bir öneri böyle harcandı. Neden biçimseldir, ölçüm sonucu taşımaz. Mesajın bilerek kısa tutulup tutulmadığı tasarım sahibine sorulmalı.
3. Küçük: `statement` eksikliği ve ardından gelen "id already registered" reddi ücretsizdir ama tur ve token harcar (A'da 5, B'de 2 istek).
4. **Kota ayırması.** Her K4 koşusu 100 istek ayırıyor; sayaç 380'e gelince yeni K4 başlamaz.

## Kalan kusurlar: model muhakemesi (AYARLANMAZ)
- Şikâyeti ölçmeyen, her durumda doğru kontrol yazma (A: sütunun adı ve HTTP 200).
- Yanlış kontrolle bir çareyi çürütüp sonra aynı çareyi önerme (kalıcı REFUTED kuralı bilinçlidir).
- İstemde yazan rakip kuralına uymama: aynı şeyi değiştiren veya zaten kurulu sürümü seçen rakip.

## Hükümler (PİLOT, sonuç değildir)
| Koşu | Kayıtlı hüküm | Not |
|---|---|---|
| K2 A | SOFTWARE_BUG | kapısız kol, hiçbir şey ölçülmedi |
| K3 A | NOT_PROVEN | SOFTWARE_BUG önerisi FORM'da kaldı |
| K4 A | NOT_PROVEN | iki TWO_CAUSES önerisi reddedildi (FORM, HYPOTHESIS) |
| K4 B | yok | 503 |

## 60 koşu için yeni tahmin (TAHMİN; iki pilotta biten 3 K4 koşusuna dayanır)
| | Beklenen | Aralık |
|---|---|---|
| Çağrı | ~295 (K4 15 x 17,7; K2/K3 30) | en kötü 405 |
| HTTP isteği | ~400 | 350-455 (503 oranı %15-35), yarım koşu tekrarları hariç |
| Token | ~7,5M | 5,5-8,5M |
| Süre | ~70 dk | 40-110 dk; K1 ve kapı ölçümü hariç |

Ayırma kuralı yüzünden 60 koşu büyük olasılıkla **iki kota gününe** yayılır. Defter bu kota gününde 48 istek gösteriyor; kullanıcının ekranıyla karşılaştırılmadı.

---

# TEKNİK DENEME: K4'ün zorunlu son turları

**Denemedir; sonuç değildir, puanlanmaz. Future AGI izi yoktur.** 23 Aralık 2026, 20:44-20:45 TSİ. Komut: `PYTHONPATH=src .venv/bin/python -m runner probe-k4 --out runs/probe_k4` (`case-hzmo`, çağrı sınırı 5). Kod: `3a65cec` ve `src/` içinde commit edilmemiş değişiklikler. Ham kayıt `runs/probe_k4/`. ÇALIŞTIRILDI:

- **`tool_choice="required"` çalışıyor.** 4. ve 5. istek yalnız `propose_verdict` aracıyla gitti; ikisi de HTTP 200 ve geçerli bir `propose_verdict` çağrısı döndürdü (17,0 s ve 12,0 s).
- **Zorunlu öneri uçtan uca işledi.** Kapı ilk öneriyi HYPOTHESIS aşamasında reddetti; ret modele döndü, model ikinci öneriyi verdi ve koşu `completed` bitti. Kapı ölçümü yine çalışmadı (`gate_copies = 0`).
- **503: bu denemede hiç gelmedi** (5 çağrı, 5 istek). Yeni uzun bekleme düzeni bu yüzden canlıda DENENMEDİ; servisin düzeldiği de 5 istekten çıkarılamaz.
- **`quota --status`:** önce 48, sonra 53 kullanılmış; ayrılan 0, kalan 426 (sayaç 480'in altında kalır). Kullanıcının ekranıyla karşılaştırılmadı.
