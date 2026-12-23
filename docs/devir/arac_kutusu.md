# Devir: araç kutusu, koşucu, puanlayıcı

23 Aralık 2026. Kod `src/toolbox/`, `src/runner/`, `src/scorer/` içinde; kullanım o dosyaların başındaki açıklamalarda. Commit edilmedi. Üçüncü denetim GEÇTİ (koordinatör bildirdi); aşağıdaki birleştirme değişiklikleri ondan sonra yapıldı, denetlenmedi. Yanıt artık yalnız sabit cümleler, ölçülen değişiklikler ve kurulumdaki adlardan oluşur (`src/runner/reply.py`). 429 da başarısız ölçüm sayılır; 200 ve `null` gövde gözlem sayılmaya devam eder, çünkü ayrım denenmedi.

Birleştirme:
- Kol testleri artık depodan koşar: `tests/arm_support/`. Case dosyası eksikse test kalır. Dosyalar gerçek araç kutusundan yeniden yazıldı; eskilerden farkı yalnız `created`/`updated` damgalarında bir saniyeydi. `test_toolbox` her koşuda gerçekle karşılaştırır.
- Bozuk veya geç gelen her öneri, okunabilen hükmüyle (`claimed_verdict`) kaydedilir; puanlayıcı yanlış olanları ayrı satırda sayar.
- Koşu başına en çok 100 okuma (`MAX_READS`); sonrası modele araç hatası döner. Betikli modelle, her yanıtta 40 okumaya kadar istek sınırın altında kaldı; hatayı dinlemeyip her yanıtta 60 okuma isteyen model yine sınırı aşar.
- Yerelde 429 beklenmez: hız sınırı varsayılan kapalı, kollar bu ayarı değiştiremez, iki sürümde 1500'er yazmada görülmedi.

ÇALIŞTIRILDI:
- Testler: `runs/stage3/tests/suite_{a4,b,c}_20261223T073412Z.txt` (bütün takım, üç parça; `suite_a`, `a2`, `a3` test hatası yüzünden kalan eski denemeler). `test_reply` ve bir koşucu testi gerçek kapıyı kullanır; öteki koşucu testlerinde kapı sahte, hepsinde model sahte.
- Betikli deneme kolu (beş dünya) ve iki sahte çare x 3, o anki kodla: `runs/stage3/check_20261223T065643Z/`. Kolun hükümleri sonuç değildir. Kod o günden beri değişti; puanlayıcı bu sahte çareleri eksik sayar, dondurulan kodla yeniden koşulmalı.
- Eski, artık kullanılmayan denemeler: `runs/stage3/dummy/`, `runs/stage3/fakes_check/`, `runs/stage3/check_20261223T063956Z/`.
- Kota sayacı: `runs/stage3/quota/`, ilk gün payı 14.

DENENMEDİ: gerçek Gemini çağrısı, araç şemalarının Gemini'de kabulü, Future AGI sunucusunda iz doğrulama.
