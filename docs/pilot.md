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
