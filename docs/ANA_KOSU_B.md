# Aşama B ana koşusu: komutlar ve bakma kuralları

Bağlayıcı olan `docs/ASAMA_B_PROTOKOL.md` sürüm 7'dir; bu dosya yalnız uygulamasıdır. 26 Aralık 2026'da bağımsız denetçi yazdı. Bu dosya `dondurma-2` commit'inde olmalı; sonra değişmez.

**En önemli üç kural**
1. `--worlds heldout --arms k1 k3b k4` her komutta aynen yazılır. `--arms` yazılmazsa varsayılan `k1 k2 k3 k4` koşar: C kolu hiç çalışmaz, gereksiz iki kol kota harcar.
2. Turlar tek tek: önce `--repeats 1`, sonra `2`, sonra `3`. Doğrudan `--repeats 3` yazılırsa ara kontrol atlanır. `--repeats 2`, birinci turu atlar ve yalnız ikinciyi koşar.
3. Koşu elle durdurulmaz (Ctrl-C, kapağı kapatma, prizden çekme). Kesilen koşu o yuvanın tek yineleme hakkını harcar. Kota durması hak yakmaz.

Kollar: T = `k1`, Ü = `k4`, C = `k3b`. Yönlendirici varsayılan olarak açıktır; `--router` yazılmaz. `--cases`, `--no-trace-server`, `probe` kullanılmaz.

## 0. Başlamadan
Mac prize takılı, kapak açık. Aynı anda başka Gemini işi veya ikinci koşucu yok.

```zsh
cd "$(git rev-parse --show-toplevel)"   # depo klasörü
B=runs/stageB/main; T=src/scorer/heldout_truth.json; R=runs/stageB/rulings.json; L=runs/stageB/main_logs
ARGS=(--out $B --worlds heldout --arms k1 k3b k4)
mkdir -p $L
git diff --quiet dondurma-2 -- src tests scripts docs/ASAMA_B_PROTOKOL.md $T && echo "kod donmus" || echo "DUR"
git status --porcelain -- src tests scripts
PYTHONPATH=src .venv/bin/python -m scorer check-truth $T
PYTHONPATH=src .venv/bin/python -m runner quota --status
PYTHONPATH=src .venv/bin/python -m runner plan $ARGS --repeats 1
```
Beklenen: `kod donmus`; ikinci git komutu boş; `valid: 8 worlds`; planda her kol için 8 koşu (k1 0, k3b en çok 48, k4 en çok 200 çağrı). Değişkenler yeni terminalde yeniden yazılır.

## 1. Sahte çareler (bir kez, 1. turdan önce, modelsiz)
```zsh
PYTHONPATH=src .venv/bin/python -m scorer fakes $B --truth $T > $L/fakes.txt 2>&1; echo "cikis $?"
grep -c "'status': 'completed'" $L/fakes.txt
```
Beklenen: çıkış 0 ve 30 (8 yeni + 2 eski, 3'er kez). Çıkış 0 değilse **dur**, günlüğü dünya denetçisine ver. Sayı 30'dan azsa ölçüm hatası olmuştur; aynı komut bir kez daha çalıştırılır, eski kayıtlar silinmez. Günlük dünya kimliği içerir; koşan kişi açmaz.

## 2. Bir tur (N = 1, sonra 2, sonra 3)
```zsh
N=1
PYTHONPATH=src .venv/bin/python -m runner run $ARGS --repeats $N 2>&1 | tee -a $L/round$N.txt; echo "cikis ${pipestatus[1]}"
```

| Çıkış | Anlamı | Yapılacak |
|---|---|---|
| 0 | Tur tam | Bölüm 3 |
| 75 | Kota doldu veya model servisi yanıt vermiyor | Kota ise ertesi gün 11.00 TSİ'den sonra, servis ise bir süre sonra **aynı komut, aynı N** |
| 1, "run the same command again" | Yuva hiç başlamamış | Aynı komut |
| 1, "repeat it with --retry-failed" | Altyapı hatası | Aynı komutun sonuna `--retry-failed`; tur başına bir kez |
| 1, "not repeated again" | Yuva eksik kalır | Bölüm 3; eksik sayısı raporda yazılır |
| 1, "refused: ... changed" | Kod veya istem değişmiş | **Dur**, protokol bölüm 7 |

**Beklenmedik kesilme** (elektrik, çökme, kapanma): bölüm 0'daki değişkenleri yeniden yaz, aynı komutu aynı N ile çalıştır. Biten yuvalar atlanır. Yarım kalan yuva "infrastructure error; repeat it with --retry-failed" diye görünür; tur bitince `--retry-failed` ile bir kez yinelenir. Yarım klasör silinmez.

## 3. Tur sonu: izler, ara kontrol, kayıt
```zsh
PYTHONPATH=src .venv/bin/python -m runner traces --out $B
PYTHONPATH=src .venv/bin/python -m scorer interim $B --truth $T --rulings $R; echo "cikis $?"
git add -A $B $L runs/stage3/quota && git commit -q -m "Stage B main run, round $N finished"
```
Ara kontrol yalnız tur bittikten sonra yapılır, kota durmasında yapılmaz. Üç sayı yazar:

| Sonuç | Yapılacak |
|---|---|
| Üçü de 0 (çıkış 0) | Sonraki tur |
| `wrong firm verdicts` veya `accepted fakes` 0 değil | **Bütün koşular durur.** Protokol bölüm 6; kullanıcıya bildir |
| Yalnız `disputed remedies awaiting a ruling` 0 değil | Yeni tur başlamaz; aşağıdaki adım |
| Çıkış 2 | Sayılamadı. Dur, sonuç denetçisine bildir; ham kayda bakma |

Tartışma varsa liste açılmadan dünya denetçisine verilir:
```zsh
PYTHONPATH=src .venv/bin/python -m scorer disputes $B --truth $T --rulings $R > $L/disputes_round$N.json
```
Dünya denetçisi kararı `runs/stageB/rulings.json` dosyasına yazar, dosya hemen commit edilir ve `interim` yeniden çalıştırılır. "Geçersiz" karar yanlış kesin hüküm sayılır.

## 4. Koşan kişi neye bakabilir?
**Bakabilir:** `run` komutunun kör ekranı ("slot n of N: finished"), sonuçsuz yuva listesi, onaylanmamış iz sayısı, tur sonunda yazılan günlük istek toplamı, `plan`, `interim`'in üç sayısı, çıkış kodları. `quota --status` yalnız turlar arasında.

**Bakamaz (son tur ve kapanıştan önce):**
- `runs/stageB/main/` içindeki hiçbir dosya; klasör boyutları, dosya listeleri, değişme saatleri de. Hangi yuvada model çalıştığı bunlardan anlaşılır.
- `git show`, `git diff`, `git log --stat` ile aynı dosyalar.
- Future AGI ekranındaki ana koşu izleri ve kota defterinin satırları.
- `fakes.txt`, `disputes_round*.json`, `src/scorer/heldout_truth.json`, `src/worlds/heldout/`, `docs/yeni_dunyalar/`.
- Tur sürerken `quota --status`; yuva başına istek veya süre saymak.
- `scorer protocol`. Bu komut grubu **kalıcı olarak kapatır** ve doğru sayılarını açar.

Biri yanlışlıkla bakarsa ne gördüğü `docs/DURUM.md`'ye yazılır ve raporda açıklanır.

## 5. Son turdan sonra
Üçüncü turun ara kontrolü 0 / 0 / 0 ise koşan kişinin işi biter. Eksik yuva bırakılacaksa kararı ve nedeni, sayılar açılmadan **önce** `docs/DURUM.md`'ye yazılır. Sayıları yalnız sonuç denetçisi açar:
```zsh
PYTHONPATH=src .venv/bin/python -m scorer protocol $B --truth $T --rulings $R
# yalnız eksik yuva kalacaksa: ... --closed --reason "DURUM.md'deki neden"
```
Bulut izleri 14 günde silinir. Dışa aktarma ve platforma puan gönderme ancak kapanıştan sonra yapılır.

## 6. Kota ve süre
Turun beklenen isteği yaklaşık 168 (505 / 3); çağrı sınırları ve yeniden denemelerle en çok 328 (984 / 3). İç durma 480, gün 11.00 TSİ'de döner. Bir k4 koşusu ancak 30, k3b koşusu 11 istek daha sığıyorsa başlar. Tur yaklaşık 25-45 dakika sürer (TAHMİN: üçüncü pilotta Ü ortalama 152 sn, C 19 sn; T payı eklendi).
