# İkinci pilot: önce iz ve puan, sonra yerel kayıt

Amaç: bir hata gerçekten iz veya puanla bulunduysa bunu dürüstçe söyleyebilmek.

**Neyi kanıtlar, neyi kanıtlamaz:** Commit saati yalnız notun o saatte var olduğunu gösterir. Yerel kayıtların daha önce açılmadığını **göstermez**; bu, yöneticinin ve gözlemcinin beyanıdır ve böyle yazılır.

## Roller
- **Koşan:** pilotu başlatır, izleri doğrular, puanları gönderir. Bulgu yazamaz.
- **Gözlemci (zorunlu, ayrı kişi veya ayrı oturum):** yalnız platformu görür. Depoya, `runs/` ve `docs/` klasörüne, konsol çıktısına ve bu dosyadaki bilinenler listesine erişimi yoktur; birinci pilotun kayıtlarını okumamış olmalıdır. Platforma giremeyen bir ajan ise depo dışındaki boş bir klasörde yalnız platformdan indirilen `traces/` ve `read_back/` dosyalarını alır ve "API çıktısından okundu" yazar.
- **Yönetici:** gözlemcinin notu commit edilmeden yerel kaydı kimseye açtırmaz.
- Uygun gözlemci yoksa "izle bulundu" iddiası yapılmaz.

## Adımlar
1. **Koşudan önce commit et:** dondurulmuş ölçüler (`runs/stageB/pilot2/scores/definitions.json`, sürüm **v2**) ve aşağıdaki bilinenler listesi. Ölçüler, onları hesaplayan kod veya kullandığı puanlayıcı dosyaları değişirse betik durur. Betik başka bir `--out` ile yeniden `define` yapılmasını engellemez; bu yüzden yalnız bu dosya geçerlidir. Değişiklik gerekiyorsa sürüm artar ve nedeni yazılır.
2. **Koş.** Çıktı dosyaya gider; koşan yalnız çıkış koduna bakar. (Eski dünyalarda konsol hükmü yazar.)
3. **İzleri doğrula:** `runner traces`, çıktısı dosyaya.
4. **Puanları gönder:** `push_scores.py push BATCH --out PUANLAR > PUANLAR/push.log 2>&1`. Yalnız çıkış koduna bakılır; betik değerleri de yazar. Ardından `push_scores.py export BATCH --out PUANLAR` izleri saklar (bulut 14 gün sonra siler).
5. **Gözlemci bakar ve yazar.** Her bulgu: saat (UTC), iz kimliği, puan veya adım, ne görüldü, olası neden, varsa ekran görüntüsü. Notun başında: kim baktı, neye erişimi vardı, daha önce ne biliyordu. Hiçbir şey bulunmadıysa bu da yazılır.
6. **Not commit edilir** (`PUANLAR/platform_notlari.md`). Sonradan değiştirilmez; düzeltme altına eklenir.
7. **Ancak şimdi yerel kayıtlar açılır.** Her bulgu önce bilinenler listesiyle karşılaştırılır. Listedekiyle aynı nedene dayanan bulgu "yeniden görüldü" diye yazılır, "izle bulundu" diye **yazılmaz**. Sonra neden ham kayıtta doğrulanır. Belirsizse bilinen sayılır.
8. **Yeni bir hata düzeltilirse** ayrı commit; aynı dünya yeniden koşulur, yeni iz ve puan eklenir. Kötüleşme de yazılır. Tek tekrar rastlantı olabilir.
9. Yeni hata çıkmazsa bu kanıt iddia edilmez.

Puanlar bizim kodumuzundur: "Future AGI ölçtü" denmez. Yeni dünyalar kapanıştan (`closed.json`) önce puanlanmaz; betik reddeder.

## Bilinenler listesi (26 Aralık 2026, ikinci pilottan önce)
Hiçbiri "izle bulundu" sayılamaz; aynı nedenin başka bir dünyada görülmesi de sayılmaz. Hepsi yerel kayıt, test veya denetimle bulundu.

**Denetimler (Ü'nün kendi yazdığı belirti kontrolü)**
- B1. Yankı: denetim, eylemin kendi yazdığı alanı okur; "yok" yanıtı doğru açıklamayı çürütür (k4 case-qvte). Düzeltildi; düzeltmenin gerçek modelle etkisi bilinmiyor.
- B2. Şikâyeti değil, normal bir durumu tarif eden zayıf denetim (k4 case-qvte; k4 case-hzmo'da yalnız sınır = 2 ve sayı = 2). Uyarıya rağmen denetimin değiştirilmemesi de buna girer.
- B3. Belirtiyle ilgisiz bir etki zayıf denetimi kanıtlı saydırabilir. Başka adla okunan sunucu ayarında yankı tanınmaz. Kanıtlı ama yanlış denetimin çürüttüğü açıklamayı yankı açamaz.
- B3a. Yankı kuralı, alanı **göndermeyip** sunucuya sıfırlatan eylemi yankı saymaz (başka türde yazılmış değer, silme ve ekleme de böyle); doğru açıklama yine REFUTED olabilir.
- B3b. Zayıf denetim veya yankı yanlış açıklamaya SUPPORTED verebilir. SUPPORTED, denetimin belirtiyi izlediğini göstermez; pilotta kapı reddetti.
- B3c. Nadir kalıcı kilit: kanıtlı ama yanlış denetim çareyi çürüttüyse ve şikâyet yazılan alanın kendisiyse, o alanı okuyan denetim çareyi yeniden açamaz.
- B4. Yanlış tahmin yazılırsa doğru açıklama o denetimle çürür.
- B5. Dokunulmamış kopyada zaten "yok" diyen sorgu değişkeninin sonuçları, kardeşi "var" dediyse sayılır.
- B6. Vaka yalnız sayfanın GET çağrılarını gösterir; reddedilen yazma işlemi denenmeden belirti görülmeyebilir.

**Öneri ve istek biçimi**
- B7. Eksik, fazla veya yanlış yere yazılmış alan yüzünden geri çevrilen deney isteği; kullanılmış kimliğin başka içerikle yeniden yazılması; var olmayan yola koşul.
- B8. Biçimi bozuk öneri, sonra düzeltme (k3b case-wkdu: `statement` eksik).
- B9. Dolu ama eksik gövde: yazılmayan alan sıfırlanır, kapı `DATA` ile reddeder (k3b case-wkdu). `required` kipinde boş gövde (aşama 4).
- B10. K4'te açıklama ve denetim kimlikten doldurulur, k3b hepsini yazar.

**Hüküm ve kapı**
- B11. Belirtiyi yalnız gizleyen çarenin önerilip reddedilmesi (k4 case-qvte: sınırı 0 yapmak).
- B12. İlk önerinin eksik neden, geçersiz rakip veya denenmemiş açıklama yüzünden reddi (k4 case-wkdu, case-rbyo, case-hzmo); yanlış veya eksik neden (k3b case-hzmo, case-wkdu).
- B13. Yeterli kanıt varken veya bütçe bitmeden KANITLANMADI demek (k4 case-qvte).
- B14. `VERDICT` reddi, çarenin işlediğini ama hükmün yanlış olduğunu dolaylı olarak söyler. Ayrı ayrı başarılı iki çağrı gerektiren tek neden yanlış İKİ NEDEN verebilir.

**Altyapı ve puanlar**
- B15. Gemini 503 ve yinelenen istek; iz sunucusuna ulaşılamaması, DNS; tek kontrolde doğrulanmayan iz.
- B16. `own_check_notices_fix` yanlış hedefe uygulanan çareyi de çare sayar; "no" elle incelenmelidir. `evidence_complete` ilk sürümde istek yerine çağrı sayıyordu.
- B17. Çok jeton ve istek harcanması (birinci pilotta Ü koşu başına yaklaşık 262.000 jeton).
- B18. İzde çıkış jetonu yalnız görünür jetondur, düşünme ayrı özniteliktedir (`docs/arastirma/futureagi_yerel.md` satır 43, 23 Aralık). Bu madde listeye ikinci pilottan **sonra** eklendi (26 Aralık, denetim K14); neden pilottan önce yazılıydı.

**Genel:** koşudan önceki commit'te `docs/denetim/`, `docs/devir/`, `docs/analiz_k4.md`, `docs/TASARIM.md` veya `runs/stageB/pilot1/NOTES.md` içinde yazılı olan her hata ve sınır da bilinendir; bu liste onların özetidir.
