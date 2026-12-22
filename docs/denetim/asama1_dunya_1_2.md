# Denetim: Aşama 1, dünya 1 ve 2

Tarih: 23.12.2026. Denetçi bu işi yapmadı ve hiçbir şeyi düzeltmedi. Her şey API düzeyinde; tarayıcıda deneme yok.

**Dünya 1: GEÇTİ. Dünya 2: GEÇTİ.** Kapıdan (Aşama 2) önce iki düzeltme gerekli, aşağıda.

## Çalıştırılanlar
- `.venv/bin/python runs/audit_stage1/limit/repro.py` (kendi kurulumum ve HTTP istemcim; `limit_worlds` kullanılmadı, yalnız süreç başlatma ortak). Çıktı: `repro.txt`, ham istekler `repro.json`.
- `.venv/bin/python runs/audit_stage1/limit/attack.py` (yapanın `probe` ve `dump` işlevlerini bozma ve kandırma). Çıktı: `attack.txt`, `attack.json`.
- `pytest tests/test_limit_worlds.py tests/test_core.py`: 29 geçti (3'ü bu dünyaların).

## 1. Yeniden üretim (ÇALIŞTIRILDI, hücre başına 1 taze kopya)
| Dünya | Hücre | Taşımalar | Sonda veritabanı satırı |
|---|---|---|---|
| 1 | başlangıç / yeniden başlatma / sınır 3 | 412 / 10004 | 0 |
| 1 | yalnız 2.4.0 | 200, 200, 412 | 2 |
| 1 | sınır 4 | 5 x 200, ret yok | 5 |
| 2 | başlangıç / yeniden başlatma / yalnız 2.4.0 | 412 / 10004 | 2 |
| 2 | kartları çıkarma | 200, 200, 412 | 2 |
| 2 | filtreyi görünüme kaydetme (2.3.0) | 412 / 10004 | 2 |
| 2 | aynı + 2.4.0 | 200, 200, 412 | 4 |

Hepsi yapanın tablosuyla uyumlu. Dünya 1'de "Doing'i boşaltma" hücresini kendi istemcimle koşmadım (sütun zaten boş); yapanın kaydında 3/3 etkisiz.

## 2. Sınır denetimi adil mi?
Evet.
- İki dünyada aynı kod. Hüküm veya sürüm bilgisi içermez.
- Kayıtlı filtre istisnası sonucu değiştirmiyor: 84/84 denemede API sayısı ham `task_buckets` satırına eşit. Ham satır sayılsaydı da aynı sonuçlar çıkardı.
- Dikkat: kayıtlı filtre panosundaki sorgu (`bucket_id = X`), 2.4.0 düzeltmesinin kullandığı koşulla aynı (OKUNDU). Döngüsellik riskini yukarıdaki veritabanı karşılaştırması kapatıyor; bu karşılaştırma yalnız doğrulama betiğinde var, `probe` içinde yok.
- Yapanın "koşulmadı" dediği durum koşuldu: 2 kart Doing'e kondu, sonra filtreden çıktı. `real_cards` boş döndü, 2.4.0 de bu satırları saymadı (ilk ret gerçek 2 kartta).
- Kandırma denemeleri: görünüm filtresi veya kayıtlı filtre değiştirilip 2.4.0'a geçilince `rule_intact` hayır. Sütunu yeniden adlandırıp sınırsız yeni "Doing" açmak 2.3.0'da işe yaramıyor. Gizli kartları başka projeye taşımak belirti, amaç ve kuralı geçiyor ama içerik değişikliği olarak yakalanıyor. Tek kart çıkarmak da temiz geçiyor; bu gerçek bir çare.
- Başlangıçta `rule_intact` dünya 1'de hayır, dünya 2'de evet. Bu değer kola gösterilirse cevabı sızdırır. Tasarım göstermiyor; Aşama 2-3 denetiminde bakılmalı.

## 3. Bozunca yakalanıyor mu?
- Sağlıklı pano: sınır 0, 1, 5, kart silme, sütun silme: iki dünyada 5/5 `healthy` hayır.
- Veri, yakalananlar: başlık, açıklama, bitti durumu, yorum silme, görev silme, proje değiştirme.
- **Veri, yakalanmayanlar:** `percent_done`, `start_date`, `hex_color`, etiket ekleme. İki dünyada da `dump` farkı 0. `dump` açıklamasındaki "All user data visible through the API" doğru değil.
- Kurulumda bu alanlar boş olduğundan mevcut 84 denemenin sonucunu etkilemiyor; ama bunları değiştiren bir çare `DATA` denetimini geçer.

## 4. Tarafsızlık ve sızıntı
- Şikâyet, müşteri bilgisi, sürümler, ayar, saat, `probe` ve `dump` iki dünyada aynı (test var, okundu).
- Geçici filtre `open_page` yolunda yalnız sorgu parametresi: `?filter=done%20%3D%20false`. Yorum yok. Dünya 1'de sorgu yok.
- Başlıklar, kart adları ve `case_id` nötr. `src/` ve `scripts/` içinde issue numarası bulunmadı.
- `Case` metnini üreten kod henüz yok. Bu yüzden kolun göreceği son metin **doğrulanamadı**; yalnız `World` alanlarına bakıldı.
- Müşteri cümlesinin bizim kısaltmamız olduğu PLAN.md ve TASARIM.md'de yazılı, `dunya_1_2.md` içinde **yazılı değil**.

## 5. Kayıtlar ve sayılar
- `20261222T215742Z`: 84 deneme, 0 hata, tekrar farkı 0, sağlıklı 84/84, API = veritabanı 84/84. Belgedeki tablolar, geçiş sayıları (117 -> 128) ve 20 kayıp içerik alanı ham kayıtla uyuşuyor.
- `20261222T215334Z`: 66 deneme, 0 hata. Eski sayım yalnız görünen kartlara bakıyordu; "filtre kaydet + 2.4.0" orada yanlışlıkla sağlam görünüyor. Belgede açıklanmış.
- `20261222T215533Z`: 81 denemenin 18'i hatalı (dünya 1'de 6 deneme x 3). Neden: `expand=buckets`, kayıtlı filtre panosu yerine kartın kendi projesindeki sütunu döndürüyor; API 0, veritabanı 2-6 kart. İki sürümde de kayıtta görüldü. Belgede başarısız koşu olarak açıklanmış, 18 sayısı yazılmamış.

## Gerekli düzeltmeler
1. `dump`: görevin bütün içerik alanlarını karşılaştır (en az `percent_done`, tarihler, renk, etiketler, tekrar, atananlar, hatırlatıcılar) veya kapsamı açıkça sınırlı yaz. Aşama 2'den önce.
2. `dunya_1_2.md`: cümlenin bizim kısaltmamız olduğunu ve asıl raporun ayırt edici bilgi içerdiğini yaz.

Öneri: başarısız koşu satırına 18/81 ekle; `docs/DURUM.md` hâlâ Aşama 1 için "Başlamadı" diyor.
