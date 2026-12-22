# Devir: kod kapısı (Aşama 2)

Durum: **BAŞLAMADI (kod yok).** Gerekli dosyalar okundu, tasarım çıkarıldı; ilk yazma komutu çalışmadan duraklatıldı.

## Yapılan
- OKUNDU: PLAN, TASARIM, `docs/denetim/tasarim.md`, `src/core/`, `src/worlds/`, `src/vikunja_env/env.py`, iki dünya araştırması, denetçinin saldırı betikleri (`runs/audit_stage2/design/`).
- Diskte yalnız bu dosya var. `src/gate/`, `tests/test_gate*.py`, `scripts/verify_gate.py`, `runs/stage2/` yok. `src/core/`, `tests/test_core.py`, `docs/TASARIM.md` bu işte değişmedi.

## Çalıştırılan
Hiçbir test, kapı kararı veya Vikunja kopyası çalıştırılmadı. Ölçülmüş kapı sonucu ve karar süresi yok. Başlatılan süreç yok.

## Bitmemiş
- Engel olan tasarım düzeltmesi (gereksiz eylemler atılmadan parça sayılması) **hâlâ açık**. Dünya 3'ün gereksiz çağrılı çaresi bugünkü `core.compare.group_parts` ile tek parçaya birleşiyor (ÇALIŞTIRILDI, denetçi: `runs/audit_stage2/design/out_run2.txt`, satır 1).
- Kapı, gerçek kopya testleri, ham kayıt, TASARIM güncellemesi.

## Tasarım taslağı (TAHMİN, denenmedi)
1. `core/compare.py` içine ek işlev, var olan arayüz değişmeden: `needed_actions(remedy, failing, cures) -> actions`.
   - Sürüm sonda; sondan başa birer eylem çıkar; tam turda hiçbiri çıkmayana kadar yinele.
   - Kalan 3/3 geçerli, belirti yok ve amaç gerçekleşiyorsa çıkarma kalıcı. Boş çareye inme.
   - Bir eylem çıkınca 2xx dönmeyenleri de onunla birlikte çıkarmayı dene. Yoksa "boz, sonra temizle" çifti tek tek atılamaz.
2. `group_parts`, `PARTS`, `EACH_PART_ALONE` yalnız kalan eylemlerle hesaplanır. `MINIMAL`: bir değişiklik türü tümüyle atıldıysa kalır. Aynı türün tekrarı yalnız `spare_actions` olur.
3. Kapı: `src/gate/` yalnız `core` içe aktarır; `Lab`'i dışarıdan alır. `FORM` veya `HYPOTHESIS` kalırsa ölçmeden döner. Başarısız eylemli kopyada başka ölçüm yapılmaz. `baseline`, `restart`, `version` ikinci öneride yeniden kullanılır.
4. Ham kayıt: her kopya bir satır; her farklı `dump` bir kez tam yazılır, satırlar özetine (hash) başvurur.
5. Çare ve gereksizleri atılmış hâli `RULE`, `DATA`, `HEALTHY` için ayrı ayrı temiz olmalı (TASARIM'da yok, ek sıkılık).

## Denenecek açık soru
Rakip çare yalnız sunucu ayarıysa (ör. Dünya 5'te sunucu NY) `dump` değişmeyebilir; o zaman `RIVAL` doğru öneriyi düşürür. Ölç ve raporla, kuralı kendiliğinden gevşetme.

## Sıradaki kesin adım
`needed_actions` ile birim testlerini yaz, `.venv/bin/python -m pytest -q tests/test_core.py` koştur. Sonra TASARIM bölüm 5'i güncelle, `src/gate/` yaz, görevdeki kabul/ret matrisini gerçek kopyalarda `runs/stage2/` altına kaydet.
