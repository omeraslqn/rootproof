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
