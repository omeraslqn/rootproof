# Yerel Future AGI (Standalone) kurulumu

23 Aralık 2026. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Ham kayıt: `runs/stage0/futureagi_local/`.

## Durum: KURULMADI, Docker yok

- Bu Mac'te `docker`, Colima, OrbStack ve Podman bulunamadı. ÇALIŞTIRILDI: `docker_check.txt`. Compose sürümü ve Docker belleği bu yüzden ölçülemedi. Makine arm64, 16 GB bellekli.
- Hiçbir servis başlatılmadı. Yerel Future AGI'ye iz gönderilmedi, arayüz görülmedi.

## Kullanıcının kararları ve adımları

1. Docker kurulumu: izin ver veya kendin kur. Depo Docker Desktop, OrbStack ve Colima'yı sayıyor. Compose v2.24.4+ (aşağıdaki `!override` için), Docker'a 2 CPU ve 4 GB bellek.
2. Telemetri: `--no-telemetry` ile kurulsun mu? (aşağıda)
3. Kurulumdan sonra http://localhost:3000 üzerinde hesabı aç, "Keys" menüsünden anahtar üret, iki anahtarı ve iki adresi `.env`'e yaz.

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
| Mimari | Üç imajın da arm64 sürümü yayımlı (`image_architectures.txt`); INSTALLATION.md Apple Silicon'u destekliyor. Bu makinede denenmedi |

### Portlar

3000 (arayüz), 8000 (API) ve 8090 (LLM geçidi) varsayılanda **bütün ağ arayüzlerine** açılır; 4317, 4318 ve 9005 yalnız 127.0.0.1. Hepsini 127.0.0.1'e çekmek için `vendor/future-agi/docker-compose.override.yml` yazıldı; Compose bunu kendisi yükler. Compose olmadığı için DENENMEDİ. Altı port kurulumdan önce boştu. ÇALIŞTIRILDI: `ports_before.txt`

### Telemetri: dışarı veri gidebilir

- README: telemetri varsayılan açık. Hesap sahibi ve yöneticilerin **e-postası** `api.futureagi.com` adresine, sonra kullanım sayıları gider. İz ve istem gitmez.
- Kapatılınca ne olduğu çelişkili: README e-postasız tek kayıt gittiğini, INSTALLATION.md ve betik hiçbir şey gitmediğini söylüyor. Bu commit'in kodu (`deployment_telemetry/config.py`) kapalıyken göndermiyor ve varsayılanı da kapalı.
- v1.68.1 imajının bu kodla aynı olduğu doğrulanmadı. `--no-telemetry` ile en kötü durum e-postasız tek kayıttır. TAHMİN
- Tarayıcı, arayüzün yazı tipi ve simgelerini dış sunuculardan yükler (INSTALLATION.md).

## Kurulum komutu (Docker ve izin hazır olunca)

```bash
cd vendor/future-agi
docker compose config | grep host_ip          # altı satır, hepsi 127.0.0.1
./bin/install --no-telemetry --skip-user-creation -y
lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(3000|8000|8090|4317|4318|9005) '
docker image inspect --format '{{.Architecture}}' futureagi/standalone:v1.68.1
docker stats --no-stream
```

`-y` dolu bir portu sormadan başka porta taşır; taşırsa bizim `.env` adresleri de değişmeli. Durdurma: `docker compose down` (veriyi silmez).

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
- `scripts/smoke_trace.py --jsonl-only` Future AGI anahtarı istemez, ona bir şey göndermez. Docker gelene kadar diğer aşamalar böyle ilerleyebilir.
- Sır temizliği iki yolda da denendi. 44 test geçti: `test_llm.txt`.

## Kalan iş

Kurulum, 127.0.0.1 dinleme denetimi, mimari ve bellek ölçümü, gerçek iz ve arayüzde görülmesi.
