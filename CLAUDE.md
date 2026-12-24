# RootProof (eski çalışma adı: Eksik Şart): çalışma kuralları

Yeni oturum önce `docs/DURUM.md` dosyasını okur ve oradan devam eder. Tam talimat `docs/PLAN.md` içindedir.

**İstisna: K1 kolunu yazan ajan `docs/` klasörünü okumaz.** Görevinde de cevaplar geçmez. Bu dosyaya ve `.claude/agents/` altına test dünyası ayrıntısı, issue numarası, neden veya çare yazılmaz.

## Yönetim
- Ana oturum yöneticidir: kod yazmaz; uzun dosya, günlük veya web sayfası okumaz.
- Araştırma, kod, koşu ve denetim Opus 5.6 medium alt ajanlara verilir: `yapici` ve `denetci`. Bu projede genel çok modelli yönlendirme yerine bu kural geçerlidir.
- Bağımsız işler paralel verilir. Aynı dosya iki ajana aynı anda verilmez.
- Alt ajan ayrıntıyı dosyaya yazar, en fazla 150 kelime döner.
- Her aşamayı, onu yapmamış ayrı bir denetçi kontrol eder. KALDI derse iş düzeltilir ve yeniden denetlenir.
- `docs/DURUM.md` her aşamada güncellenir.

## Değişmez kurallar
- Sonuç uydurma. Her iddiayı etiketle: ÇALIŞTIRILDI / OKUNDU / TAHMİN.
- Her sayı `runs/` altındaki ham kayda bağlanır. Başarısız koşular saklanır ve raporlanır.
- API'de doğrulananı tarayıcıda doğrulanmış gibi sunma.
- Hükmü model değil kod kapısı verir. Sonuca göre eşik değiştirilmez.
- Ürün ajanının istemine ve araç çıktılarına cevap, issue numarası veya `docs/` içeriği sızmaz.
- Yalnız 127.0.0.1, sentetik veri, geçici klasör.
- Ücretli API, kart veya ücretli yedek yok. Kota dolarsa dur ve bildir.
- macOS bir dosyayı engellerse güvenlik ayarını değiştirme; kullanıcıya sor.
- En sade çözümü seç.

## Sırlar
- Anahtarlar yalnız `.env` içindedir. Yazdırma, günlüğe koyma, commit etme.
- `.env` dosyasını kullanıcı doldurur; örnek `.env.example` dosyasıdır.

## İletişim ve git
- Kullanıcıyla kısa ve sade Türkçe konuş. Kod ve README İngilizce.
- Yerel commit serbest. GitHub'a gönderme, yayımlama, kayıt ve mesaj için önce kullanıcıya sor.
- Yalnız şu durumlarda sor: anahtar/hesap gerekirse, ücret çıkacaksa, güvenlik ayarı değişecekse, dışarı bir şey gidecekse, plan değişecekse. Beklerken bağımsız işlere devam et.
