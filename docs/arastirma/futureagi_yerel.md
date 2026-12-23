# Yerel Future AGI (Standalone) kurulumu

23 Aralık 2026. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Ham kayıt: `runs/stage0/futureagi_local/`.

## Durum: KURULDU, ilk iz bekleniyor

Yerel Future AGI v1.68.1 çalışıyor. ÇALIŞTIRILDI, 23 Aralık 2026 09.12-09.27 (2 saat sınırı içinde; `install_start.txt`, `install.txt`, çıkış 0). Hesap açılmadı, anahtar üretilmedi, **henüz gerçek iz gönderilmedi**.

| Ölçüm | Sonuç | Kayıt |
|---|---|---|
| Docker | 29.10.2, Compose v5.8.1, 7.934 MB, 10 CPU, arm64 | `install.txt` |
| Mimari | üç imaj da linux/arm64, içeride `aarch64`; emülasyon yok | `images_local.txt`, `measure.txt` |
| Bellek | uygulama 1,63 GiB, ClickHouse 226 MiB, Postgres 83 MiB; açılıştan 3 dakika sonra tek ölçüm | `measure.txt` |
| Disk | imajlar 4,08 GB, birimler 137 MB | `measure.txt` |
| Portlar | 3000, 8000, 8090, 4317, 4318, 9005 yalnız 127.0.0.1; ağ adresinden bağlantı reddedildi | `ports_after.txt` |
| Uçlar, anahtarsız | arayüz 200, sağlık 200, iz okuma 401, iz gönderme 401 | `endpoints_no_keys.txt` |

İlk deneme 3 dakika takıldı ve elle durduruldu (`install_attempt1_hung.txt`): Docker, uygulama klasöründen değil bağlı `Docker.dmg` imajından çalışıyor ve `docker-scout` eklentisi oradan yüklenirken `docker info` dönmüyor. Çözüm: `vendor/fagi-env.sh` yalnız Compose eklentisini yükler ve kabuktaki anahtarları konteynerlere geçirmez. Kullanıcının Docker ayarı değişmedi. `Docker.dmg` çıkarılırsa Docker durabilir; Docker'ı kapatıp Applications klasöründen açmak gerekir.

## Kullanıcının adımları

Düğme adları arayüz kaynağından okundu; yalnız ilk ekran tarayıcıda görüldü.

1. http://localhost:3000 aç, **Test flight** seç, **Continue**. Denetim bitince yine **Continue**.
2. Ad, e-posta, parola ile **Create account**. Kişisel e-posta kabul edilir; hesap yalnız bu makinede.
3. Sol menüde **Keys**, **Add API Key**, bir ad yaz, **Next**. İki anahtarı da kopyala düğmeleriyle al; yalnız burada görünürler. **Done**.
4. `/Users/user/devpost/.env` içine (GEMINI satırı kalsın; aynı adlı satır varsa onu değiştir):

```
FI_API_KEY=<API key>
FI_SECRET_KEY=<Secret key>
FI_BASE_URL=http://localhost:8000
FI_TRACES_URL=http://localhost:4318
```

`vendor/future-agi/.env` ayrı bir dosyadır; ona dokunma.

## Depo ve betik: OKUNDU

- https://github.com/future-agi/future-agi, commit `9b929de6662a18e31ef9a0fb05af34a67864f4fa`, `vendor/future-agi/`. Kayıt: `repo_read.txt`.
- Okunan: README, `bin/install`, `docker-compose.yml`, `bin/lib/` içinde port, sır ve özet betikleri, INSTALLATION.md'nin ilgili bölümleri. Okunmayan: `bin/lib/env.sh`, `compose_state.sh`, `build-local.sh`.

| Konu | Bulgu |
|---|---|
| Konteynerler | `futureagi/standalone:v1.68.1`, `postgres:16`, `clickhouse-server:25.3-alpine` |
| İndirme | yaklaşık 800 MB, diskte 2,5-3 GB; ayrıca bellek yoklaması için `busybox:1.37` |
| Bellek | en az 3 GB, önerilen 4 GB; boşta yaklaşık 1 GB (belgenin sayısı, ölçülmedi) |
| İlk açılış | veritabanı geçişleri 10-15 dakika (belgenin sayısı) |
| sudo | çağrılmıyor |
| Depo dışına yazma | Docker imajları ve `futureagi_*` birimleri. Otomatik güncelleme seçilirse cron ve HOME altında yedek; seçme |
| Depo içine yazma | `vendor/future-agi/.env` (kendi sırları, bizim `.env` değil) ve `install-*.log` |
| Varsayılan parolalar | Betik rastgele sır üretir. Betiksiz `docker compose up` depoda yayımlanmış parolaları kullanır; öyle başlatma |
| Ücretli anahtar | İzleme için gereken görülmedi. Error Feed, Insights, Turing gibi parçalar kurumsal lisans ister |
| Mimari | Üç imajın da arm64 sürümü yayımlı (`image_architectures.txt`); INSTALLATION.md Apple Silicon'u destekliyor. Bu makinede arm64 olarak çalıştı |

### Portlar

`docker-compose.yml` 3000, 8000 ve 8090'ı bütün ağ arayüzlerine açar. `vendor/future-agi/docker-compose.override.yml` ilk başlatmadan önce hepsini 127.0.0.1'e çekti. ÇALIŞTIRILDI: `ports_config.txt` (başlatmadan önce), `ports_after.txt`.

### Telemetri: kapalı

- README kapatılınca da tek kayıt gittiğini söylüyor. Kod göndermiyor: `ensure_registration` ve `TelemetryClient.post` kapalıyken istekten önce dönüyor. OKUNDU
- İndirilen imaj okunan commit'ten üretilmiş ve telemetri dosyaları birebir aynı. ÇALIŞTIRILDI, ilk başlatmadan önce: `telemetry_image_check.txt`
- README'deki kayıt gönderilseydi alanları şunlardı: `schema_version`, `instance_id` (rastgele UUID), `version`, `deployment_type`, `timestamp`, `telemetry_disabled`. E-posta, makine adı, anahtar veya iz yok.
- `--no-telemetry` ile kuruldu; betik ve çalışan konteyner kapalı diyor. Bir anlık bağlantı listesi: `outbound_snapshot.txt`. Tam ağ dinlemesi yapılmadı.
- Tarayıcı, arayüzün yazı tipi ve simgelerini dış sunuculardan yükler (INSTALLATION.md).

## Komutlar

`vendor/future-agi` içinde:

```bash
../fagi-env.sh docker compose ps
../fagi-env.sh docker compose logs -f app
../fagi-env.sh docker compose stop       # veri kalır
../fagi-env.sh docker compose up -d
```

## Adresler: `FI_BASE_URL=http://localhost:4318` yanlış

Yerelde iki ayrı adres var. OKUNDU: README "Get started", kurulu SDK 1.5.2 `settings.py`, `fi-collector/pkg/server/server.go`.

| Değişken | Yerel değer | İş |
|---|---|---|
| `FI_BASE_URL` | `http://localhost:8000` | API; geri okuma `GET /tracer/trace/{id}/` |
| `FI_TRACES_URL` | `http://localhost:4318` | Toplayıcı; SDK `/tracer/v1/traces` yoluna gönderir |

Tek başına `FI_BASE_URL=http://localhost:4318` izi gönderirdi, ama geri okuma API'yi bulamazdı.

## Bulut ve yerel geçişi: sahte sunucuyla ÇALIŞTIRILDI

- Yalnız `.env`: iki adres boşsa bulut, ikisi de bu makinedeyse yerel. Karışık, eksik veya yabancı adres reddedilir (çıkış 2) ve hiçbir çağrı yapılmaz. Bulut ve yerel anahtarları farklıdır; adreslerle birlikte değişmeli.
- Sonuç dosyasında `future_agi_target`: `local`, `cloud` veya `none`.
- Her koşu span'leri `*_otel_spans.jsonl` dosyasına da yazar. Her satır "OpenTelemetry JSONL span; local file, not a Future AGI trace" der. Bu dosya izin sunucuya ulaştığını kanıtlamaz.
- `scripts/smoke_trace.py --jsonl-only` Future AGI anahtarı istemez, ona bir şey göndermez.
- Sır temizliği iki yolda da denendi. 44 test geçti: `test_llm.txt`.

## Kalan iş

Kullanıcı anahtarları yazınca: `scripts/smoke_trace.py` ile gerçek iz, API'den geri okuma ve arayüzde görülmesi.
