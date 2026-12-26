# Arayüz (26 Aralık 2026)

Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Commit yapılmadı.

## Başlatma
```bash
PYTHONPATH=src .venv/bin/python -m ui     # http://127.0.0.1:8765, --port N ile başka kapı, Ctrl-C ile durur
.venv/bin/python -m pytest tests/test_ui.py
```
Yeni bağımlılık yok. Kod `src/ui/`: `server.py` (sunucu), `view.py` (kayıttan ekrana), `worker.py` (gerçek koşu, ayrı süreç), `static/`. Motor klasörlerine dokunulmadı.

## Nasıl çalışıyor
- Koşu, `runner run`'ın yönlendiricisi açık hâlidir. Tek fark: kapı aynı anda en çok 2 kopya çalıştırır. Aynı anda tek koşu.
- Koşular `runs/ui/live/` altında, onaylar `runs/ui/approvals.jsonl` içinde. Kota ortak günlükten sayılır.
- Her adım `events.jsonl`, `gate.jsonl` ve `trace_checks.jsonl` dosyalarından okunur. Modelin yanıt taslağı tarayıcıya hiç gönderilmez.
- 54 eski koşu tekrar oynatılabilir: Aşama B'nin 24, Aşama 4'ün 30 koşusu; seçme yapılmadı, kötü sonuçlar da listede. Hep "Recording" yazar.
- Ajanlı koşu 30 istek ayırır. Kota yetmezse seçenek kapanır ve nedeni yazar.
- Yalnız 127.0.0.1. Başlatma, durdurma ve onay, sayfanın kendi kaynağından (Origin) gelmezse geri çevrilir. Sunucu `.env` okumaz; onu yalnız koşu süreci okur.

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

Ekran görüntüleri `runs/ui/screens/`: `full_1920_*` 1920x1080 (ayrı Chrome, başsız); `live_*` uygulama içi tarayıcıda 1920x1080 görünümden, dosya 1280x720; `small_390_*` 390 genişlik.

## Eksikler
1. **Serbest metin şikâyet yok.** 13 hazır vaka var; kapı her vakada elle yazılmış ölçüm ister. Sayfa bunu söylüyor.
2. **Yanıt metni** (`src/runner/reply.py`, dokunulmadı): "The rule you ran into stayed the same" kural içermeyen vakada da yazılıyor. En küçük öneri: "The application's own rules were still enforced."
3. **Yanıtta yeni değer eksik kalabiliyor:** "the new value is in the record of the reviewer". Onaylayan değeri "Fix that was tested" tablosunda görüyor, müşteri görmüyor.
4. **Kanca önerisi:** `worker.py`, `runner.__main__` içindeki `_settings` ve `_environment` adlarını kullanıyor. En küçük değişiklik: alt çizgileri kaldırmak ve `_settings`'e `gate_workers=3` parametresi eklemek.
5. İz için bağlantı yok, yalnız kimlik ve geri okuma durumu var; pano adresinin biçimi doğrulanmadı.
6. Onayda ad doğrulanmaz, "geri çevir" düğmesi yok.
7. README'de "There is no user interface yet" cümlesi ve başlatma komutu güncellenmeli.
8. Bağımsız denetim yapılmadı. Tam test takımı yeniden koşulmadı.
