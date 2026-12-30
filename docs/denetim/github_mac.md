# Denetim: GitHub'da deneme yolu ve kurulum betiği (30 Aralık 2026)

Kapsam: `910f9a7` üzerine commit edilmemiş `.github/workflows/try-on-mac.yml`, `scripts/setup_judge.sh`, `tests/test_setup_judge.py`, `alk_env/README.md`. Hiçbir şey düzeltilmedi; commit, gönderim, model çağrısı yok, `.env` açılmadı. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Çıktılar: `runs/audit_alk/github/`.

## Karar: KALDI (iki küçük düzeltme)

Güvenlik, ücret ve iş akışının mantığı sağlam. İş akışı GitHub'da çalıştırılmadı; adımının içindeki program yeni bir klonda, bu Mac'te çalıştırıldı.

### G1. `scripts/setup_judge.sh`: yarıda kesilen uv açılımı kalıcı bozuk kalıyor
`uv` bulunmayan bir bilgisayarda arşiv açılırken betik kesilirse yarım dosya çalıştırılabilir sayılıyor. Sonraki her deneme aynı bozuk dosyayı kullanıyor ve suçu bağlantıya atıyor (ÇALIŞTIRILDI: yarım dosya elle konuldu). "İki kez çalıştırmak güvenli" sözü bu durumda doğru değil. Aralık çok kısa, ama düzeltme tek yerde.
- Eski:
```sh
    tar -xzf "$archive" -C "build/uv-$version" || stop "$archive could not be unpacked."
```
- Yeni:
```sh
    rm -rf "build/uv-$version/new" && mkdir "build/uv-$version/new" &&
      tar -xzf "$archive" -C "build/uv-$version/new" &&
      mv "build/uv-$version/new/$name" "build/uv-$version/$name" || # whole, or not there at all
      stop "$archive could not be unpacked. Delete build/uv-$version and run this again."
```

Yeni parça ayrı denendi: önceki yarım açılımı temizliyor, bozuk arşivde duruyor (ÇALIŞTIRILDI).

### G2. `runs/stageB/tests/full_run.sh`: yeni test hiçbir parçada yok
Betik bu hâliyle baştan durur (dosya listesi karşılaştırması, OKUNDU). Test kopya açmıyor, ağ istemiyor; yeri **c** parçası. O parçanın yalıtımında 5 test geçti (ÇALIŞTIRILDI).
- Eski: `push_scores recount scorer scorer_protocol)`
- Yeni: `push_scores recount scorer scorer_protocol setup_judge)`

## 1. Güvenlik
| Kontrol | Sonuç |
|---|---|
| Girdi enjeksiyonu | Girdiler yalnız ortam değişkeni. İçinde HTML, tablo ayracı ve kabuk komutu olan dosya adı denendi: komut çalışmadı, özet bozulmadı (ÇALIŞTIRILDI, `sum_weird.md`) |
| Yetki | yalnız içerik okuma; anahtar kullanılmıyor; checkout yetkiyi diske bırakmıyor |
| Eylemlerin commit'leri | `actions/checkout` v7.0.1 ve `actions/upload-artifact` v7.0.2 etiketleriyle aynı; resmî depolardan soruldu (ÇALIŞTIRILDI) |
| Başlatanlar | elle başlatma ve iki dosyayı değiştiren gönderim. Pull request hiçbir şey başlatmaz |
| Ziyaretçinin programı | asıl depoda elle başlatmak yazma yetkisi ister; yetkisiz biri yalnız kendi fork'unda çalıştırır (OKUNDU) |
| Kayıt paketi | yalnız o koşunun `dev/` ve tuzak kayıtları. Yeni klondaki kayıtlarda ev yolu veya kullanıcı adı yok (ÇALIŞTIRILDI) |

Ziyaretçinin ajanı yalıtılmış değil; README bunu söylüyor. Depo herkese açık olduğundan ajanın iletileri ve hata çıktısı da herkese açık olur (öneri 1).

## 2. Ücret
- `macos-15`: standart, arm64, 3 çekirdek, 7 GB (OKUNDU, GitHub belgesi). Standart makineler herkese açık depolarda ücretsiz; büyük makineler ücretli. İş akışı büyük makine kullanmıyor.
- Süreler: iş 330, kurulum 30, koşu 290 dakika. Üç tam tur (270) ve örnekler sığıyor.

## 3. Doğruluk (yeni klonda ÇALIŞTIRILDI)
| Durum | Çıkış | Özet |
|---|---|---|
| Ajan girilmemiş (gönderimdeki gibi, iki girdi de boş) | 0 | iki tuzak ve üç örnek beklendiği gibi |
| Pes eden ajan | 0 | "geçti: hayır", üç neden |
| Hemen çöken ajan | 0 | üç görevde neden yazıyor |
| Dosya yok veya klasör | 0 | açıkça söylüyor |
| Ortamı öldüren ajan | 0 | koşunun bitmediğini söylüyor |
| Bizim beklentimiz tutmadı (sonuç bilerek ters yazıldı) | 1 | satır "no" |

- Kurulum hatası da kırmızı yapar: betik 1 ile çıkıyor.
- **İlk gönderim başlatır mı:** evet (OKUNDU). İki dosya da değişenler arasında olacak. Belgedeki sınır 3.000 dosya; 28 Aralık'tan beri yaklaşık 255 dosya değişti ve `.github` listenin başında. Depoda Actions'ın açık olduğu doğrulanmadı.

## 4. Kurulum betiği
- Vikunja'yı README'deki betik indiriyor, özetler aynı. Python paketleri README'nin aynı iki listesinden. uv 0.13.10 özeti yayındaki özet dosyasıyla aynı (ÇALIŞTIRILDI).
- Yeni klon, var olan önbelleklerle: 4 saniyede kesildi, yeniden çalıştı; Vikunja açılırken zorla öldürüldü, yeniden çalıştı; ardından bir kez daha, hep 0. İki sürüm ve sabit saat denendi. Klon 2,7 GB oldu.
- `sudo` yok. Eksik araç, yanlış arşiv, kesik bağlantı, bozuk `.venv` için iletiler doğru yolu gösteriyor. Kusur: G1.
- Doğrulanmadı: uv'nin gerçekten indirilmesi, boş ev klasörü ve ilk kurulumun süresi (yapanın sözü). Başka bir Mac denenmedi.

## 5. README
- Kısa yol çalışıyor: kurulum, `good`, dış ajan (ÇALIŞTIRILDI).
- GitHub yolunun henüz çalıştırılmadığını söylüyor. İlk gerçek koşudan sonra bu cümle değişmeli.
- `RULES.md` 6. bölüm: gösterimlerin sayılan koşu olmadığı hem README'de hem özette. Yasak söz yok.

## 6. Donmuş dosyalar
On dosyanın ve `src` özetinin hepsi `frozen.sha256` ile aynı (ÇALIŞTIRILDI).

## 7. Özetsiz ölen test koşusu: neden bulundu
Kodun hatası değil. Aynı bilgisayardaki başka bir ajan, kendi testlerini durdurmak için komut satırında `rootdir alk_env` geçen **bütün** süreçleri öldürdü. Komut 17.34.23'te verildi; ölen koşunun son satırı 17.34.06'da, dördüncü gerçek kopya testinden sonra yazılmıştı (OKUNDU, oturum kayıtları ve dosya zamanı). 17.45.04'te aynı komut bir kez daha kullanıldı. Öneri: ajanlar süreçleri adla değil, kendi numarasıyla durdursun.

`alk_env` testleri üç paralel parçada iki kez: 122 + 38 + 12 = 172, ikisinde de hepsi geçti, özetsiz ölen yok (ÇALIŞTIRILDI).

## Öneriler (engellemez)
1. `alk_env/README.md`, "The records can be downloaded for 5 days." yerine: `Anyone signed in to GitHub can download the records for 5 days: your agent's messages and what it prints to stderr are in them.`
2. `scripts/get_vikunja.sh`: indirme başarısız olursa dosyanın yanlış olduğunu söylüyor, oysa dosya yok. Bu denetimin dışında, eski dosya.

**Sızıntı testleri:** 19 geçti, bu dosya yerindeyken (ÇALIŞTIRILDI).

KALDI (G1, G2).
