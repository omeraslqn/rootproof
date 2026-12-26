# `dondurma-2` ön kontrolü (26 Aralık 2026, 11.33-12.00 TSİ)

**Sonuç: KALDI.** Kodda, dünyalarda ve testlerde engel yok. İki küçük kayıt işi bitmeden etiket atılmamalı (E1, E2). İkisi de kod değiştirmez; yapılınca yeniden test gerekmez.

Denetçi bu işleri yapmadı. Gemini çağrılmadı, `.env` okunmadı, kod değiştirilmedi, commit yapılmadı. Aksi yazılmadıkça ÇALIŞTIRILDI. Kayıtlar: `runs/stageB/audit_onkontrol/`. Bu dosyada dünya ayrıntısı yoktur.

## Engeller
- **E1. Gövde kararı ve son kol denetimi commit edilmemiş.** `runs/stageB/rulings.json`, `docs/denetim/asamaB_kollar.md` ve `runs/stageB/audit_kollar/re6/` çalışma ağacında duruyor. Protokol bölüm 6: "Her karar hemen commit edilir." Bu dosya, `docs/ANA_KOSU_B.md` ve `runs/stageB/audit_onkontrol/` da etiketten önce girmeli; etiketten sonra `docs/` altında yalnız `DURUM.md` değişebilir.
- **E2. `docs/DURUM.md` ana koşu için yanlış komuta götürüyor.** Satır 46 "`--arms` kullanılmaz" diyor. Varsayılan kollar `k1 k2 k3 k4`; bu haliyle C (`k3b`) hiç koşmaz, yerine K2 ve K3 kota harcar. `plan` ile görüldü. Doğrusu: her komutta aynen `--arms k1 k3b k4`. Kuralın amacı (puanlayıcı denetimi, satır 204) kol kümesinin daraltılmamasıydı. Satır 46 `docs/ANA_KOSU_B.md`'ye bağlanmalı.

**Koşudan önce, kullanıcıya:** <private note removed>

## Liste
| Şart (protokol) | Sonuç | Kanıt |
|---|---|---|
| Karar 1, 2, 3 yazılı (10); karar 2 yazılı onay (7) | Tamam | Bölüm 10, OKUNDU. Kullanıcının kendi sözünü görmedim; yönetici kaydıdır |
| Üçüncü pilot onayı (3) | Tamam | `DURUM.md` satır 31, OKUNDU |
| Donacak kod | Tamam | `e4a3d98` sonrası `src`, `tests`, `scripts` farkı boş; yalnız `runs/`, `docs/`, kota defteri değişmiş |
| T, `dondurma-1` ile aynı (3) | Tamam | `k1.py` farkı boş |
| T eski dünyalarda 5/5 (7) | Tamam | `audit_kollar/re5/k1_check/` kayıtlarını `truth.json` ile karşılaştırdım: hüküm 5/5 doğru. Koşuyu yinelemedim |
| 8 dünya (2) | Tamam | `count.txt`: cevap 8, kayıtlı dünya 8, kimlikler aynı, eskilerle ortak 0 |
| Dağılım (2) | Tamam | Dış kesin 5 (2 YAZILIM HATASI, 3 YANLIŞ AYAR), iç 1, KANITLANMADI 2 (ikisi de dış) |
| 7 kök neden (5) | Tamam | Betikle 7, eksik alan 0 |
| Kapalı çare listesi, sahte çare, `probe`, `facts` (2) | Tamam | Liste 6 kesin dünyada dolu, 2 KANITLANMADI'da boş; sahte çare 8/8; `probe` 8/8; `facts` 8/8 |
| `check-truth` | Tamam | `valid: 8 worlds`, SHA-256 `341fc91a...` |
| Son kapıyla yeniden ölçüm (2) | Tamam | `4a895ca` ile ölçüldü (OKUNDU, `DENETIM.md` bölüm 9: 342 karar, doğru çare 3/3, sahte 0/24). `src/gate`, `src/core`, `src/worlds`, `src/vikunja_env` o commit'ten beri değişmedi (`git diff`). Dünya testleri 23/23 donacak kodda geçti. Kapı kararlarını yeniden koşmadım |
| Yeni dünyalarda model koşusu yok | Tamam | Defterde 0 istek, `runs/` altında 0 model klasörü |
| Üçüncü pilot (3) | Tamam | `pilot3.txt`: 10/10 bitti, kod `e4a3d98`, temiz ağaç; 91 istek (sınır 130), defter = `llm.jsonl` = 91; iz 10/10, hedef `cloud` |
| Kod özetleri | Tamam | Pilot 3 `frozen.json` ile şimdiki kod aynı. Motor `d0741a2f7f80`; kollar `e4ac868d4f58`; istemler k1 `14516e3f5238`, k3b `72466273823b`, k4 `e05ba00d153c` |
| Gövde kararı (6) | Karar var, commit yok (E1) | `met: true`, 6/6 dolu gövde; `bodies.txt` OKUNDU, uyuşuyor. Dosya gerçek cevap dosyasıyla hatasız okundu |
| Testler | Tamam | 313 + 109 + 571 = 993, çıkış 0; üç günlüğün başında `e4a3d98` ve temiz ağaç; toplanan test 993. Kaynak dosyaların son değişimi 10.33, test 11.17. Tamamını yeniden koşmadım; ilgili 101 + 89 testi koştum, hepsi geçti |
| Kollar ve ayarlar (3, 4) | Tamam | k4: 10 deney, 2 öneri, 25 çağrı; k3b: 0 / 2 / 6; ikisinde 4 biçim hakkı; k1 çağrı 0. Yönlendirici varsayılan açık |
| Kol başına 24 yuva, sıra | Tamam | 72 yuva; tekrar en dışta, sonra dünya, sonra k1, k3b, k4. T bir kez koşup paylaşılıyor |
| Model ve sınırlar (4) | Tamam | `gemini-3.5-flash-lite`, `medium`; günde 480, dakikada 12 istek, 200.000 token. Modele rastgelelik tohumu verilmiyor (protokol de istemiyor); veri tohumu özetle kaydediliyor |
| Kapanış kilidi, kör ekran, `interim` | Tamam | Seçilen 101 test geçti (`tests.txt`); kod dünya kümesinden bağımsız, `heldout` için ayrı yol yok (OKUNDU) |
| Kuru `plan` | Tamam | `plan.txt`; tur başına en çok 248, üç turda 744 çağrı; model çağrısı yok, klasör açılmadı |

## Denetimlerin son hükmü
Aşama 0, 1, 2 (kapı, `bf73e33`), 3, 4, 5, protokol (sürüm 7), kollar (beşinci) ve yeni dünyalar (bölüm 9): **GEÇTİ**. Kollar altıncı denetimi donmaya engel görmüyor.

Son hükmü KALDI görünen veya arada kalan yerler:
- **`asamaB_puanlayici.md`, son hüküm KALDI (K1, hesap projesi kimliği).** `c4f7a9e` ile maskelenmiş. İzlenen ve yeni 6942 dosyayı taradım: o alanlarda bulut hesabı kimliği kalmamış, anahtara benzeyen metin 0. Kalanlar rastgele `project_version_id` ve yerel sunucunun kimlikleri. **Kapandı.** Git geçmişindeki kimlikler donmayı değil, GitHub'a göndermeyi engeller.
- **`tasarim.md`, KALDI (23 Aralık).** Kapı yazılmadan önceki tasarımdı; aynı konu `asama2_kapi.md` içinde denetlenip kapanmış (OKUNDU).
- **`kapi_genel_bosluk.md`** hüküm değil bulgudur; `FACTS` denetimiyle giderildi, `asama2_kapi.md` GEÇTİ.
- **K16 metni beşinci denetimden sonra değişti.** Denetim 10.26.05 halini okudu, `evidence.py` ve `tools.py` 10.33.29'da değişti. `0003551` ile `e4a3d98` arasındaki farkın tamamını okudum: cümle artık "aynı adımlar, aynı sırayla" diyor ve davranışla uyuşuyor; `test_evidence.py` 89/89. **Kapandı.** Ara sürüm saklanmadığı için 10.26 ile 10.33 arasında yalnız bu metnin değiştiğini kanıtlayamam. Altıncı denetimin açıklama listesindeki K16 satırı artık eski.
- **K14** `pilot2/TRIAGE.md` içinde "bilinen" olarak düzeltilmiş.
- Sürüm 7 denetiminden sonra protokol bölüm 3'e yalnız Ü'yü iyileştiren düzeltmelerin açıklaması eklendi (`e4a3d98`). Eşik ve kural değişmedi; okudum, sorun yok.

## Kota
Bugün 91 kullanıldı, 388 kaldı (gün 11.00'de döner).

| Durum | Hesap | Süre |
|---|---|---|
| Beklenen (505; tur başına 168) | 1. tur sonunda 259, 2. turda 427: ikisi bugüne sığabilir | 2 kota günü |
| Tavan (984; tur başına 328) | 1. tur sonunda 419: sığar; 2. tur bugün bitmez | 3 kota günü |

Birinci tur en kötü durumda da bugüne sığar. Bugün başlanırsa beklenen bitiş 27 Aralık, en kötü 28 Aralık (hesap; kolların yeni dünyalardaki gerçek harcaması TAHMİN). Protokolün hedefi 28 Aralık'tır; erken donmayı yasaklayan kural bulmadım.

## `DURUM.md` içinde eskimiş satırlar (engel değil, etiketten sonra da düzeltilebilir)
Satır 3 (tarih 23.12), 5 ("karar bekleniyor"), 27 ("sürüm 5"), 33 ("ARA RAPOR"), 34 ("yarıda"), 36 ("canlı pilot sürüyor"), 40 (927/927), 43 (pilot hâlâ sırada). 33 ve 34, satır 38 ile çelişiyor.

## Küçük notlar
- `truth.py` 6 dünyalık dosyayı da kabul ediyor. Sayım bu yüzden elle yapıldı: 8.
- 25 Aralık 11.26'dan kalma iki sahipsiz Vikunja süreci çalışıyor (PID 2551, 2574). Benim değil, durdurmadım; testler onlarla birlikte geçti. Kapatma kararı yöneticinin.
- Sahte çareler ana grupta donacak kodla yeniden koşulmalı; önceki 0/24 ana sayıma girmez (`docs/ANA_KOSU_B.md` bölüm 1).
- `count.py` ve `pilot3.py` ilk denemede benim betik hatalarımla durdu, düzeltildi.
- Kopya: testlerim sırasında sayaç 3 gösterdi; ikisi yukarıdaki süreçler, benimki en çok 1.

## Doğrulanmadı
Kullanıcı onaylarının özgün sözü; Google ekranındaki gerçek kota sayacı (91 yalnız bizim defterimiz); 993 testin tamamı ve 342 kapı kararı (kayıttan okundu); ana koşu komutunun gerçek modelle `heldout` üzerinde çalışması (sonuç açmamak için denenmedi).

## GEÇTİ olması için
1. E2'yi düzelt. 2. E1'deki dosyaları commit et. 3. `git diff --quiet e4a3d98 -- src tests scripts` boşsa `dondurma-2` atılabilir.

---

# Yeniden kontrol (26 Aralık 2026, commit `2a4bc06`)

**Sonuç: GEÇTİ.** Yalnız iki engel ve ağacın durumu kontrol edildi (ÇALIŞTIRILDI).
- **E1 kapandı:** `rulings.json` (`met: true`), `asamaB_kollar.md`, `re6/`, `audit_onkontrol/`, `ANA_KOSU_B.md` ve bu dosya commit'te.
- **E2 kapandı:** `DURUM.md` satır 46 artık `--arms k1 k3b k4` diyor ve `docs/ANA_KOSU_B.md`'ye bağlanıyor.
- `git status --porcelain` boştu; `git diff --quiet e4a3d98 -- src tests scripts` farksız; `e4a3d98` sonrası yalnız `runs/` ve `docs/` değişmiş.

Bu ek, ağaçtaki tek yeni değişikliktir; `dondurma-2` etiketinden önce commit edilmeli.
