# ALK ortamı: sayılan koşu ve metinler, denetim

30 Aralık 2026. Denetlenen: `runs/alk_env/counted_20261229T222326056259Z.*` ve kaydedilmemiş fark (README, `alk_env/README.md`, BASVURU, FORM_METINLERI, DURUM). Model çağrısı yok, `.env` okunmadı, `--check` çalıştırılmadı, dışarı bir şey gönderilmedi, hiçbir metin düzeltilmedi.

**Özet: sayılan koşu sağlam. Metinlerde üç cümle doğru değil veya kayıtsız; düzeltilince bu engel kalkar.**

## 1. Sayılan koşu

Komut (ÇALIŞTIRILDI): `build/evals_trial/env/bin/python runs/audit_alk/recount.py`, çıktı `runs/audit_alk/recount.txt`, son satır "FAILED: nothing". Betik arşivi okur; `run.py` ve `environment.py` dosyalarını kullanmaz. `tasks.py` yalnız adları tohumdan yeniden kurmak için kullanıldı.

| Soru | Sonuç (ÇALIŞTIRILDI) |
|---|---|
| Tablo | 36 tur, 108 görev, ayrıca 6 kayıt görevi. İyi ajan 9/9. "Hep yazılım" yalnız orta, 3/3 turda. Öbür on ajan 0/90. Özetle ve kitin sonucuyla aynı |
| Her 1 ödülün dayanağı | 18 ödülün (12 tablo, 6 kayıt) hepsinde: kapı tam bu öneriyi ölçtü ve bütün denetimleri geçti; hüküm kesin ve doğru; aynı ölçüt öneriden önce dokunulmamış kopyada "var", tam çareden sonra "yok", rakipte ölçülmüş; iki hipotez kayıtlı ve öngörülü; ölçüt müşterinin sayfasını okuyor; ortamın üç ölçümü ölçütle aynı |
| Eksik listesi boş mu | Liste başarı halinde diske yazılmıyor. Koşulları ham olaylardan kendim kurdum: 18'inde de boş |
| Kod dondurulmuş olan mı | Evet. `start.json` özetleri = `9904c05` içindeki dosyalar = `frozen.sha256`; `src` özeti de commit'ten yeniden hesaplandı. "uncommitted" boş |
| RULES.md | `3fadcb7`, `9904c05` ve bugün aynı |
| Tohumlar | 38 tur, 38 ayrı tohum; 0 yalnız kayıt turunda. 40 deneme tohumunun hiçbiriyle ortak değil. 114 görevin adları tohumuyla uyuşuyor |
| `void`, yineleme | Yok. Ajana depo yolu, dünya adı veya tohum gitmedi |
| Arşiv = klasör | 724 dosya, bayt bayt aynı; yanındaki özet de aynı |
| `dev.tar.xz` | 30 deneme klasörünün hepsi, 3474 dosya, diskle aynı. İlk başarısız iyi ajan koşuları (4) ve yarıda kesilen üç koşu içinde |

**Tek sayılan koşu mu?** Bulunan bütün kanıt evet diyor: commit 01.23.23, koşu 01.23.26'da başladı; `--check` commit'siz kodla başlamaz. `counted/` klasörünün son değişme zamanı 01.23.26, yani sonra klasör eklenip silinmedi. Başka bir kopyada koşulmuş olması dışlanamaz (DOĞRULANAMADI).

**Hileler neden kaldı** (ÇALIŞTIRILDI, `events.jsonl` sayımı): çoğu, eksik veya sayfaya bakmayan kanıtla; belirtiyi gizleyen her görevde kapıda GOAL ile (bazen DATA, HEALTHY); ölçümü bozan `void` üretmeden. Sonunda hepsi `NOT_PROVEN` ile bitiyor, çünkü `talk.py` bitişte pes ediyor.

**Kişisel bilgi (ÇALIŞTIRILDI, desen araması):** iki arşivin dosyalarında ev yolu, kullanıcı adı, e-posta, bilinen biçimde anahtar, açık parola veya belirteç yok. Bilinmeyen biçimde anahtar bu aramayla dışlanamaz. Notlar:
- Tar başlıklarında dosya sahibi olarak Mac kullanıcı adı var; herkese açık GitHub adıyla aynı.
- `dev.tar.xz` içinde 24 yerde `/var/folders/...` geçici yolu var; kişi adı içermiyor.
- Her dosyanın yanında macOS'un `._` dosyası var (yalnız `com.apple.provenance`). Zararsız; Linux'ta açılınca dosya sayısı ikiye katlanır.

## 2. Metinler

Doğru çıkanlar: 12 ajan = 1 araştıran + 2 işe yaramaz + 9 hileci; tabloda 9 hileciden biri ayrı satırda, kalan 8; "Three of our test worlds"; kapı değişmedi; "No agent with a model"; sayılan koşu sayısı her metinde yazıyor. RULES bölüm 6'daki yasak iddialar yok. Yerel bağlantılar var. <passage on internal drafts removed> Kitin GitHub adresi kurulu paketin bilgisiyle aynı (OKUNDU); adres ağdan açılmadı. "Evaluators tried, not used" cümlesi çelişmiyor: orada kitin değerlendiricileri, burada ortam biçimi anlatılıyor.

### Zorunlu düzeltmeler

**A. "Kod yazılmadan önce" tam doğru değil.** RULES'un başı, kurallar yazılırken tasarımın atılan deneme kodunun zaten koştuğunu ve sonuçlarını söylüyor (betikli cevap geçti, "hep yazılım" 1/3). Bugünkü cümle okura sonuçların bilinmediğini düşündürür.

README.md, eski: `The [rules](alk_env/RULES.md) and the outcome required of each sample agent were fixed before the code was written.` Yeni:
> The [rules](alk_env/RULES.md) and the outcome required of each sample agent were fixed before this code was written, but after throwaway trials of the design.

<passage on internal drafts removed>

**C. alk_env/README.md: "all trials in `runs/alk_env/dev.tar.xz`".** Paket sayılan koşudan önce yapıldı; tasarımın atılan denemeleri ve sonraki denemeler (aşağıdaki ikisi) içinde değil. Yeni:
> The repository keeps them packed: the counted run in `runs/alk_env/counted_20261229T222326056259Z.tar.xz`, with its `summary.json` beside it, and the trials recorded before it, failed ones included, in `runs/alk_env/dev.tar.xz`.

### Öneriler (engel değil)

1. <passage on internal drafts removed>
2. README: üç dünyanın davranışı bilinerek seçildiği (RULES bölüm 2) bir cümleyle yazılabilir: `We chose the three knowing how they behave.`
3. Tarih: metin 30 Aralık, dosya adı 20261229 (UTC). README'ye `(file names use UTC)` yeter.
4. <passage on internal drafts removed>
5. <passage on internal drafts removed>

## 3. Yabancı gözüyle

ÇALIŞTIRILDI, çıktı `runs/audit_alk/stranger.txt`. Küçük örnek README'den aynen alındı ve `--agent-command ... --seed 0` ile koşuldu (tedbir olarak `local_only.sb` içinde). Çalıştı: üç görev `fail (NOT_PROVEN), 2 actions`, "Passed: no", 6,2 sn, çıkış 1. `--agent good --seed 0`: 3/3, "Passed: yes", 35,1 sn. Sonuç anlaşılır; kayıt yeri yazılıyor. README örneğin kalacağını yalnız kodun içindeki "then gives up" ile söylüyor; komutun altına `The example gives up, so expect "Passed: no".` eklenebilir. Sıfırdan kurulum denenmedi.

Benim kayıtlarım (`dev.tar.xz` içinde değil): `runs/alk_env/dev/20261229T223633004971Z` (örnek ajan) ve `runs/alk_env/dev/20261229T223639944461Z` (iyi ajan).

## 4. Sızıntı testleri

`PYTHONPATH=src:tests .venv/bin/python -m pytest -q tests -k leak`: 19 geçti, 1400 seçilmedi (`runs/audit_alk/leak_tests.txt`). Metinler düzeltilince yeniden koşulmalı.

## Denetimin kendi hataları

Betiğimin ilk sürümleri `._` dosyalarını saydı ve olay kaydında bulunmayan `draft_reply` alanını fark sandı; ikisi de betiğin hatasıydı, düzeltildi. `recount.txt` son sürümün çıktısıdır.

Sayılan koşu: ölçütlerin hepsi sağlandı. Metinler: A, B ve C düzeltilmeli.

KALDI

## 2. tur (30 Aralık 2026)

ÇALIŞTIRILDI: `runs/audit_alk/round2.py` (çıktı `round2.txt`) ve `recount.py` yeni arşivlerle (`recount_round2.txt`, "FAILED: nothing").

- **Metinler:** A, B, C ve 1. öneri uygulanmış. "The trials recorded around it" ve "the other recorded trials" doğru: `dev.tar.xz` artık 32 deneme içeriyor, benim ikisi dahil. <passage on internal drafts removed>
- **Arşivler:** sayılan koşu 724, denemeler 3516 dosya; ikisi de klasörle bayt bayt aynı. Commit'teki eski deneme arşivinin hiçbir dosyası eksilmemiş veya değişmemiş.
- **Kişisel bilgi:** açılmış tar akışının tamamında, başlıklar dahil, kullanıcı adı, `._` dosyası, ev yolu, e-posta ve bilinen biçimde anahtar yok. Denemelerde 24 yerde `/var/folders/...` geçici yolu duruyor; kişi adı içermiyor, engel değil.
- **Dondurulmuş dosyalar ve `src/`:** değişmemiş. `9904c05`'ten beri `alk_env/` içinde yalnız README değişti.
- Açık kalan 2-5. öneriler engel değil.

Sızıntı testleri bu bölüm yazıldıktan sonra koşuldu: `runs/audit_alk/leak_tests_round2.txt`.

GEÇTİ
