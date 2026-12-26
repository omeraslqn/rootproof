# İkinci pilot: önce iz ve puan, sonra yerel kayıt

Amaç: bir hata gerçekten iz veya puanla bulunduysa bunu kanıtlayabilmek. Birinci pilottaki case-qvte hatası bu kapsamda değildir; yerel kayıttan bulundu.

1. **Ölçüleri dondur.** Kod donduktan sonra, koşudan önce:
   `.venv/bin/python scripts/push_scores.py define BATCH --out PUANLAR`. `definitions.json` commit edilir. Ölçü veya onu hesaplayan kod sonra değişirse betik durur.
2. **Koş.** Konsol, günlük ve `runs/` açılmaz. Çıktı dosyaya yönlendirilir; yalnız çıkış koduna bakılır. (Eski dünyalarda konsol hükmü yazar.)
3. **İzleri doğrula:** `runner traces`, çıktısı dosyaya.
4. **Puanları gönder:** `push_scores.py push BATCH --out PUANLAR > PUANLAR/push.log 2>&1`. Betik puanları ekrana da yazar; bu yüzden çıktı açılmaz, yalnız çıkış koduna bakılır.
5. **Önce platforma bak.** Beş puana ve "no" olan izlerin adımlarına bakılır. Her gözlem hemen `PUANLAR/platform_notlari.md` dosyasına yazılır: saat (UTC), iz kimliği, puan veya adım, ne görüldü, olası neden, ekran görüntüsü. Ajan arayüzü göremiyorsa izi API'den okur ve "API'den okundu" yazar.
6. **Notu commit et.** Commit saati, yerel kayıtların notlardan sonra açıldığını gösterir.
7. **Ancak şimdi yerel kayıtları aç**, nedeni doğrula. Neden yanlış çıkarsa not silinmez, altına düzeltme yazılır.
8. **Düzelt** (ayrı commit), aynı dünyayı yeniden koş, yeni izi ve puanı ekle. Kötüleşme de yazılır. Tek tekrar rastlantı olabilir.
9. **İzleri JSON olarak sakla:** `push_scores.py export BATCH --out PUANLAR`. Bulut izleri 14 gün sonra siler.

- Yeni bir hata çıkmazsa bu kanıt iddia edilmez.
- Puanlar bizim kodumuzundur: "Future AGI ölçtü" denmez.
- Yeni dünyalar kapanıştan (`closed.json`) önce puanlanmaz; betik reddeder.
- Bakan kişi koşuyu yapan ajandan ayrı olmalı; çünkü koşan ajan sonucu istemeden görebilir.
