# Devir: araç kutusu, koşucu, puanlayıcı (aşama 3 ortak parçalar)

23 Aralık 2026, 01.20 TSİ. Durum: **KOD YAZILMADI.** Yalnız okuma ve tasarım yapıldı. `src/toolbox/`, `src/runner/`, `src/scorer/`, üç test dosyası ve `runs/stage3/` henüz yok. Sızıntı testi koşulmadı, deney süresi ölçülmedi, model çağrılmadı.

## Gerçekten çalıştırılan
- Tek bir geçici deneme: boş Vikunja 2.3.0 açıldı, `GET /info` okundu; ardından betik kendi hatasıyla (3 harften kısa kullanıcı adı, HTTP 412) durdu. Ham kayıt `runs/` altında YOK; kanıt sayılmaz.
- `/info` gövdesi `frontend_url` içinde yerel portu taşıyor; `core.visible_response` bunu maskeliyor (OKUNDU).
- Geçersiz sunucu ayarında (ör. olmayan saat dilimi) sunucunun açılıp açılmadığı ÖLÇÜLMEDİ.

## Kota mesajı (yöneticiden, hiçbiri kodlanmadı)
Kaynak: kullanıcının AI Studio ekran görüntüsü, 23 Aralık 2026. `gemini-3.5-flash-lite` ücretsiz: 15 istek/dk, 250K token/dk, 500 istek/gün; gün 11.00 TSİ'de sıfırlanıyor. O an 14/500 görünüyordu, bizim kaydımızda 6 çağrı vardı; sayacımız eksik sayabilir.
1. Anahtarı paylaşan bütün süreçlerde en çok 12 istek/dk ve 200K token/dk.
2. Kota günü başına (11.00-11.00 TSİ) kalıcı sayaç; başarısız ve tekrarlanan çağrılar dahil; ayarlanabilir başlangıç payı; 480'in altında bitmeyebilecek koşu başlatılmaz.
3. K4 koşusunda en çok 25, K2/K3'te 1 LLM çağrısı; tavan her koşuya yazılır, dolunca KANITLANMADI.
4. En kötü durumdaki istek sayısını yazan deneme (dry-run) komutu.

Not: 14'lük pay 22 Aralık 11.00 - 23 Aralık 11.00 gününe aittir; 11.00'den sonra konsoldan yeniden okunmalı.

## Düşünülen çözüm (öneri, denenmedi)
**Araç kutusu**
- `SeededLab` (`core.world.Lab`): dünyayı `clock_start - 3600` ile kurar, durdurur, görüntü alır; her kopya `clock_start` ile açılır, giriş yapılır. Sürüm değişimi kopyada durdur, `version` değiştir, başlat, yeniden giriş.
- `read_state` de her seferinde taze kopyada.
- Deney isteği hatalı olsa da 1 birim harcar; yalnız ortam arızası iade edilir. Tahmin, kopya başlamadan yazılır. Eylem 2xx dönmezse dur, `observe(..., None)`.
- Tipli çağrıda `BudgetExceeded` yükselir (`core` sözleşmesi); JSON arayüzü aynı durumu veri olarak döndürür.
- Boşluk, ASCII dışı karakter veya `#` içeren yol, hata verisiyle reddedilir; `#` sonrası yoksa sessizce atılır.
- `Case.server_settings` beş dünyada aynı adlar. Durum dökümü TASARIM bölüm 4 tarifiyle.

**Koşucu**
- Kol arayüzü: `src/arms/<ad>.py` içinde `PROMPTS` ve `run(case, tools, llm) -> None`; sonuç `tools.propose_verdict` ile oluşur, K1'de `llm` None.
- Kota için `LLMClient` alt sınıfı `_post`'u sarar; her HTTP denemesi kilitli ortak dosyada sayılır. Aynı dosya koşu başına rezervasyon tutar. En kötü durum 15 x 25 + 30 = 405.
- Kapıya verilen `Lab` sarılır; kapı kopyaları `gate.jsonl`'a yazılır.
- Kotayla yarım kalan koşu yeni klasörde bir kez tekrarlanır (TASARIM bölüm 9); aynı grupta istem veya kol dosyası özeti değişirse devam edilmez.

**Puanlayıcı**
- Yalnız o `truth.json` okur; beklenen çare türünü de tutar. Eksik koşu "eksik" yazılır. Yanlış iddialar tekrar edilen koşular dahil sayılır.
- İki sahte çareyi kapıya 3'er kez veren komut da burada olmalı; doğru cevaba bağlı olduğu için koşucuya konmaz.

## Açık noktalar
- `src/gate/` bu yazılırken yoktu; testler açıkça adlandırılmış sahte kapı kullanacak.
- TASARIM bölüm 1 `src/toolbox.py`, `src/run.py`, `src/scoring/` diyor; görev `src/toolbox/`, `src/runner/`, `src/scorer/` istiyor.

## Sıradaki adım
1. Geçersiz sunucu ayarını ve `Case` dökümünü gerçek kopyada dene, kaydı `runs/stage3/` altına yaz.
2. `src/toolbox/` ve `tests/test_toolbox.py` (beş dünyada sızıntı testi dahil).
3. Sonra koşucu ve kota, en son puanlayıcı.
