# Arayüz (26 Aralık 2026)

Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Commit yapılmadı.

## Başlatma
```bash
PYTHONPATH=src .venv/bin/python -m ui     # http://127.0.0.1:8765, --port N ile başka kapı, Ctrl-C ile durur
.venv/bin/python -m pytest tests/test_ui.py
```
Yeni bağımlılık yok. Kod `src/ui/`: `server.py` (sunucu), `view.py` (kayıttan ekrana), `worker.py` (koşuyu bekleyen ve temizleyen süreç), `engine.py` (gerçek koşu), `static/`. Motorda yalnız `src/runner/reply.py` metni değişti (2. tur).

## Nasıl çalışıyor
- Koşu, `runner run`'ın yönlendiricisi açık hâlidir. Tek fark: kapı aynı anda en çok 2 kopya çalıştırır. Aynı anda tek koşu.
- Koşular `runs/ui/live/` altında, onaylar `runs/ui/approvals.jsonl` içinde. Kota ortak günlükten sayılır.
- Her adım `events.jsonl`, `gate.jsonl` ve `trace_checks.jsonl` dosyalarından okunur. Modelin yanıt taslağı tarayıcıya hiç gönderilmez.
- 54 eski koşu tekrar oynatılabilir: Aşama B'nin 24, Aşama 4'ün 30 koşusu; seçme yapılmadı, kötü sonuçlar da listede. Hep "Recording" yazar.
- Ajanlı koşu 30 istek ayırır. Kota yetmezse seçenek kapanır ve nedeni yazar.
- Yalnız 127.0.0.1. Başlatma, durdurma ve onay, sayfanın kendi kaynağından (Origin) gelmezse geri çevrilir. Sunucu `.env` okumaz; onu yalnız ajanlı koşunun süreci okur.

## Denenenler
| Ne | Etiket | Kayıt |
|---|---|---|
| Kayıttan oynatma, 54 kayıt sonuç dosyasıyla aynı | ÇALIŞTIRILDI | `tests/test_ui.py` |
| Modelsiz canlı koşu, tarayıcıda | ÇALIŞTIRILDI | `runs/ui/live/ui-20261226T121015Z-case-hzmo/` |
| Durdurma: koşu "interrupted", kopya kalmadı | ÇALIŞTIRILDI, API'den | `runs/ui/live/ui-20261226T121039Z-case-dmfo/` |
| Ajanlı canlı koşu, tarayıcıda: 10 istek, 51,4 s, iz Future AGI Cloud'dan geri okundu | ÇALIŞTIRILDI, 1 koşu | `runs/ui/live/ui-20261226T121152Z-case-wmgo/` |
| Klavyeyle oynatma ve onay | ÇALIŞTIRILDI, geçici klasörde | kayıt tutulmadı |
| Kota biterken ajanın başlamaması | ÇALIŞTIRILDI, testte kurulmuş kayıtla | `tests/test_ui.py` |
| Koşu ortasında kota bitmesi, model hizmeti hatası | canlı denenmedi | - |

Bu canlı koşular test sonucu değildir ve ölçülen sayılara katılmaz.

Ekran görüntüleri `runs/ui/screens/`: `round2_1920_*` güncel tasarım, 1920x1080 (ayrı Chrome, başsız): canlı playbook koşusu bitmiş, kayıtlı ajan koşusu, NOT PROVEN, kapının reddi. Diğer dosyalar 1. turdan kalma eski tasarımdır.

## 2. tur: anlaşılırlık (26 Aralık)
Model çağrısı yapılmadı. Hepsi ÇALIŞTIRILDI.
- Vaka seçicide kısa başlık ve yanında kimlik. Başlıklar `server.py` içindeki `TITLES`; elle yazıldı, neden söylemez.
- Her adım: ne yapıldı, ne oldu. Yollar, uzun nedenler, token ve ham kayıt "Details" altında. Değişiklik, araç kutusunun ölçtüğü farktan yazılır; adlar kayıttaki yanıtlardan gelir. Geri çevrilen istekler tek satırla görünür.
- Koşarken "Now:" satırı ve son adım görünür kalır; okuyan kişi "Details" açarsa kaydırma durur. Bitince üstte yolun özeti, sağda hükmün başı görünür.
- Rakip çare cümlesi ölçülen kopyalardan yazılır, örneğin "the problem went away, but ...".
- Kapının ajana söylemediği retler (54 kayıtta 4 tane) nedenini tek satırda açıklar.
- `src/runner/reply.py`: kural cümlesi kalktı. Yeni değer artık adıyla yazılır (süzgeç seçenekleri, sütun adları). Serbest metin yine yazılmaz; o durumda "it is in the reviewer's record" kalır. Hüküm, kapı ve sayım aynı. Eski kayıtlardaki yanıtlar eski metinle durur; yalnız yeni koşular yeni metni alır.

| Ne | Kayıt |
|---|---|
| Canlı playbook koşusu, uygulama içi tarayıcıda | `runs/ui/live/ui-20261226T122450Z-case-hzmo/` |
| Canlı playbook koşuları, görüntü için başsız Chrome'da izlendi | `runs/ui/live/ui-20261226T122531Z-case-hzmo/`, `runs/ui/live/ui-20261226T122628Z-case-hzmo/` |
| `tests/test_ui.py` 22, `tests/test_reply.py` ile `tests/test_runner.py` 117 geçti; sızıntı testleri geçti | kayıt tutulmadı |

## 3. tur: denetimin altı bulgusu (26 Aralık)
Gemini ve Future AGI çağrısı yok. Hepsi ÇALIŞTIRILDI; testler `tests/test_ui.py` içinde.
1. **Durdurulan koşu:** durum "Stopped", metin "Stopped by a person. The run was not finished...". Teknik arıza, kota ve model hizmeti ayrı cümlelerdir.
2. **Karardan önce duran veya çöken koşu:** hüküm ve onaylanacak yanıt yok. Playbook'un sonucu, istenen koşu ajanlıysa tek başına sayılmaz; tek istisna kotanın ajanı hiç başlatmamasıdır ve sayfa bunu yazar.
3. **Durdurma:** istek artık koşu klasöründe bir dosyadır (`stop.json`), yinelemek bir şey değiştirmez. Motor tek SIGINT alır; 20 sn içinde bitmezse zorla kapatılır. Motor ve kopyaları tek süreç grubudur: `worker.py` grubun tümünü öldürür, bitmesini bekler, geçici klasörü siler, sonra sonucu yazar. `worker.py` öldürülürse motor bunu fark edip grubu kapatır. 40 yinelemeli durdurmada artık süreç ve klasör 0: `runs/ui/tests/stops_40.txt`.
4. **Yarıda kesilen model çağrısı** "The model call was interrupted" yazar.
5. **İz:** sunucunun yanıtı `trace_export.jsonl` dosyasına yazılır. "Sent" yalnız bütün parçalar kabul edildiyse; hiçbiri edilmediyse "Not delivered".
6. **Tam takım:** `ui`, `runs/stageB/tests/full_run.sh` b bölümünde. Playbook koşusu `.env` okumaz. Yalıtılmış tam takım: 1036 geçti, kalan 0, en çok 4 kopya (`runs/stageB/tests/full_summary_20261226T131207Z.txt`).

Benzetim (`tests/ui_fake_engine.py`: gerçek motor, bu bilgisayarda sahte model ve iz sunucusu): koşu ortasında HTTP 429, model yanıtlarken durdurma, kapalı ve kabul eden iz sunucusu.

Küçük noktalar: model beklenirken süre yazıyor; uzun hata metni başlığa girmiyor; durdurma notu kalmıyor; dar ekranda başlatınca adımlara kayıyor; yarıda kalan koşular listede; "did nothing wrong" kalktı; yanıtta bilinmeyen sütun "another column"; SYMPTOM_BEFORE iki nedeni ayırıyor; README satırı güncellendi.

Durdurma tarayıcıda da denendi: `runs/ui/live/ui-20261226T131138Z-case-dmfo/`.

## Eksikler
1. **Serbest metin şikâyet yok.** 13 hazır vaka var; kapı her vakada elle yazılmış ölçüm ister. Sayfa bunu söylüyor.
2. Ajanlı canlı koşu yeni tasarımla gerçek modelle denenmedi (kota).
3. İz için bağlantı yok, yalnız kimlik ve durum var; pano adresinin biçimi doğrulanmadı.
4. Yabancı süreçlere dokunulmadığı bir deneme kopyasıyla görüldü (kayıt tutulmadı). Onayda ad doğrulanmaz, "geri çevir" düğmesi yok.
5. `worker.py` ile motor aynı anda SIGKILL alırsa kopyaları kapatacak kimse kalmaz; denetçi denedi: 2 denemenin 2'sinde kopya açık kaldı (docs/denetim/arayuz.md), bilinen sınır.
6. 3. turun bağımsız denetimi yapılmadı.
