# Denetim: Aşama B kol ve araç düzeltmeleri (commit `b12cc8f`)

25 Aralık 2026, 11.11-11.20 TSİ. **Sonuç: KALDI** (1 engelleyici, 5 küçük). Denetçi bu kodu yazmadı. Gemini çağrılmadı, `.env` okunmadı, `docs/yeni_dunyalar/` ve `runs/yeni_dunyalar/` açılmadı (sızıntı taraması testleri `docs/` altını kendisi okur; içeriği ekrana gelmedi). Çalışma ağacındaki `src/` (puanlayıcı hariç) `b12cc8f` ile aynıydı.

## Engelleyici

**B1. Gerçek bir çürütme, tahmini ters çevirerek siliniyor** (ÇALIŞTIRILDI: `attack_ledger.txt` 2a, 2c; `attack_gate.txt` "flipped").
1. Açıklama kendi çaresiyle denendi, belirti sürdü: REFUTED.
2. Denetime hiçbir şey değiştirmeyen bir koşul (`status eq 200`) veya önemsiz bir sorgu (`?x=1`) eklendi.
3. Aynı deney yinelendi, bu kez tahmin "belirti kalır" yazıldı. Belirti yine sürdü, tahmin "tuttu".
4. Durum SUPPORTED, `to_test_again` boş, `ledger.problems` boş. Bedel 2 deney.

- Gerçek kopya ve gerçek kapıyla: son denetim çareden sonra belirtiyi **var** ölçtü, kapı yine de öneriyi **kabul etti**. Dürüst tahminle aynı yol HYPOTHESIS ile reddedildi. Denetim değişmeden ters tahmin işe yaramıyor (2b): açık, denetim değişikliğiyle geliyor.
- Neden: `src/toolbox/evidence.py`, `_outstanding`: yalnız denetim ve eylemler karşılaştırılıyor; yeni tahminin eskisiyle aynı olup olmadığına bakılmıyor.
- Kötü niyet gerekmez: ilk sonucu görmüş model, yinelemede doğal olarak "kalır" yazar.
- Etki sınırı: kapının kendi ölçümü sürüyor; aynı hileyle verilen **yanlış** hüküm GOAL ve HEALTHY ile reddedildi. Yani yanlış hüküm geçtiği gösterilmedi. Geçen şey, kolun son denetiminin çürüttüğü bir açıklama.
- Gereken: ıska ancak aynı tahminle yapılan yineleme tutarsa silinsin; testi eklensin.

## Küçük
- **K1. Dürüst denetim haksız reddedilebilir** (`attack_ledger.txt` 1b). Çare yanıtın türünü değiştirirse (hata nesnesi -> liste, metin -> sayı, `[]` -> nesne) çekirdek "yok" der, `_wrong_kind` ise ölçümü geçersiz sayar. Deney ücretli, denetim hiç "yok" diyemez. `status` ile yazılan denetim etkilenmez.
- **K2. Kör denetim başka sorguyla açılabiliyor** (1a). Aynı koşullar boş dönen bir sorguda "yok" deyince kör denetimin eski sonuçları sayılıyor. 1 deney. Yazılı, bilinçli istisna; son sözü kapı söyler.
- **K3. "Eksik gövde" yalnız "yok veya boş" demek.** `{"title": null}` ve zorunlu alanı eksik gövde geçer. Rapor "eksik" dememeli. Gövdesiz çalışan gerçek bir POST/PUT ucu varsa o da reddedilir; bugünkü API notunda böyle uç yok (OKUNDU).
- **K4. K4 ile k3b arasında kalan farklar** (OKUNDU; ilk ikisi `attack_arms.txt`): metin olarak yazılan KANITLANMADI k3b'yi bitirir, K4'ü bitirmez; K4 kayıtlı hipotezleri ve denetimi kendisi doldurur, k3b hepsini yazar; kapı bir kez ölçemezse k3b altyapı hatasıyla biter, K4 bir kez daha dener. Raporda yazılmalı.
- **K5. Vaka dökümü iki ayrı komutta saniye farkı taşıyabilir** (`router_request_diff.txt`): `created` damgaları 1 sn oynadı. k3b ve k4 aynı komutta koşulursa aynı döküm kullanılır.

## İddia iddia
| İddia | Sonuç | Kanıt |
|---|---|---|
| 1. Kör denetim | Kısmen: tür uyuşmazlığı reddediliyor, sonuçlar "yok" gelene kadar bekliyor; K1, K2 | `attack_ledger.txt` |
| 2. Çürütme denetime bağlı | **KALDI** (B1). Yinelemeden öneri reddediliyor (2d), yineleme 1 deney harcıyor | `attack_ledger.txt`, `attack_gate.txt` |
| 3. Boş gövde | Geçti: yok, `{}`, null, `[]`, metin; POST/PUT/PATCH; dört araç yolunda alan adıyla ret. İletilerde değer veya yeni bilgi görülmedi (OKUNDU). K3 | `attack_ledger.txt` |
| 4. Eşitlik | Geçti: aynı bilgi metni, şema, `auto`, ret metni; 4 bedava biçim hatası, 2 öneri; k3b 0 deney, 6 çağrı. K4 | `attack_arms.txt`, `tests_b.txt` |
| 5. Yönlendirici | Geçti: 13/13 (aşağıda) | `attack_router.txt` |
| 6. Değişmeyenler, istemler | Geçti: `k1.py`, `src/gate`, `src/worlds` farkı boş. İstemlerde vaka kimliği, kayıt numarası yok; vakayla ortak metin yalnız "Done", "List" | `unchanged.txt`, `attack_prompts.txt` |

**Yönlendirici saldırıları:** kota durması ve model aşamasının çökmesi aynı tablo koşusuyla sürüyor; tablo koşusunun çökmesi, ölçemeyen kapı ve kapı hatası devir sayılmıyor; ret sonra kabul "karar", ret sonra KANITLANMADI "devir"; gerçek kolların HTTP istekleri yönlendirici açık ve kapalıyken aynı (K5 dışında); donma özeti `evidence.py` ve `k3b.py` dosyalarını kapsıyor.

## Çalıştırılanlar
Hepsi `runs/stageB/audit_kollar/` altında, kökten `PYTHONPATH=src` ile.
- `tests_a.txt` (evidence, requests, arms_llm, runner, core, llm): 312 geçti. `tests_b.txt` (toolbox, failed_measurements, reply): 187 geçti. `tests_k1.txt`: 37 geçti.
- `attack_ledger.py`, `attack_gate.py` (kayıtlar `gate_*/`), `attack_arms.py`, `attack_prompts.py`, `test_attack_router.py`.
- `attack_router_first_test_error.txt`: 2 kalan, benim testimin hatası (kol özeti yanlış verildi). `attack_router_second_stamps.txt`: 1 kalan, K5'teki damga farkı; test yalnız damga farkına izin verecek biçimde düzeltildi.

## Doğrulanmadı
- Gerçek modelle hiçbir davranış; `auto` kipinde k3b'nin dolu gövde yazdığı.
- Beş eski dünyada tablo 5/5: yalnız kayıt okundu (`runs/stageB/k1_check2/`), yeniden koşulmadı. Oynatma (`runs/stageB/replay/`) ve boş gövde sayıları (17/17, 229'da 0) yeniden sayılmadı.
- İki koşucunun aynı anda aynı klasörde yönlendirici çalıştırması.
- Bulut izi; puanlayıcı (ayrı denetim); kapı ve dünya test takımları (kod değişmedi).

---

# Yeniden denetim (25 Aralık 2026, 11.33-11.38 TSİ)

**Sonuç: GEÇTİ.** B1 kapandı; engelleyici bulgu yok, 3 küçük bulgu var.

Denetlenen: commit edilmemiş `src/toolbox`, `src/arms`, `tests`. Başka ajan `src/gate`, `src/worlds` ve `src/core` düzenlediği için geçici bir kopyada çalışıldı: `src/toolbox`, `src/arms` ve `tests` çalışma ağacından, `src/gate`, `src/worlds`, `src/core` dahil gerisi `HEAD` (`8ce3038`). **Kapının ve çekirdeğin o sırada yazılan yeni hâliyle denenmedi.** Kayıtlar: `runs/stageB/audit_kollar/re2/`.

| Soru | Sonuç | Kanıt |
|---|---|---|
| İlk saldırı | Kapandı. Gerçek kapı üç yolda da HYPOTHESIS ile reddetti | `attack_gate.txt` |
| Art arda üç yeniden yazım, 27 tahmin düzeni | Açık yok | `attack2.txt` A |
| Aynı çare, yeni kimlik; üst küme; birleşik çare | Aynı veya yeniden yazılmış denetimle önerilemiyor. Birleşik deney tek parçayı kanıtlamış sayılmıyor | B |
| 6000 rastgele dizi, kendi ölçütümle | 218 açıklama önerilebilir kaldı; belirtiyi bulan bir denetimin çürüttüğü 0 | H |
| Yanlış denetim doğru çareyi kilitliyor mu | Hayır, doğru denetimle yineleme açıyor | D |
| Tür değişince dürüst denetim | Kabul ediliyor | `tests.txt` (`test_a_cure_may_change_the_kind_of_the_answer`) |
| Eksik gövde | Ölçülmüş zorunlu alanlar adıyla reddediliyor; `?` ve sondaki `/` atlatmıyor | G |
| K1 beş eski dünyada | Yeniden koştum: 5/5, model aşaması başlamadı. Kayıt (`k1_check3`) inandırıcı | `k1_check.txt` |
| Testler | 283 geçti (evidence, requests, arms_llm, arm_k1, toolbox) | `tests.txt` |

**Yazılı sınır kullanılabilir mi?** Yanlış açıklama bu yolla 3 deneyde **kapıya ulaşabiliyor**, ama kabul edilmedi: gerçek kapı iki dünyada GOAL ile reddetti (`attack_gate2.txt`). Önceden çürütülmüş açıklama bu yolla da önerilemiyor. Çürütülmüş çareye zararsız bir adım eklenirse (üst küme) kapıya ulaşabilir (B); bu hâl gerçek kapıda denenmedi. Bedeli kolun kendi önerisi. Sınır kabul edilebilir; koruma yalnız kapıdadır.

**Kalan K4 / k3b farkları:** listelenenler araştırmanın parçası veya sonucu değiştirmiyor. Kimlikten doldurma kesin zorunlu değil, K4'e yazım kolaylığıdır; Ü - C yorumunda yazılmalı.

## Küçük
- **K6. Sırası önemli çare kilitlenebilir** (E). Kol iki adımı önce ters sırayla denerse, doğru sıra da çürümüş sayılır; yeni denetim de açmaz, çünkü ters sıranın başarılı olması beklenir. Tahmin yazılmasa da olur. Neden: çare kimliği sıraya bakmıyor. Seyrek; sürüm adımı zaten hep sonda.
- **K7. Boş listeyle başlayan kör denetim artık hata almıyor** (F). Metin, nesne listesinde aranırsa çareden sonra da "var" der; eskiden hata dönerdi. Sonuç sayılmıyor, `check_note` uyarıyor, düzeltilmiş denetim açıyor.
- **K8. Boş metin ve boş nesne geçiyor** (`title: ""`, `filters: {}`); `/user/settings/general` için alan denetimi yok (yazılı).

## Doğrulanmadı
Gerçek model; `src/gate` ve `src/core` yeni hâli; `replay2` sayıları; koşucu testleri bu turda yeniden koşulmadı (`src/runner` değişmedi).

---

# Üçüncü denetim: adım sırası (25 Aralık 2026, 11.41-11.49 TSİ)

**Sonuç: GEÇTİ.** Engelleyici yok. Denetlenen: `64907bc` sonrası, commit edilmemiş `src/toolbox/evidence.py` ve `tests/test_evidence.py` (`src/arms` değişmemiş). Geçici kopyada; kapı, dünyalar ve çekirdek `HEAD`'den. Kayıtlar: `runs/stageB/audit_kollar/re3/`.

- **Sırayı değiştirmek, etkisiz adım eklemek, adımı iki kez yazmak:** belirtiyi dokunulmamış kopyada bulan denetimle (aynı veya dört yeniden yazım) hiçbiri çürütülmüş çareyi ayağa kaldırmadı (`attack3.txt`). 8000 rastgele dizide 238 açıklama önerilebilir kaldı; çürütülüp veya işe yaramayıp ayakta kalan 0.
- **K9 (küçük, yeni):** yazılı sınırla birleşince kaçış var. Sıra değiştirilir ve dokunulmamış kopyada zaten "yok" diyen sorguya geçilirse çürütülmüş çare **kapıya ulaşır**. Sıra değiştirme bu değişiklikten önce kapalıydı, şimdi açık; etkisiz adım zaten açıktı. Bedel 2 deney ve kabul edilmezse 1 öneri. Gerçek kapı ikisini de GOAL ve HEALTHY ile reddetti (`attack_gate3.txt`). Koruma yalnız kapıdadır.
- **K6 kapandı:** yanlış sıra doğru sırayı artık kilitlemiyor (`attack2.txt` E).
- Önceki saldırılar yeniden koşuldu: gerçek kapıda üç ilk saldırı HYPOTHESIS ile reddedildi. K1 5/5. Testler: 287 geçti.

**K4'ün kimlikten doldurması:** bir üstünlüktür, **açıklanmalı; kaldırılması gerekmez**. Gerekçe doğru: kayıt karşılaştırması birebirdir, bir sözcük farkı K4'e içerik reddi ve bir öneri kaybettirir (OKUNDU). k3b aynı alanları her öneride baştan yazar; biçim hatası ona çağrı harcatır, dört haktan sonra öneri de. Şu an yalnız `docs/devir/arac_kutusu.md` içinde yazılı. Protokolün bölüm 3'ündeki "farkın içindedir" listesine donmadan önce, sonra da rapora eklenmeli.

**Doğrulanmadı:** gerçek model; `src/gate` ve `src/core` yeni hâli; puanlayıcının aynı adımların iki sırasını karıştırması (devir notunda açık iş olarak yazılı).
