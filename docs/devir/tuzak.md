# "Tuzağı sen kur" (26 Aralık 2026)

Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Commit yok, model ve Gemini çağrısı yok. Bağımsız denetim yapılmadı.

Kişi gizli nedeni, sınırı ve görev adlarını seçer. Şikâyet cümlesi hep aynıdır. Playbook ve kapı seçimi bilmeden çalışır; seçim ancak koşu bitince açılır ve hükümle karşılaştırılır.

## Dosyalar
`src/trap/`: `setup.py` (girdi denetimi), `world.py` (kurulum), `run.py` (koşu ve açıklama), `__main__.py` (komut). Test: `tests/test_trap.py`. Donmuş dosyaların hiçbiri değişmedi; içe aktarılarak kullanıldı (ölçümler, gerçekler, kapı, playbook, koşucu).

## Sonuçlar (ÇALIŞTIRILDI)
Kurulum listeleri koşulardan önce yazıldı (`plan_written.txt`: saat ve SHA-256). Bu koşular Aşama B sonuçlarına **eklenmez**.

| Koşu | Doğru | Yanlış | Kanıtlanmadı | Ham kayıt |
|---|---|---|---|---|
| set1, ilk kurulum | 16 | 0 | 4 | `runs/trap/set1/run1/` |
| set1, düzeltilmiş kurulum, aynı liste | 20 | 0 | 0 | `runs/trap/set1/run2/` |
| set2, 12 yeni rastgele kurulum | 12 | 0 | 0 | `runs/trap/set2/run1/` |

- set1: 10 kurulum, her biri iki nedenle. Sınır 1-5, görev 3-16; Türkçe ve başka yazılar, 1 ve 40 harfli adlar, sütun adıyla aynı adlar, talimat gibi adlar.
- **İlk koşudaki 4 "kanıtlanmadı" benim kurulumumun hatasıydı.** Dördü de yazılım hatası, sınır 4 veya 5. 2.3.0 bu panoda sınırı sütundaki kart sayısıyla değil, panodaki **sütun sayısıyla** karşılaştırıyor (ölçüldü: `runs/trap/set1/threshold.txt`). Üç sütunla sınır 4'te şikâyet hiç oluşmuyordu; hüküm vermemek doğruydu.
- Düzeltme yalnız kurulumda: iki neden için de panoya iki sütun eklendi (toplam beş). Kapı, playbook ve eşik aynı. Artık koşudan önce şikâyetin gerçekten oluştuğu ölçülüyor; oluşmazsa koşu başlamadan durur. İlk kod: `runs/trap/set1/run1_code/`.
- run2, run1 görüldükten sonra yapıldı; bağımsız ek kanıt set2'dir. İkisi de aynı iki nedene dayanır; oran veya genelleme çıkarılmaz.
- Koşu başına yaklaşık 7-16 sn, kurulum süresi hariç.
- `runs/trap/live/`: komutla yapılan üç deneme (iki doğru, bir elle durdurma). `runs/trap/tests/test_trap.txt`: 30 test geçti.

## Seçim araştırmaya nasıl ulaşmıyor
- Vaka kodu iki neden için de `case-trap`; klasör adı yalnız saat. Seçim komut satırında değil, standart girdide. Koşu bitene kadar diske yazılmaz, bellekte kalır.
- Kurulum bitince seçimi bilen tek işlev dünyadan çıkarılır (`sealed`).
- Test (`test_only_the_installation_differs`): koşucuya verilen her şey iki neden için aynı: vaka, kol, dünya, ayarlar, iletiler, diskteki dosyalar, görevler. Fark yalnız `open_page` ve `state`, yani kurulumun kendisi.

**Kurulumun meşru olarak gösterdiği:** müşterinin açık sayfası. Hatada kayıtlı süzgecin panosu (`/projects/-N/...`), yanlış ayarda adresinde süzgeç olan proje panosu. Bu hata yalnız kayıtlı süzgeç panosunda var, o yüzden fark kaldırılamaz. Bilen biri nedeni adresten **tahmin edebilir**. Playbook eksi proje numarasına yalnız hangi kartları deneyeceğini seçerken bakar; hükmü deneylerden çıkarır (OKUNDU, `src/arms/k1.py`). Bitmiş görevlerin yeri de farklıdır; nedenin kendisi budur.

## Arayüz ajanı için
```python
from trap import CAUSES, DEFAULT_TASKS, LIMITS, MAX_NAME, MAX_TASKS, NOTE, SetupError, read_setup, run

setup = read_setup({"cause": "bug", "limit": 2, "tasks": [...]})  # SetupError.problems: düz cümleler
found = run(setup, out, say)   # out: henüz olmayan klasör; adı nedeni söylememeli
```
- `cause`: `bug` veya `setting`. `limit`: 1-5. `tasks`: en az `2 x limit + 1`, en çok 16 ad. İlk `limit` tanesi bitmiş görevdir, kalanı açık.
- Ad: 1-40 karakter; harf, rakam, boşluk ve `-.,'()&?!:`. Aynı ad iki kez olmaz. Koşucunun sızıntı taraması ipucu sayacağı adları (ör. "software bug", "fixed") baştan geri çevirir.
- `found` ve `out/reveal.json`: `outcome` (`right`, `wrong`, `not_proven`, `not_finished`), `verdict`, `expected`, `setup`, `run` (kayıt klasörü), `seconds`, `status`, `reason`, `note`.
- `out/<run>/events.jsonl` ve `gate.jsonl` öteki koşularla aynı biçimdedir. Adımlar canlı oradan okunur; `reveal.json` yalnız sonda oluşur.
- **Seçimi argümana, `request.json` dosyasına veya günlüğe yazma.** Koşu sürecine standart girdinin ilk satırı olarak ver. Bugün `ui/worker.py` bu girdiye hiç yazmıyor ve motor onu "bekçi yaşıyor mu" diye okuyor; önce satır okunmalı, sonra o izleme başlamalı.
- Durdurma: süreç SIGINT alınca kopyalar kapanır, `reveal.json` `not_finished` yazar. SIGKILL gelirse `reveal.json` oluşmaz.
- Sayfada `NOTE` aynen gösterilmeli: tablo bu iki neden türü bilinerek yazıldı; bu, yeni neden bulduğunu göstermez. Çözen "playbook" diye yazılmalı, "ajan" değil.

Komut (uçbirimde sorar; değilse tek satır JSON okur):
```bash
PYTHONPATH=src .venv/bin/python -m trap
```

## Sınırlar ve kalan iş
1. Yalnız iki neden, tek şikâyet, tek proje düzeni. "İki neden birden" veya "neden yok" seçilemez.
2. **`runs/stageB/tests/full_run.sh` yeni test dosyasını tanımıyor ve "a test file is in no part" deyip durur.** `b` listesine `trap` eklenmeli; dosya bana ayrılmadığı için dokunmadım.
3. Tam takım yeni dosyalarla yeniden koşulmadı.
4. `run.py`, koşucunun özel `_settings` işlevini kullanıyor (arayüz motoru da öyle).
5. Aynı anda en çok 2 kopya kuralı koddan gelir (kurulum 1, kapı 2); tepe sayı ayrıca ölçülmedi.
6. README'ye bir şey eklenmedi.
