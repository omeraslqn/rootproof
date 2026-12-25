# Devir: kod kapısı

Kurallar `docs/TASARIM.md` bölüm 5'te, kod `src/gate/gate.py` ve `src/core/compare.py` içinde. Kabul/ret matrisi: `scripts/verify_gate.py`; ham kayıt `runs/stage2/`. Bu dosya 25 Aralık'ta yazılan **müşteri gerçekleri** denetimini anlatır (`docs/denetim/kapi_genel_bosluk.md`).

## Tasarım
- YANLIŞ AYAR ve İKİ NEDEN için yeni gizli denetim `FACTS`; kol yalnız `VERDICT` görür. YAZILIM HATASI etkilenmez.
- Dünya `World.facts(refs)` ile gerçekleri bildirir: `{anahtar: değer bu gerçeğe uyuyor mu}`. Hüküm, çare veya "doğru değer şudur" listesi değildir.
- Kapı ölçülen farka bakar: çarenin değiştirdiği her ayarın kurulu değeri gerçekle **çelişmeli**, yeni değeri ona **uymalı**. Hem bütün çarede hem her ayar parçasında aranır; her parçada en az bir böyle düzeltme olmalı.
- Gerçeği bildirilmemiş ayar değişirse **ret**. İşlev hata verirse de ret.
- Yeni açılan nesnenin kurulu değeri yoktur: tek başına düzeltme sayılmaz, düzeltmeye eşlik edebilir.

## Dünya yazarı: gerçekleri nasıl bildirirsin
`World(..., facts=facts)`; `facts(refs)` bir sözlük döndürür. Örnekler: `src/worlds/limit_worlds.py` (`facts`), `src/worlds/index_date_adapter.py` (`_index_facts`, `_date_facts`).

| Anahtar | İşleve verilen | Örnek |
|---|---|---|
| `dump` anahtarı, ör. `user.settings.timezone`, `project[2].identifier` | alanın değeri | `lambda v: v == "WRF"` |
| `server.<ayar adı>`, ör. `server.service.timezone` | ayarın değeri (metin); kurulu değer `Case.server_settings` içinden gelir | aynı biçim |
| `....cards` (sütundaki kartlar) | **tek kart** numarası: bu kart buraya ait mi | `lambda card: card in refs["cards"]` |
| `....shown` (liste) | listenin **tamamı** | yinelenen görev yok |

1. Müşteri hakkında doğru olanı yaz ("New York'ta yaşıyor"), neyin yanlış olduğunu veya ne yapılacağını yazma. Gerçek, hükmü bilmeden de yazılabilmeli; eşli dünyalar **aynı** işlevi kullanmalı.
2. Değer listesi yerine anlamı ölç: saat dilimi yalnız bugün değil bütün yıl New York saatini göstermeli. Bogota bu yüzden uymaz, Toronto uyar.
3. Yalnız müşterinin sözünden, `customer_facts` bilgisinden veya kurulum verisinden çıkanı bildir. Bilmiyorsan **bildirme**; kapı o ayara dayanan kesin hükmü reddeder. Çare geçsin diye gerçek ekleme.
4. Kurulu değer gerçeğe zaten uyuyorsa yine bildir (sınır dünyalarındaki `limit` gibi).
5. Gerçekleri `complaint`, `customer_facts`, `probe` ayrıntısı veya hata metnine kopyalama. `World.facts` alanını yalnız `src/gate/` okur (testli).

**Gerçeğe bağlı olmayan ayar:** kural ret. Tarih dünyalarında sunucu saati böyledir: sunucunun ve öteki kullanıcıların nerede olduğu bilinmiyor.

**Yerleşim** (kart taşıma gibi `dump` alanı değiştirmeyen adım): kart, ancak oraya ait olmadığını söyleyen bir gerçek varsa bir sütundan çıkabilir; bir sütuna ancak böyle bir yerden çıktıysa girebilir. Değişen `.shown` listesi için gerçek zorunludur.

## Sınırlar
- Kartın **gittiği** sütunun doğruluğu sorulmaz (To-Do veya Done ikisi de geçer).
- Düzeltmeye eşlik eden yeni nesne gerçekle sınanmaz; yalnız `MINIMAL` sınar.
- Yanlış veya hükme göre yazılmış gerçek kapıyı yanıltır; ayrı denetçi okumalı.
- Rakip çareye `FACTS` uygulanmaz: telafi eden bir rakip `RIVAL_SUFFICIENT` ile doğru bir İKİ NEDEN'i düşürebilir (güvenli taraf).
- Eski kabul edilenlerden Panama saati artık ret (yazın New York'tan farklı).

## Durum (25 Aralık, 11.49): BİTMEDİ, denetlenmedi, commit yok
Kod yazıldı, `src/` içe aktarılıyor. ÇALIŞTIRILDI:
- Son kodla `tests/test_gate.py` + `tests/test_core.py`: 171 geçti (sahte uygulamanın üç durumu dahil).
- Son kodla gerçek kopyalar, `runs/stage2/matrix/20261225T084311Z_facts/` ve çıktısı `runs/stage2/matrix_facts_output.txt`: yalnız kabul beklenen öneriler, en az 20'si beklendiği gibi kabul (beş dünyanın doğru çareleri dahil). Süre dolunca elle durduruldu; çıktıda adı olmayanlar koşulmadı.
- **Bir önceki kodla:** `tests/test_gate_worlds.py` içindeki GMT/Honolulu benzetimi ve iki yeni gerçek testi geçti; `runs/stage2/matrix/20261225T083444Z_facts/` (çıktısı o klasörde) içinde Bogota ve zararlı çareler ret. O koşuda "Panama, then New York" yanlışlıkla ret oldu; yerine geçen adımlar düzeltildi, son kodla kabul.

Kalan:
1. `GATE_COPIES=2 .venv/bin/python scripts/verify_gate.py 3`: son kodla bütün matris. Ret denemeleri (Bogota dahil) son kodla gerçek kopyada **hiç** koşulmadı.
2. `GATE_COPIES=2 .venv/bin/python -m pytest -q tests/test_gate_worlds.py`. Dikkat: `test_failed_measurements_on_real_copies` kapıyı 4 kopyayla açar.
3. `test_reply.py`, `test_scorer*.py`, `test_toolbox.py`, `test_index_date_worlds.py`, `test_limit_worlds.py` bu değişiklikle koşulmadı veya yarıda kesildi.
4. Denetçinin saldırı betikleri, `runs/stage2/code_sha256.txt` yenilemesi, yeni dünyaların `facts` bildirimi, ayrı denetçi.

Not: matriste `FACTS` başka bir retle birlikte kalırsa `only` karşılaştırması onu saymaz (`scripts/verify_gate.py`, `judge`). Kabul beklenen denemelerde sayılır.
