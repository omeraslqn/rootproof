# Aşama 1 son denetimi: GEÇTİ

**Güncel karar (23.12.2026, üçüncü oturum): GEÇTİ.** Engelleyen sorun düzeltildi ve yeniden denetlendi. Aşağıdaki "İkinci oturum" bölümü düzeltmeden önceki KALDI kararının kaydıdır.

## Üçüncü oturum: proje sırası düzeltmesi
Kayıtlar `runs/audit_stage1/final/`. En çok 3 kopya aynı anda.

| Denetim | Sonuç |
|---|---|
| Kendi betiğim `order_fix.py`: beş dünya, saklanan her proje, eksik ve tam gövde, 2.3.0 ve 2.4.0 (`order_*.json`) | 56/56 beklenen gibi. Sıra 18 denemede değişti, 18'i de hem içerik hem `undeclared_changes` ile yakalandı. Tam gövde sırayı hiç değiştirmedi, alarm vermedi |
| Engelleyen örneğin kendisi (`partial.json`; düzeltmeden önce `partial_1.json`) | Artık `project[1].before[2]` bildiriliyor |
| Doğru çareler ve 2.4.0, boş ve dolu veri (`alarm_*.json`) | 32 hücrede alarm 0 |
| Yapanın kaydı `20261223T061700Z` | Eksik gövde beş dünyada yakalanmış, diğer hücrelerde alarm 0; belgeyle uyuşuyor |
| Belgeler | Abonelik, tepki, avatar, paylaşım, ekip, görev sırası sınır olarak iki dünya belgesinde yazılı |

`compare.py` içindeki abonelik gerekçesi hâlâ yanlış; dosyanın sahibine iletildiği bildirildi, engellemiyor.

### Açık kalan: bir kez görülen HTTP 500
- Üç test dosyasının birlikte ilk koşusunda 44 geçti, 2 hata verdi (`pytest_3.txt`). İki hata aynı kurulumdan: Dünya 4'te `goal` görev eklerken sunucu bir kez HTTP 500 döndürdü. Test ham istekleri ve sunucu günlüğünü saklamadığı için **neden bulunamadı**. O sırada makinede başka koşu olup olmadığı bilinmiyor.
- Tekrarlanmadı: proje sırası ve Dünya 3-5 testleri 3 kez daha 22/22 (`pytest_4_*.txt`), 200 kurulum (`flake.json`), Dünya 4-5'te 200 ölçüm (`flake2.json`), hepsinde 0 hata.
- Dünya 3-5'te sessiz değil: `_measure` 4xx dışındaki hatayı yükseltiyor. **Dünya 1 ve 2'de sessiz:** `limit_worlds.probe`, araya konan tek bir 500'ü hata saymıyor, "belirti yok" sonucuna çeviriyor (`swallow.py`, `swallow.txt`). Aşama 1 sayılarını etkilemiyor: kabul edilen ham kayıtlarda 5xx yanıt yok. Bu yüzden Aşama 1'i engellemiyor; ama kapı bu ölçüme güvenmeden önce düzeltilmeli.
- Kapı ve koşucu bunu altyapı hatası saymalı, reddetme veya "belirti var" saymamalı ve sunucu günlüğünü saklamalı. Aşama 2 denetiminde bakılmalı.

---

# İkinci oturum (düzeltmeden önce): KALDI

Tarih: 23.12.2026 (iki oturum). Denetçi hiçbir şeyi düzeltmedi, commit yapmadı.
Kayıtlar: `runs/audit_stage1/final/`. Her şey API ve veritabanı düzeyinde; tarayıcıda deneme yok.

**Beş dünyanın ölçümleri doğru çıktı. Engelleyen tek sorun veri karşılaştırmasında:** Dünya 3'ün doğal çaresi kullanıcının proje sırasını sessizce bozabiliyor ve karşılaştırma bunu görmüyor.

## Engelleyen
**Proje sırası (`project.position` yok sayılıyor).** ÇALIŞTIRILDI: `partial.py`, sonuç `partial.json`, ilk koşu `partial_1.json`.
- Dünya 3, kurulduğu gibi. Çare eksik gövdeyle yazıldı: `POST /projects/2 {"title": "Warehouse refit", "identifier": "WRF"}`. Yanıt 200.
- Sunucu gövdede olmayan `position` alanını sıfırladı: 65536 -> 1431655765.
- Proje listesi değişti: Inbox, Warehouse refit, Client onboarding -> **Warehouse refit, Inbox, Client onboarding**.
- `dump` farkı yalnız `project[2].identifier`; içerik değişikliği 0, `undeclared_changes` 0. 2.4.0 ile birlikte belirti yok, amaç, kural ve sağlıklı örnek geçiyor. Yani veri denetimi bunu temiz sayar.
- Aynı çare nesnenin tamamıyla yazılınca sıra bozulmuyor.
- Neden olası: API notları kola "bıraktığın alanlar sıfırlanabilir" diyor ve projede yalnız `title, identifier` alanlarını sayıyor. `Remedy` da adı geçmeden değişen ayarın reddedileceğini söylüyor; bu durumda söz tutulmuyor.
- Gerekli: proje sırası karşılaştırılmalı. Ham sayı yerine sıra kullanılmalı, çünkü sunucu diğer projelerin sayılarını da yeniden yazdı. Eksik gövdeli çare için test eklenmeli.

## Bilinen sınırlar (engellemiyor)
Hepsinin veritabanını gerçekten değiştirdiği doğrulandı (`effect_*.json`), yalnız görev aboneliği açma hariç (aşağıda).

| Değişiklik | Neden engellemiyor |
|---|---|
| Abonelik kaldırma | Yalnız kendi API çağrısıyla olur; API notlarında yok. Denenen çare türlerinden hiçbiri dokunmadı |
| Tepki, avatar türü, paylaşım bağlantısı, ekip | Aynı; denemelerim yeni kayıt ekledi veya ayrı ayarı değiştirdi. Görev silinirse kayıp zaten görülüyor |
| Görev sırası (Dünya 1, 2'de hiçbir görünümde fark edilmiyor) | Yalnız `/tasks/{t}/position` ile değişti; bu çağrı yakınmayla ilgisiz. Dünya 3-5'te `.shown`/`.cards` farkı çıkıyor ama `undeclared_changes` bu anahtarları atlıyor |

- `*.subscription` için yazılan "veri değil" gerekçesi yanlış: abonelik `subscriptions` tablosunda duran kullanıcı kaydıdır. Belgeye sınır olarak yazılmalı; tepki ve avatar da.
- İlk oturumun düzeltmeleri: "görünümün varsayılan sütunu" kaçmıyor, o deneme etkisizdi; değer gerçekten değişince beş dünyada da fark edildi. "Proje arşivden çıkarma" da etkisizdi; varsayılan olmayan projeyi arşivlemek fark edildi. Görev aboneliği açma proje aboneliği yüzünden 412 aldı, etkisi ölçülmedi.

## Denetlenenler
**1. Testler.** 35/35 geçti (dün `pytest.txt`, bugün `pytest_2.txt`). Bugün denetim sırasında `src/core/compare.py` ve `types.py` başka ajanca değişti; `src/worlds` değişmedi. Engelleyen sorun yeni `compare.py` ile de tekrarlandı.

**2. Önceki denetimlerin düzeltmeleri.** Hepsi yapılmış (OKUNDU).

**3. Ham kayıtlar** (`records.py`, `records.txt`).
- `20261222T220652Z`: 198 hücre, hata 0. Özet, ham `result` satırlarıyla aynı. Dünya 3'te satır ve çıplak numaralar, Dünya 4 ve 5'te liste ve belirti ham HTTP yanıtından yeniden hesaplandı: 0 fark. Her hücre 3/3 aynı, belge tablolarıyla uyuşuyor.
- `20261222T220522Z`: 93 deneme, hata 0, taşıma yanıtları özetle 93/93 aynı, belge tablolarıyla uyuşuyor. Alan bozma 66/66, boş alarm 0.
- Eski koşular: 81 denemenin 18'i hatalı, belgede yazılı. Gizlenmiş başarısız koşu görülmedi.

**4. Dünya 3, sabit ve gerçek saat** (`clock_*.json`, kendi istemcim, 11 hücre, 1'er kez). İki saatte bütün hücreler aynı ve belgeyle uyumlu.

**5. Tekrar.** İki saatte de: konum 1000 yolunda 35., konum 0 yolunda 36. yeni görevde döndü; tanımlayıcı + 2.4.0'da 60 görevde dönmedi. İddia doğru.

**6. Yanlış alarm** (`alarm_*.json`). Doğru çareler ve 2.4.0, hem kurulduğu gibi hem alanlar doluyken: 32 hücrenin hiçbirinde içerik veya adı geçmeyen değişiklik alarmı yok. Sürüm içeren hücrelerde `undeclared_changes` tasarım gereği uygulanmadı. Dört doğru çare yolu dolu veride de belirtiyi kaldırdı.

**7. Eksik gövdeli çağrılar** (`effect_*.json`, dolu veri). Görünüm, sütun, görev ve filtre: kaybolan alanlar fark edildi. Proje: renk ve favori fark edildi, sıra edilmedi. Kurulumda renk ve favori boş olduğu için asıl dünyada hiçbir uyarı kalmıyor.

**8. Sızıntı, yan yana** (`visible_*.json`, `leakdiff.txt`).
- Dünya 1 ve 2: şikâyet, müşteri bilgisi, sürümler, ayar ve saat aynı. Fark: `case_id`, açık sayfa adresi, projeler ve görevler. Açık sayfada iki tarafta da Doing 0 kart, sınır 2.
- Dünya 4 ve 5: fark `case_id`, sunucu saat dilimi, profil saat dilimi (açık sayfa adresinde de) ve tarihlerin yazılışı. Listelenen görevler aynı.
- Bunlar olayın kendi kanıtıdır, cevap değildir. `find_leaks` beş dünyada boş döndü; issue numarası veya hüküm sözcüğü yok.
- **Doğrulanamadı:** `Case.state` metnini üreten kod henüz yok. Kolun göreceği son metin Aşama 2-3'te ayrıca denetlenmeli.

## Küçük notlar
- `dunya_3_5.md` gerçek saati "yaklaşık 21:56 UTC" yazıyor; son koşuda 22:09-22:10. Eski koşudan kalmış.

Denetimin başlattığı süreç kalmadı. Çalışan Vikunja örnekleri başka ajanın kapı koşusuna ait; dokunulmadı.
