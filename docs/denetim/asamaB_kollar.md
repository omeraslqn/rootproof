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

---

# Dördüncü denetim: yankı kuralı (26 Aralık 2026, 09.38-09.48 TSİ)

**Sonuç: GEÇTİ.** Donmayı engelleyen bulgu yok; 4 küçük bulgu var, K10 ve K11 açıklanmalı (K10 düzeltilebilir de). Denetlenen: `bf2772c` üstünde commit edilmemiş `src/toolbox`, `src/arms/k4.py`, `tests`. Kayıtlar: `runs/stageB/audit_kollar/re4/`. Model çağrılmadı.

## 1. Saldırılar
- **Gerçek çürütmeden kaçış yok.** 6000 rastgele dizi, üç uydurma dünya, kuralla ve kuralsız: kuralla yeni önerilebilen açıklama 0 (`attack.txt` D). Önceki sıra, yeniden yazım ve etkisiz adım saldırıları aynı sonucu verdi (`attack3.txt`); gerçek kapı önceki saldırıların hepsini reddetti (`attack_gate*.txt`).
- **K10 (küçük): doğru açıklama hâlâ yanlış REFUTED olabiliyor.** Eylem değeri yazmak yerine **alanı gövdeden çıkarırsa** sunucu onu sıfırlar; denetim "yok" der, kural bunu yankı saymaz. Pilotun denetimiyle gerçek kopyada: `limit: 0` yazınca doğru açıklama OPEN ve uyarı var; `limit` yazılmayınca REFUTED ve uyarı yok (`attack_omit.txt`). Aynı boşluk: `"0"`/`0`, `0.0`/`0`, başka yazılmış tarih, iki nesneyi ayrı koşullarla okuyan denetim, silme ve ekleme (`attack.txt` A). HEAD'den kötü değil, kalıcı değil; ama kural pilot kusurunu yalnız kısmen kapatır. Devir notundaki sınırlar bunu açıkça saymıyor. Test de bunu bilinçli olarak yankı dışı tutuyor.
- **Kalıcı kilit:** iyi bir denetim sonradan gelirse yok; dürüst tahminli 3000 dizide doğru açıklama hepsinde önerilebilir oldu (D). Tek istisna yazılı sınır 3 (E): şikâyet yazılan alanın kendisiyse ve kanıtlı ama yanlış bir denetim çareyi önce çürüttüyse, o alanı okuyan denetim onu bir daha açamaz. HEAD'de açılıyordu. Kaçışı kapatmanın bedeli; seyrek (**K12**, küçük).

## 2. Yankı SUPPORTED verebiliyor (K11, küçük)
Asimetri gerçek: aynı yankı doğru açıklamayı çürütemez ama yanlış ayarı SUPPORTED ve **önerilebilir** yapar (B). Pilot qvte'de tam bu olmuştu ve durum yeni kuralla aynı: yanlış ayar SUPPORTED kalır. Donmayı engellemez:
- HEAD'de de vardı, kural onu artırmıyor.
- Pilotta kapı bu öneriyi VERDICT ile reddetti; kapı kolun denetimini hükümde kullanmıyor.
- Zararı Ü'ye: bir öneri. Yanlış hükmün ulaşmasına yol açmaz.
- Kapatmak, şikâyetin yazılan alanın kendisi olduğu doğru çareleri engellerdi.

Raporda "SUPPORTED, denetimin belirtiyi izlediğini göstermez" diye yazılmalı.

## 3. Genellik ve adalet
- Kural vaka, alan veya uç adı içermiyor; yalnız kolun kendi eylemi, değişen veri ve denetim yanıtı kullanılıyor. qvte'den doğdu, ama hzmo r3 kaydında da tetiklendi. Dünya bilgisi yok.
- Yeni metinler (K4 istemi, `check_symptom` açıklaması, `ONLY_ECHO`) neden, çare veya dünya ima etmiyor.
- k3b istemi, `propose_verdict` şeması, K2, K3 ve politika HEAD ile aynı özet (`texts_head.txt`, `texts_now.txt`). Değişen yalnız Ü'nün deney kaydı; C'de deney yok. Ü'ye yeni bilgi değil, kendi kaydının kusurunun kısmen giderilmesidir: haksız üstünlük görmedim. Ü - C farkına dahil olduğu yazılmalı.

## 4. Oynatma (`replay.txt`)
| Kayıt | Değişen |
|---|---|
| Pilot, 5 k3b | Deney yok, değişiklik yok |
| Pilot, 5 K4 | Yalnız qvte (e6, e7): doğru açıklama REFUTED yerine OPEN |
| Aşama 4, 15 K4 | qvte r1, r2, r3 ve hzmo r3 (e6): REFUTED yerine OPEN |

Hiçbir önerinin önerilebilirliği değişmedi; qvte r1'de yalnız ret nedeni metni değişti. Kural qvte'yi kazandırmaz, bu gösterilmedi. Oynatma kola gösterilen yanıtları kullanır.

## 5. Değişmeyenler ve testler
- `k1.py`, `k3b.py`, `common.py`, kapı, çekirdek, koşucu, dünyalar, protokol HEAD ile aynı; sınırlar ve eşikler değişmedi.
- `tests/test_arms_llm.py` HEAD ile bire bir aynı: geri alma tam. Başka beklenmeyen dosya değişikliği yok.
- K1 beş eski dünyada yeniden koşuldu: 5/5, model aşaması başlamadı. Testler: 357 + 172 geçti (`tests_a.txt`, `tests_b.txt`).
- **K13 (küçük):** `test_toolbox.py`de bir eski beklenti REFUTED'dan OPEN'a çevrildi, denetçi saldırısı testi başka denetime taşındı. İkisi de kuralın sonucu, gizleme değil.

## Doğrulanmadı
Gerçek modelin yeni metinlerle davranışı (ikinci pilot gerekir); saklı dünyalarda kuralın etkisi (açılmadı); `test_reply`, `test_llm`, kapı ve puanlayıcı testleri bu turda koşulmadı.

---

# Beşinci denetim: ikinci pilot düzeltmeleri (26 Aralık 2026, 10.24-10.36 TSİ)

**Sonuç: GEÇTİ.** Kodda engelleyen bulgu yok. Bir belge düzeltmesi (K14) "izle bulundu" iddiası kullanılmadan önce **zorunlu**; K15 ve K16 küçük. Denetlenen: `0003551` üstünde commit edilmemiş `src/toolbox`, `src/arms/k4.py`, `src/llm/tracing.py` (10.26.05 hali; 10.32'de aynıydı), `tests`, `TRIAGE.md` (10.29.48 hali). Kayıtlar: `runs/stageB/audit_kollar/re5/`. Gemini çağrılmadı. Aksi yazılmadıkça ÇALIŞTIRILDI.

## 1. Yeni metinler
- Neden, çare, dünya veya kapı gerekçesi ima eden yok (OKUNDU). `refuted_by` yalnız kolun tahmini ile kendi sonucunu, eksik anahtar iletisi yalnız kolun yazdığı anahtarı yineler. `stored_as` genel alan adı üretir (`project.position`, `bucket.position`); kapının ret iletisi zaten aynı adı kullanıyordu. Kolun kendi kopyasındaki değişikliği anlatır.
- **K16 (küçük): bir cümle her durumda doğru değil.** Reddin sonundaki "aynı hüküm ve çare" genellemesi, aynı adımları **başka sırayla** taşıyan kimlik için yanlış: `ab` REFUTED iken `ba` SUPPORTED (`texts_claims.txt`). Sıra farklıysa çare de farklı sayılırsa cümle savunulabilir; metin bunu söylemiyor. Ayrıca kol hiç tahmin yazmadan çaresi işe yaramazsa "expected absent" yazılır; bu, kuralın ima ettiği beklentidir, kolun yazdığı değil.
- Uzun sonuç kısaltılırken `refuted_by` 11 kimlikle de tam kaldı (`short.txt`); korunan alanlar listesinde olmadığı için güvence değildir.

## 2. Kaybolan alan "yok" sayılıyor
| Saldırı | Sonuç |
|---|---|
| 9000 rastgele dizi, eski ve yeni kural (`fuzz.txt`) | Eski kuralın verdiği hiçbir "var/yok" değişmedi (0). Eskiden REFUTED olup kurtulan açıklama 0 |
| 9000 dizi, yalnız dürüst tahmin (`fuzz2.txt`) | Doğru açıklamanın REFUTED olduğu adım 1717 ve 1717: artış yok; önerilebilirliği hiç kaybolmadı |
| Yazım hatalı yol, dokunulmamış kopya, gerçek araç | Geri çevrildi, ücretsiz |
| Nesne silindi, yanıt 404 | Sonuç null; hata yanıtı çare sayılmıyor |
| Eski saldırılar (`attack`, `attack3`, `attack_gate2`, `attack_gate3`) | İlk ikisi önceki kayıtla bire bir aynı; gerçek kapı beş öneriyi de reddetti |

- Yanlış yazılmış tahminlerle doğru açıklama daha sık REFUTED olur (5573 yerine 13497 adım): artık daha çok sonuç sayılıyor. Bilinen B4'ün büyümesidir, yeni bir kural değil.
- **K15 (küçük, açıklanmalı): zararlı eylem yanlış SUPPORTED alabiliyor.** Gerçek kopyada liste uzunluğunu ve ikinci öğeyi okuyan denetimle bir projeyi silmek: ikinci öğe değişince bir koşul yanlış olur, sonuç "yok", silme açıklaması SUPPORTED, sürüm açıklaması REFUTED. Eskiden okunamayan koşul varsa bu null kalırdı; uydurma dünyada silme açıklaması yeni kuralla ek olarak önerilebilir oldu (`fuzz.txt`). Sınıf yeni değil: tek koşullu sayım denetimi aynı sonucu eskiden de veriyordu (B3, B3b). Gerçek kapı öneriyi GOAL, SYMPTOM_AFTER, HEALTHY ve DATA ile reddetti (`attack_gate_vanish.txt`, `vanish_tunuiycj/`). `TRIAGE.md` bu bedeli yazmıyor.

Not: `attack_gate_vanish.py` üç kez koşuldu. İlk ikisi benim betiğimin hatasıydı (yerleşik proje silinemedi; yanlış alan okundu); klasörleri duruyor.

## 3. Ayıklama tablosu
- Gözlemcinin notu 757329f'den beri değişmedi. Sayılar tuttu: 16.673 çıktı, 57.261 düşünme jetonu; rbyo e4'teki yanlış tahmin; qvte e7'nin null ve ücretli oluşu; e5-e10 (`facts.txt`, `tokens.txt`).
- Bilinen denen satırlar dürüst; 3 numara kuşkulu olduğu için bilinen sayılmış, doğru.
- **K14 (iddiadan önce düzeltilmeli): 14 numara "yeni" değil, en az kuşkulu.** Aynı neden 23 Aralık'ta yazılmıştı: `docs/arastirma/futureagi_yerel.md` satır 43 (izde çıkış yalnız görünür jeton, düşünme ayrı öznitelikte) ve `docs/arastirma/model_olcum.md` satır 54. Bu klasör bilinenler listesinde sayılmadığı için tablo harfiyen doğru; ama yordamın 7. adımı belirsizi bilinen sayar. Yazılmamış olan yalnız platformun maliyeti eksik göstermesidir. "İzle bulundu" listesinden çıkarılmalı veya bu not yanında yazılmalı.
- 6 numara: iki ad da önceden ayrı ayrı yazılı (`docs/denetim/asama1_son.md` satır 11, `docs/TASARIM.md` satır 209), uyuşmazlık yazılı değil. "Yeni" denebilir; iki kaynak anılmalı. 15 (geri çevrilen çağrının durumu) ve 16 için önceden yazılmış kayıt bulamadım.

## 4. Yalnız Ü'ye yarayan düzeltmeler
- Doğru: k3b, K2, K3 istemleri, `propose_verdict` şeması ve politika HEAD ile aynı özet; bütün araç şemaları da aynı, yalnız K4 istemi değişti (`texts_head.txt`, `texts_now.txt`). Yapanın `8889c1ed6beb7c76` özetini aynen üretmedim; kendi özetlerimle karşılaştırdım.
- Açıklama yeterli: kusurlar deney kaydındaydı, C'de karşılığı yok; C'ye denk bir düzeltme de yok. Koşul: açıklama `TRIAGE.md` içinde kalmamalı, Ü - C sayısının yanında ve protokolün 3. bölümünde yazılmalı. Protokolde henüz yok. Üçüncü pilot ve ölçüm yeni Ü ile yapılmalı; eski Ü koşularıyla birleştirilemez.

## 5. `src/llm`
- `client.py` ve `secrets.py` değişmedi. İkinci pilotun kayıtlı 85 isteği HEAD ve yeni `traced_chat` ile 127.0.0.1'e yollandı: gövdelerin bayt özeti aynı, içerik kayıtla 85/85 aynı (`bodies_head.txt`, `bodies_now.txt`).
- Yeni öznitelikler: araç şemaları, istek ayarları, araç sonucu ve nedeni. Şema ve ayarlarda anahtar, e-posta, hesap kimliği yok; yerleştirilen sahte sır neden alanında ve durum açıklamasında silindi (`spans.txt`). Kayıtlı araç yanıtlarında `tool_outcome` sınıfları makul.
- Platformda görünüş doğrulanmadı: üçüncü pilot gerekir.

## 6. Değişmeyenler ve testler
- K1, k3b, `common.py`, kapı, çekirdek, koşucu, dünyalar HEAD ile aynı; sınır, eşik ve sayım değişmedi.
- K1 beş dünyada yeniden: 5/5, model aşaması başlamadı.
- Testler: 191 geçti (`tests_b.txt`); 424 geçti, 1 kaldı (`tests_a.txt`). Kalan `test_llm.py` içindeki yeni iz testiydi; koşu, yapanın o dosyayı düzenlediği dakikalara denk geldi. Olası neden budur (TAHMİN). Düzenleme bitince `test_llm.py` 63/63 geçti (`tests_llm2.txt`).

## Doğrulanmadı
Gerçek modelin yeni metinlere tepkisi; saklı dünyalarda etki (açılmadı); 74 puanlayıcı testi (yalnız konsolda görülmüş, kaydı yok); yapanın 20/20 istek karşılaştırması yeniden koşulmadı, yerine kendi 85 isteğim var.

---

# Altıncı denetim: gövde kararı ve üçüncü pilotun notları (26 Aralık 2026, 11.33-11.45 TSİ)

Kayıtlar: `runs/stageB/audit_kollar/re6/`. Model çağrılmadı, puan toplamı açılmadı. Aksi yazılmadıkça ÇALIŞTIRILDI.

## 1. Karar: `pilot_bodies_complete` = true (6/6)
- Ölçüt (protokol bölüm 6): son pilotta C'nin bütün POST ve PUT eylemlerinin gövdesi dolu; bir boş veya hiç eylem yoksa `false`.
- Üçüncü pilot, kod `e4a3d98`: C'nin 5/5 koşusu bitti, 7 öneri, 6 POST/PUT eylemi (seçilen ve rakip çareler). Dolu gövde 6/6; ham model yanıtında da 6/6 (`bodies.txt`, `check.txt`).

| Koşu | POST/PUT | Dolu |
|---|---|---|
| hzmo | 2 | 2 |
| nfgi | 1 | 1 |
| qvte | 1 | 1 |
| rbyo | 0 | - |
| wkdu | 2 | 2 |

- **Dolu, eksiksiz demek değil.** wkdu'nun ilk önerisinde yalnız 2 alan var, ötekiler yazılmamış. Ölçütün `false` nedeni "boş" gövdedir ve kural 24 Aralık'tan beri "dolu" diyor; bu yüzden karar değişmez. Karar "C bütün alanları yazdı" diye anlatılamaz; anahtarın İngilizce adı daha fazlasını çağrıştırıyor.
- **Körlük sınırı:** kararı yazmadan önce gözlemci notlarındaki kabul ve ret bilgisini ve yanıt metinlerini görmüştüm. Karar yalnız sayılabilir ölçüte dayanır; `bodies.txt` hüküm içermez ve yeniden sayılabilir.
- `runs/stageB/rulings.json` puanlayıcının kendi okuyucusuyla okundu: `met` true, öteki iki bölüm boş. Asıl dünya dosyasıyla okuma denenmedi.
- `src`, `scripts`, `tests` şu an `e4a3d98` ile aynı. Donmadan önce kod değişirse bu karar geçersizdir ve protokole göre `false` olur.

## 2. Donmayı engelleyen var mı?
**Hayır.** 10/10 koşu tamamlandı, istek sayıları model kaydıyla, tohum verisi başlangıçla aynı, sızıntı listesi boş, izler doğrulandı (`ends.txt`). Notlardaki hiçbir bulgu geçerli koşuyu teknik olarak durdurmuyor ya da doğru veya kullanıcıya ulaşan yanlış hüküm sayısını bozmuyor: sayım kapının kabul ettiği öneriyi okur, ize, taslağa veya kolun kendi denetimine bakmaz (OKUNDU: `src/scorer`).

**A. Araç adımı olmayan iki çağrı.** k4 qvte ve nfgi'de birer çağrı, araca gitmeden kolun kendi kuralınca geri çevrildi (`src/arms/k4.py`, `_refusal`). Araç çalışmadığı için adım açılmıyor. Model yanıtı `llm.jsonl` içinde (19/18 ve 18/17), sonraki istekte ret iletisi var. `evidence_complete` yalnız açılmış adımların sunucuda bulunduğunu ölçer; bu tanımla "yes" doğru, "her çağrının izi var" anlamına gelmez. `turned_back` sayısı da bu çağrıları kapsamaz (qvte 3, nfgi 5). Hüküm sayısına etkisi yok.

**B. "We have updated…"** üç C taslağında geçiyor ve yanlış: kimse kurulumu güncellemedi. Ama müşteriye giden metin bu değil. `reply` kaydı `written_by: code`; metin yapılacak adımı "What to do" altında önerir, ölçümün kopyalarda yapıldığını söyler. Taslak `unverified_draft_reply` adıyla saklanır, gönderilmez (`replies.txt`). İzde yalnız taslak görüldüğü için iz okuyan yanılabilir. Demo ve ekran görüntüsünde taslak, yanıt diye gösterilmemeli.

## 3. Tam açıklama listesi
Hiçbiri düzeltilmez. "Yalnız Ü" yazanlar Ü - C farkını da etkileyebilir.

| Not | Açıklama | Kimi etkiler |
|---|---|---|
| 1 | Yanlış yan tahmin doğru açıklamayı o denetimle çürütür; neden artık yazılıyor, aynı çareli kimliklere geçtiği yalnız ret iletisinde yazılı | Yalnız Ü |
| 2 | Uygulamanın yanıttan çıkardığı liste için "boş" denetimi yazılamaz | Ü, C |
| 3 | Gözlemci "sürüyor" diyor; kayıtta bu denetim **dokunulmamış** kopyadaydı. Orada bütün koşulların okunması bilinçli kuraldır; düzeltme yalnız değişiklikten sonrasını kapsar. Deney ücretlidir | Yalnız Ü |
| 4 | Kapı, kolun işe yaramayan denetimini söylemez. Bir C denetimi çareyi kendi adımında uyguluyor. Hüküm kapının kendi ölçümüyledir | Ü, C |
| 5 | Kol "yok" ölçse de kapı belirtiyi görebilir; ileti hangi denetimin kullanıldığını söylemez | Yalnız Ü |
| 7, yeni B | Kullanılmış kimlikle farklı metin, hatta yalnız `replaces` eksikliği isteği geri çevirir; bir yanıt harcanır | Yalnız Ü |
| 8 | Ölçüm gerektirmeyen HYPOTHESIS reddi öneri harcar | Yalnız Ü |
| 9 | Geçersiz denetimle deneyin ücretlenmesi bu turda görülmedi; giderildiği gösterilmedi | Yalnız Ü |
| 10 | Aynı deneyin tekrarı uyarısız ücretlenir; `repeated` başka şeyi anlatır | Yalnız Ü |
| 11 | Rakip reddi "başarısız" ile "etkisiz"i ayırmaz | Ü, C |
| 12 | Sayfanın sorgulu yanıtı vaka dökümünde yok; Ü okuyabilir, C okuyamaz. **Ü - C yanında yazılmalı** | C aleyhine |
| 13 | Eski sonuçlar kısaltılır; boşluk işaretlidir | Daha çok Ü |
| 14 | Platformun maliyeti artık düşünmeyi içerir, tahminidir; önceki pilotlarla karşılaştırılamaz | İz |
| 15 | Kök adımda şikâyet, hüküm ve giden yanıt yok; 405 dönen okuma "ok", kapı reddi OK durumunda | İz |
| 16 | `notice` ve `model_calls_left` araç adımında yok, sonraki istekte var; son yanıttan sonrası görünmez | İz |
| 17 | Taslaklar yapılmamış işi yapılmış gibi anlatır; gönderilmez, kapı denetlemez | Ü, C taslakları |
| Yeni A | Kolun geri çevirdiği çağrının araç adımı yok; şema `predictions` alanını zorunlu göstermez, yalnız istem söyler. Bir yanıt harcanır | Yalnız Ü, iz |
| Yeni C | MINIMAL, bütün bir eylem gereksizse hangisi olduğunu söylemez, boş liste döner | Ü, C |
| Yeni D | Hiç kaydedilmemiş kimlik için ileti bunu açıkça söylemez; ardından ücretli ret gelebilir | Yalnız Ü |
| Yeni E | Yalnız yankıya dayanan destek SUPPORTED görünür (K11); kapı reddetti | Yalnız Ü |
| Yeni F | Ü beş koşunun beşinde `statement` alanını unuttu; ücretsiz ret, bir yanıt kaybı | Yalnız Ü |
| Yeni G | `to_test_again` çürümüş açıklamaları da listeler; tek eksik alan birçok değişiklik gibi görünebilir (ikincisi tahmin) | Ü; Ü, C |
| K15 | Zararlı eylem Ü'nün denetiminde yanlış SUPPORTED alabilir; kapı reddeder | Yalnız Ü |
| K16 | "Aynı hüküm ve çare" cümlesi, adım sırası farklıysa doğru değil | Yalnız Ü |

Genel: üçüncü pilotun kodu Ü'ye yarayan dört düzeltme içerir. Dünya başına tek koşu, ikinci pilottan farkın düzeltmeden geldiğini göstermez.

## Doğrulanmadı
Etkilerin gerçek modeldeki büyüklüğü; platform ekranı; yukarıdaki notların her adım kimliği tek tek açılmadı (yalnız 3, 17 ve yeni A kayıtta doğrulandı, ötekiler gözlemcinin beyanıdır).
