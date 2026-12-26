# Temiz kurulum denetimi (jüri gözüyle)

Tarih: 26 Aralık 2026. Commit: `a8e532c`. Yalnız README izlendi. Makine: Apple silicon Mac, macOS 27.3.

**Hüküm: KALDI.** Kurulum, modelsiz koşu, arayüz ve testler çalışıyor. Yayımdan önce aşağıdaki 1-4 kapatılmalı.

## Yöntem ve sınırları
- `git clone` yeni klasöre yapıldı. Ortam boşaltıldı (`env -i`), HOME yeni ve boştu. `.env` okunmadı, model çağrısı yapılmadı, zip dosyaları resmî adresten yeniden indirildi. ÇALIŞTIRILDI
- **Tam temiz bir makine değildi:** `uv`, Python 3.12, `clang` ve `git` bu Mac'te zaten kuruluydu. Bunların yokluğu denenmedi.
- Linux ve Intel Mac'te hiçbir şey çalıştırılmadı; o satırlar OKUNDU veya TAHMİN.
- **Benim sapmam:** en fazla 2 kopya sınırı için depo dışından bir ek (`sitecustomize`) işçi sayısını düşürdü. İlk K1 koşusunda işçi sınırı 2 iken sayaç yine de bir an 3 Vikunja süreci gördü; sınır aşıldı. Sonra işçi sayısı 1'e indirildi; arayüzde en çok 1, testlerde en çok 2 görüldü. Bu yüzden süreler README'nin olağan sürelerinden uzundur. README komutu olduğu gibi 3 işçi kullanır.

## Adımlar

| Adım | Sonuç | Etiket |
|---|---|---|
| Klon | 1,5 sn (yerel). 7.748 dosya, çalışma ağacı yaklaşık 1,4 GB, `.git` 58 MB (tek paket 55 MB) | ÇALIŞTIRILDI |
| `uv venv`, `uv pip install` | geçti, yaklaşık 3 sn, boş uv önbelleğiyle | ÇALIŞTIRILDI |
| Vikunja indirme, SHA-256 | iki zip de `OK`; 41,5 + 48,2 MB; açılınca `vendor/` 192 MB | ÇALIŞTIRILDI |
| Test saati (`clang`) | `vendor/testclock/` silindi, kendiliğinden yeniden derlendi | ÇALIŞTIRILDI |
| `runner run --arms k1 --repeats 1` | 5/5 bitti, 57 sn, çıkış 0 | ÇALIŞTIRILDI |
| `runner quota --status` | çalıştı, ama yazarın sayacını gösterdi (madde 3) | ÇALIŞTIRILDI |
| Arayüz, `--port 8791` | açıldı; kayıt tekrarı tarayıcıda çalıştı, konsolda hata yok; iki playbook koşusu (biri API ile başlatıldı, 3 ve 13 sn beklendi) hükme ulaştı | ÇALIŞTIRILDI |
| `python -m pytest` | **1036 geçti**, 25 dk 38 sn (1 işçiyle) | ÇALIŞTIRILDI |
| `scorer fakes`, `scorer score` (`my_batch`) | model anahtarı gerektiren koşuya bağlı; denenmedi | doğrulanmadı |
| Docker ile yerel Future AGI | denenmedi | doğrulanmadı |

README'deki 993 test sayısı ham kayıtla uyuşuyor (571 + 313 + 109, `full_summary_20261226T081707Z.txt`). Güncel kodda sayı 1036.

## Engelleyenler
1. **Depomuzun lisansı yok.** `LICENSE` dosyası da README'de lisans satırı da yok. OKUNDU
2. **Platform sınırı açık yazılmamış.** README yalnız "Used on an Apple silicon Mac" diyor. Kod başka yerde çalışmaz: dosya adı `darwin-10.15-arm64` sabit (`src/vikunja_env/env.py:89`), `clang -arch arm64 -dynamiclib` ve `DYLD_INSERT_LIBRARIES` (satır 253, 336). OKUNDU. Linux/Intel kullanıcısı bunu ancak hata iziyle anlar. TAHMİN
3. **Yazarın kota sayacı depoda.** `runs/stage3/quota/gemini-3.5-flash-lite.jsonl` git'te. Yeni klon "459 used, 20 left" gösteriyor ve arayüzde ajan kipi kapalı ("needs 30 free requests"). Jürinin kendi anahtarı da bu sayaca takılır. Sayaç 27 Aralık 11.00'de (TR) sıfırlanır, yani sorun yalnız yazarın son koşularıyla aynı kota gününde görünür. ÇALIŞTIRILDI
4. **Kişisel iz.** Yayımdan önce karar gerekir:
   - 199 dosyada `/Users/...` yolu; 206 dosyada kullanıcı adı. Çoğu `runs/`, ikisi `docs/`. Örnek: `docs/ANA_KOSU_B.md`. `src/` ve `scripts/` temiz. ÇALIŞTIRILDI
   - Commit yazar adresleri kullanıcı adı ve bilgisayar adı içeriyor (3 ayrı adres, biri yerel IP ile). ÇALIŞTIRILDI
   - Yerel Future AGI proje kimliği 2 dosyada: `runs/stage0/futureagi_local/restart_check.txt`, `runs/stage0/smoke_trace_20261223T174552Z.json`. ÇALIŞTIRILDI
   - Geçmişteki bulut hesap kimlikleri `docs/DURUM.md` içinde açık iş olarak yazılı. OKUNDU, tek tek sayılmadı
   - Dosyalarda gerçek görünen e-posta bulunmadı (uydurma alan adları). Google anahtarı (`AIza`), `sk-`, JWT ve özel anahtar biçimi ağaçta 0; `AIza` geçmişte de 0. `.env` hiç commit edilmemiş. Bu yalnız biçim aramasıdır. ÇALIŞTIRILDI

## Engellemeyen, düzeltilmesi iyi olur
5. **Boyut söylenmiyor.** 1,4 GB'ın hemen hepsi `runs/`. En büyükler: `stage1` 341 MB, `stageB` 261 MB, `stage2` 201 MB. ÇALIŞTIRILDI
6. **İlk koşu hükmü göstermiyor.** Konsolda yalnız "slot 1 of 5: finished" var. Hüküm `runs/my_k1/*/result.json` içinde; README söylemiyor. `scorer score runs/my_k1` da "a stage B batch is scored with `protocol`" deyip reddediyor. ÇALIŞTIRILDI
7. **Vikunja yokken** `runner` uzun bir Python hata izi basıyor; arayüz "broke off for a technical reason" ve `FileNotFoundError` gösteriyor. "2. adımı yap" demiyor. ÇALIŞTIRILDI
8. **Dolu port:** `OSError: Address already in use` hata izi. README `--port` seçeneğini yazmıyor. ÇALIŞTIRILDI
9. **`uv` gereksinim olarak yazılmamış;** indirme, sağlama ve açma için komut yok. OKUNDU
10. **Tarayıcıyla indirme:** dosyalar noter onaylı değil, imza `adhoc`; `spctl` "rejected" diyor. ÇALIŞTIRILDI. Tarayıcı karantina işareti koyarsa macOS engelleyebilir. TAHMİN. `curl` ile sorun çıkmadı. ÇALIŞTIRILDI
11. **Test süresi:** "about 13 minutes" üç parçalı koşuya ait (`runs/stageB/tests/full_run.sh`), README'deki tek `pytest` komutuna değil. OKUNDU
12. Arayüz koşuları `runs/ui/live/` altına git'in gördüğü yeni dosyalar bırakıyor. ÇALIŞTIRILDI
13. Arayüzde ajan kipi Future AGI anahtarlarını şart koşuyor (`src/ui/engine.py:63`); README bunu arayüz için söylemiyor. OKUNDU

## Anahtarsız davranış
- Gemini anahtarı yok, komut satırı: `refused: GEMINI_API_KEY is missing in .env`, çıkış 1. Çökme yok. ÇALIŞTIRILDI
- Arayüz, kota sayacı geçici olarak kenara alınınca: "No result", ayrıntıda "GEMINI_API_KEY is missing in .env". Çökme yok, ama koşu başlamadan söylenmesi daha iyi olurdu. ÇALIŞTIRILDI
- Yalnız Future AGI anahtarı yokken: açık ret iletisi kodda var. OKUNDU (denemek için sahte Gemini anahtarı gerekirdi)
- **Anahtarsız ve Vikunja'sız:** arayüz açılıyor ve 54 kaydın 54'ü okunuyor. ÇALIŞTIRILDI. Jüri için en kolay yol bu; README yazmıyor.

## Vikunja lisansı
AGPL-3.0 (zip içindeki `LICENSE`). Depoda ikili dosya, zip veya Go kaynağı yok; dağıtmıyoruz, kullanıcı resmî adresten indiriyor. `vendor/` git'te yok. ÇALIŞTIRILDI. Hukuki görüş değildir.

## Önerilen README metni

Setup başına:

> **Requirements.** Apple silicon Mac only. Linux and Intel Macs are not supported for live runs: the runner uses the macOS arm64 builds of Vikunja and a macOS-only test clock. You need `git`, [`uv`](https://docs.astral.sh/uv/) and the Xcode command line tools (`xcode-select --install`). Docker is needed only for a local Future AGI install. The checkout takes about 1.4 GB, almost all of it raw evidence in `runs/`; the download is about 55 MB. Vikunja adds about 200 MB.

En kısa yol:

> **Quickest look: no keys, no Vikunja.** After step 1, run `PYTHONPATH=src .venv/bin/python -m ui`, open http://127.0.0.1:8765 and choose "Replay recording". If the port is taken, add `--port 8791`.

(Linux'ta tekrarın çalıştığı denenmedi; denenmeden yazılmamalı.)

Adım 2:

> ```bash
> for v in 2.3.0 2.4.0; do
>   curl -fLO https://github.com/go-vikunja/vikunja/releases/download/v$v/vikunja-v$v-darwin-10.15-arm64-full.zip
> done
> shasum -a 256 vikunja-v*.zip   # compare with the table
> for v in 2.3.0 2.4.0; do unzip vikunja-v$v-darwin-10.15-arm64-full.zip -d vendor/vikunja-$v; done
> ```

Run bölümü:

> The playbook run takes about a minute. Each verdict is in `runs/my_k1/<run>/result.json`. In the page, "Playbook, then the agent" needs a Gemini key and Future AGI keys; "Playbook only" and the recordings need none.

Lisans (lisansı kullanıcı seçer):

> **License.** This repository: <chosen license>, see `LICENSE`. Vikunja is a separate program under AGPL-3.0. We do not include or distribute it; you download it from its official releases.

Kota sayacı: metin yetmez. Canlı sayaç git dışına alınmalı; eski kayıt kanıt olarak başka adla kalabilir.

## Temizlik
Başlattığım arayüz ve Vikunja süreçleri kapandı (`pgrep` boş). Ana depoda yalnız bu dosya yazıldı. Commit yok.

---

# Yeniden denetim: commit `da1718b` (26 Aralık 2026, akşam)

**Hüküm: KALDI, yalnız ölçüt 2 yüzünden.** İki README cümlesi düzeltilince kapanır. Önceki dört engelin üçü (lisans, platform sınırı, kota sayacı) kapandı. Dördüncüsü, kişisel iz, kod ve belgelerde kapandı; ham kayıt ve geçmiş ayrı iş.

Yöntem: depo dışında yeni klon, boş HOME, `env -i`. Model çağrısı yok, `.env` okunmadı. `uv`, Python 3.12 ve `clang` bu Mac'te zaten kuruluydu. İki kopya sınırı için klonun `.venv` klasörüne işçi sayısını 1 yapan bir ek kondu; sayaçta en çok 2 kopya görüldü. README komutu olağan hâliyle 3 işçi kullanır, o hâli koşulmadı.

| # | Ölçüt | Sonuç |
|---|---|---|
| 1 | Lisans | GEÇTİ |
| 2 | Sınır, boyut, süre kurulumdan önce ve doğru | **KALDI** |
| 3 | Kota sayacı | GEÇTİ |
| 4 | Modelsiz koşu, körlük, Vikunja yokken | GEÇTİ |
| 5 | Mutlak yol | GEÇTİ |
| 6 | Ölçülen sonuca etki | GEÇTİ |
| 7 | İddia sınırı | GEÇTİ |

## 1. Lisans
- `LICENSE` MIT metni, README bölümü var. Vikunja zip'lerindeki `LICENSE` AGPL v3; README doğru söylüyor. OKUNDU
- Git'te ikili dosya, zip, dylib, Go kaynağı veya `vendor/` yok (`git ls-files`, `file`). ÇALIŞTIRILDI

## 2. Sınır, boyut, süre
- Platform sınırı Setup başında ve koda uygun (`env.py`, `missing()`). OKUNDU. Linux/Intel'de denenmedi.
- Klon 1,4 GB; indirme paketi 54,5 MB. İkisi de doğru ve Setup başında. ÇALIŞTIRILDI
- **Eksik: test süresi kurulumdan önce yazmıyor.** Run bölümünde, test komutundan da sonra (README satır 155). OKUNDU
- **Yanlış: "Vikunja adds ... about 200 MB on disk".** Betik zip'leri `vendor/downloads/` içinde bırakıyor; `vendor/` 278 MB. ÇALIŞTIRILDI
- Sürelerin kendisi tutuyor: parçalı koşu 12:13 + 2:33 (`full_summary_20261226T142007Z.txt`, o koşuda 2 test kalmıştı); tek komut 25:38 (önceki denetim). OKUNDU
- Öneri, **Size** paragrafına: "Vikunja adds a 90 MB download and about 280 MB on disk. The full test suite takes 15 to 26 minutes; the playbook run about a minute."

## 3. Kota sayacı
- Yeni klonda `quota --status`: 0 kullanıldı, 479 kaldı; sayfa da 0. `state/` git'te yok ve yok sayılıyor. ÇALIŞTIRILDI
- Eski sayaç `runs/stage3/quota/` içinde kanıt; README yazarın sayacı olduğunu söylüyor, kod artık okumuyor. OKUNDU
- Ana klasörde iki kez `quota --status`: 459 kullanıldı. İlkinde önce ve sonra SHA-256 ve değişiklik zamanı aynı. ÇALIŞTIRILDI
- Not: `docs/ANA_KOSU_B.md:56` hâlâ eski sayaç klasörünü commit ediyor. Zararsız. OKUNDU

## 4. Modelsiz koşu ve körlük
- `sh scripts/get_vikunja.sh` resmî adresten indirdi, sağlama `OK`, 18 sn. Bozuk zip reddedildi, çıkış 1. ÇALIŞTIRILDI
- `run --arms k1 --repeats 1`: 5/5 bitti; sonda hükümler ve `result.json` yolları var, beklenen beş hüküm. ÇALIŞTIRILDI
- `--worlds heldout --arms k1`: 8/8 bitti, konsolda hüküm yok. Aynı klasöre bilinen dünyalar eklenince de yok. ÇALIŞTIRILDI
- Modelli kolla körlük gerçek modelle denenmedi; yalnız sahte modelli testler geçti. ÇALIŞTIRILDI (test)
- Vikunja yokken üç `run` biçimi: tek satır `refused: ...`, çıkış 1, hata izi yok. Sayfa aynı cümleyle reddediyor. Dolu port da tek cümle. ÇALIŞTIRILDI
- Vikunja'sız sayfada 61 kayıttan 59'u "finished"; git'teki canlı koşulardan 2'sinin kaydı "stopped". Eşleme tek tek yapılmadı.
- Küçük: "2.3.0 and 2.4.0 **was** not found" dil hatası.

## 5. Mutlak yol
- `src/`, `scripts/`, README ve yaşayan belgelerde gerçek ev yolu yok. `docs/` altındaki 2 eşleşme denetim metnindeki kısaltılmış `/Users/...`; `tests/` içindeki 1 eşleşme uydurma yol. ÇALIŞTIRILDI
- Ayrı işin güncel sayıları: `runs/` altında `/Users/` geçen 200 dosya, kullanıcı adı geçen 208 dosya, git geçmişinde 3 ayrı yazar adresi. ÇALIŞTIRILDI

## 6. `dondurma-2..da1718b`
- `gate`, `arms`, `toolbox`, `scorer`, `worlds`, `llm`, `core`: fark 0 satır. `runner/batch.py`, `policy.py`, `quota.py` de değişmemiş. ÇALIŞTIRILDI
- `env.py`: yalnız `missing()` eklendi; `start()` onu çağırmıyor. Koşudan önce bir kez bakılıyor, ya reddediyor ya hiçbir şey yapmıyor. OKUNDU
- `runner/__main__.py`: sayaç yolu, ön denetim, modelsiz koşuda `.env` okumama ve bitişte hüküm yazma. Hüküm yazma koşular bittikten sonra ve yalnız okur; held-out dünya veya modelli kol varsa çalışmaz. OKUNDU
- Sayaç yolu bir koşunun *ne zaman* durduğunu etkiler, hükmünü değil. Sayaç klona özgü olduğundan aynı anahtarla iki klon birbirini saymaz. OKUNDU
- `runner/reply.py` de değişti (önceki turlar). Yanıt, hüküm belirlendikten sonra yazılıyor. Puanlayıcı yanıt metnini yalnız "çürütülmüş açıklama sunuyor mu" ihlali için okuyor. Eski kayıtlar değişmez; yeni bir koşuda yalnız bu sayım etkilenebilir. OKUNDU
- Sonuç: ölçülen bir hükmü değiştirecek yol bulunmadı. Aşama B yeniden koşulmadı.

## 7. İddialar
README ve arayüz farkında yeni sonuç iddiası yok; durum paragrafındaki sayılar aynı, eşik kaçırma yerinde. `SONUC_ASAMA_B.md` 3. bölümü aşan cümle bulunmadı. OKUNDU

## Testler
- Klonda `test_runner`, `test_ui`, `test_reply`, `test_vikunja_env`: 169 geçti, 6:55. `-k leak`: 17 geçti. ÇALIŞTIRILDI
- Ana klasördeki tam takım bana ait değil. Yazarken c (571) ve a (327) geçmişti, b sürüyordu. OKUNDU

## Temizlik
Kendi klonlarım silindi, başlattığım süreçler kapandı. Ana depoda yalnız bu dosyaya eklendi; commit yok.
