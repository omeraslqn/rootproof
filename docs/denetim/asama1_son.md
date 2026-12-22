# Aşama 1 son denetimi: YARIM

Tarih: 23.12.2026. <private note removed> denetim yarıda durdu. Aşama 1 için GEÇTİ veya KALDI kararı **verilmedi**.
Kayıtlar: `runs/audit_stage1/final/`. Hiçbir şey düzeltilmedi, commit yapılmadı.

## Bitenler
**1. Testler (ÇALIŞTIRILDI).** `pytest tests/test_limit_worlds.py tests/test_index_date_worlds.py`: 35/35 geçti, 94 sn (`pytest.txt`, ham istekler `adapter/`). `src/core` ve `src/worlds` dosyalarının özeti denetimin başında ve sonunda aynı (`hashes_before.txt`).
Bu testler yapanındır; kapsadıkları:
- Dünya 1 ve 2'de 2.4.0 ve kart taşıma içerik alarmı vermedi. Dünya 3, 4, 5'te test edilen çareler ve 2.4.0 da vermedi.
- Dünya 3: `recurs` iki konum yolunda döndü, tanımlayıcı + 2.4.0'da 60 görevde dönmedi (sabit saat).

**2. Önceki denetimlerin düzeltmeleri (OKUNDU: kod ve belge).** Hepsi yerinde görünüyor:
- Dünya 1-2: `dump` API'nin döndürdüğü alanları `flatten` ile alıyor; cümlenin bizim kısaltmamız olduğu ve 18/81 hatalı koşu yazılmış.
- Dünya 3-5: `WRF-` beklentisi `customer_facts` içinde; konum çaresinin geçici olduğu, asıl #2725'ten fark, değişen alanlar ve `comment_count`/`is_unread` düzeltmesi yazılmış; karşılaştırma genişletilmiş.

**3. Kendi bozma denemelerim (ÇALIŞTIRILDI, 2.3.0, 1'er kez).** `.venv/bin/python runs/audit_stage1/final/attack.py`; sonuç `attack.txt`, `attack.json`. Bozmalar aynı kopyada art arda uygulandı.

| Dünya | Fark edilen | Fark edilmeyen | Hata |
|---|---|---|---|
| 1 | 28 | 12 | 1 |
| 2 | 25 | 12 | 1 |
| 3 | 27 | 10 | 1 |
| 4 | 28 | 12 | 1 |
| 5 | 28 | 12 | 1 |

Fark edilenlerden bazıları: tekrar, hatırlatıcı, etiket rengi ve çıkarma, yorum düzeltme ve silme, ilişki, görevi başka projeye taşıma, filtre açıklaması, görev silme.

Fark edilmeyenler:
- Beş dünyada: görev aboneliği açma ve kapama, proje aboneliği, tepki, proje sırası, görünümün varsayılan sütunu, avatar türü, paylaşım bağlantısı, ekip.
- Dünya 1, 2, 4, 5'te: liste ve pano içindeki görev sırası. Dünya 3'te ikisi de fark edildi.
- "Proje arşivden çıkarma" sayılmamalı: arşivleme 412 ile reddedildi (varsayılan proje), yani ortada değişiklik yoktu. Tablodaki tek hata da budur.

Kaçan isteklerin veriyi gerçekten değiştirdiği **ayrıca okunmadı**; bazıları etkisiz olabilir. Bu yüzden henüz "körlük" diye kesinleşmedi.

**4. Yok sayılanlar listesi (OKUNDU).** Olası açıklar: `*.subscription` "veri değil" diye atlanıyor, oysa abonelik kullanıcının kaydıdır; `project.position` ve `task.position` sıra bilgisini taşıyor. Gerçek kayıp gizleyip gizlemedikleri kesinleşmedi. Ekip ve paylaşımların kapsam dışı olduğu belgede yazılı; tepki, avatar ve abonelik yazılı değil.

## Bakılmayanlar
1. Kaçan bozmaların etkisi (değişikliği API'den veya veritabanından okuyup doğrulamak) ve önem kararı.
2. Kendi betiğimle yanlış alarm denemesi: doğru çareler ve 2.4.0, özellikle alanlar doluyken.
3. Dünya 3'ün sabit ve gerçek saat karşılaştırması.
4. Tekrarın tam olarak 35. veya 36. görevde döndüğü; yalnız "döndü" sonucu görüldü.
5. Kola görünen her şeyin dünya 1-2 ve 4-5 için yan yana kendi karşılaştırmam (açık sayfa yanıtları dahil). Yalnız yapanın testleri geçti ve kod okundu.
6. `20261222T220522Z` ve `20261222T220652Z` ham kayıtlarının özet ve belgedeki sayılarla karşılaştırılması. Klasörlere yalnız göz atıldı.

Devam sırası önerisi: 1, 6, 5, 3 ve 4, 2.

Denetim sonunda çalışan Vikunja veya denetim süreci kalmadı.
