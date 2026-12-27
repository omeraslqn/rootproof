# Dış denetimin iki sorusu: ham kayıtlardan cevap

27 Aralık 2026. Yalnız okuma; kod değişmedi, Vikunja ve Gemini çalışmadı, commit yok. Etiketler: ÇALIŞTIRILDI (betikle kayıttan okundu) / OKUNDU / TAHMİN. Betikler ve çıktılar: `runs/audit_astra/`. Aksi yazılmadıkça ÇALIŞTIRILDI.

## 1. Ajan bir gözlem yüzünden fikrini değiştirip doğru hükme vardı mı?

**Kısa cevap: Evet, ama 39 ajan koşusunun yalnız 2'sinde. İkisi de Aşama 4'te. Ana testte (Aşama B) ve canlı arayüz koşularında tam zincir yok.**

### Kural
Tam zincir için hepsi kayıtta olmalı:
1. İlk yazılan hipotez, bir deneyden önce kaydedilmiş bir tahminle birlikte.
2. O tahmine ters çıkan deney.
3. Bundan **sonra** kaydedilen, hükmü veya çaresi farklı bir hipotez.
4. Onu sınayan yeni deney.
5. Kapının kabul ettiği, doğru ve kesin hüküm.

"Kanıtlanmadı" ile biten koşular tam sayılmadı. "İlk" sözcüğü kayıttaki sıradır; ajan çoğu zaman iki rakip hipotezi aynı anda yazar.

### Sayım (`chain.py`, `classify.py`)
| | Aşama 4 | Aşama B | Canlı arayüz | Toplam |
|---|---|---|---|---|
| Tam zincir | 2 | 0 | 0 | **2** |
| Yalnız bir bölümü | 13 | 20 | 3 | **36** |
| Tahmine ters deney hiç yok | 0 | 1 | 0 | **1** |
| Ajan başlamadı, tablo çözdü | 0 | 3 | 0 | 3 |

36 kısmi koşunun içinde:
- 14 tanesi doğru ve kesin hükümle bitti. Bunlarda ters çıkan tahmin çoğunlukla rakip hipotezindi, ya da seçilen hipotez zaten baştan yazılıydı. Bu, rakibi elemektir; fikir değiştirmek değildir.
- 9 tanesinde ilk hipotez çürüdü ve yeni, farklı bir hipotez seçildi, ama sonuç doğru ve kesin bir hüküm olmadı.

### En iyi örnek: `runs/stage4/main/k4_case-hzmo_r3_20261223T200201718280Z/events.jsonl`
| Satır | Deney | Kayıtta |
|---|---|---|
| 16 | e4 | `h1` (SOFTWARE_BUG): "fixed in v2.4.0". Tahmin: `expects_symptom: false`. Aynı anda rakip `h2` (MISCONFIGURATION) de yazıldı |
| 17 | e4 | 2.4.0 denendi: `symptom_present: true`. `h1` REFUTED |
| 22-23 | e6 | `h3`: sınırı 0 yapmak. Belirti yok, `h3` SUPPORTED |
| 25 | okuma | `/tasks/5`: `"done": true` |
| 27 | e7 | Yeni `h4` (MISCONFIGURATION): "Moving done tasks out of the Doing". Tahmin: `expects_symptom: false` |
| 28 | e7 | `symptom_present: false`. `h4` SUPPORTED |
| 30-32 | | İlk öneri biçim hatasıyla reddedildi (`FORM`) |
| 34-36 | | İkinci öneri, `h4`: kapı kabul etti. Hüküm doğru |

Zayıf yanları:
- MISCONFIGURATION fikri e4'ten önce rakip olarak yazılıydı. Yeni olan, çaresi farklı `h4`'tür.
- `h4`'ün hemen öncesindeki deney (e6) bir çürütme değil, destekti. Ajanın sınırı kapatmaktan neden vazgeçtiği kayıtta yazmıyor. Bitmiş görevi okuduktan sonra geldiği görülüyor; **nedeni bu olduğu TAHMİN'dir**.
- Aynı vakanın öteki iki ajan koşusu "kanıtlanmadı" ile bitti: 3'te 1.

### İkinci örnek: `runs/stage4/main/k4_case-wkdu_r1_20261223T184956225695Z/events.jsonl`
- Satır 16-17 (e4): `h1` için `expects_symptom: false`, görülen `true`; `h1` REFUTED.
- Satır 31-33: ajan `h2`'yi (SOFTWARE_BUG) önerdi; **kapı ölçerek reddetti** (GOAL, SYMPTOM_AFTER).
- Satır 35-36 (e9): yeni `h_two` (TWO_CAUSES), belirti yok. Satır 38-40: kabul, doğru.
- Son dönüş ajanın kendi deneyinden değil, kapının reddinden sonra geldi. e9'un adımları da e6'nın aynısıydı; yeni bilgi vermedi.

`wkdu_r3` benzer görünür ama tam değildir: ilk hipotez deneyle çürümedi, dönüş yalnız kapının reddinden sonra geldi.

### Ne söylenebilir
- Söylenebilir: "Bir ilk deneme koşusunda ilk hipotezin tahmini tutmadı; ajan sonra başka bir çare denedi ve kapı onu kabul etti."
- Söylenemez: "Ajan genelde gözlemle fikrini değiştirir" veya "ana test bunu gösterdi". Kayıtlar sıra gösterir, ajanın gerekçesini göstermez; bu iki koşuda modelin yazdığı bir açıklama metni kayıtta yok.

## 2. `compare.py` içindeki iki zayıflık bir kapı kararını değiştirmiş olabilir mi?

**Kısa cevap: İkisinin de etkisine dair iz yok. Saklanan bütün kapı dökümlerinde ikisini tetikleyecek bir değer bulunmadı.**

### Zayıflık gerçek mi? Evet (OKUNDU)
- `_plain`, alan adına bakmadan, tamamı ISO zamanı olan her metni UTC'ye çevirir. Bir başlık aynı anın başka yazımıyla değişseydi fark görünmezdi. Yıl 1 olan zaman "not set" olur; gerçek "not set" metniyle de karışır.
- `diff`, eksik alanı `<absent>` metniyle gösterir. Bir alanın değeri gerçekten bu metin olsaydı "alan yok" ile karışırdı.

### Tarama (`scan.py`)
Kapsam: `runs/stage4`, `runs/stageB` (bütün alt klasörler), kapı denemeleri `runs/stage2` ve `runs/audit_stage2`; ek olarak `runs/ui`, `runs/trap`, `runs/audit_trap`. Okunan: `gate_dump` değerleri, kapı kopyaları, öneriler ve ajan kopyalarının ham HTTP kaydı (`raw.jsonl`). İç içe değerler, süzgeç metni dahil, tarandı.

| Aranan | Dökümlerde |
|---|---|
| Serbest metin alanında (başlık, açıklama, ad, tanımlayıcı, süzgeç, yorum, renk) tam zaman metni | **0** |
| Aynı alanlarda "not set" | **0** |
| Herhangi bir alanda gerçek `<absent>` değeri | **0** |
| Zaman gibi görünen değerlerin bulunduğu alanlar | yalnız `created`, `done_at`, `due_date`; "not set" yalnız bitiş, başlangıç, son tarih ve `done_at` |

- `<absent>` yalnız fark çıktılarında (`gate_result`, deneme satırları) geçiyor; orada olması beklenir.
- Zaman içeren süzgeç metinleri var, ama zaman metnin yalnız bir parçası. Dönüşüm tam eşleşme istediği için bunlara dokunmaz.
- Tarayıcı denendi: uydurma üç değer (zamanlı başlık, `<absent>` açıklama, "not set" süzgeç) üçü de yakalandı (`control.txt`).
- Döküm eksiği yok: kopyaların gösterdiği her döküm kayıtta duruyor (Aşama 4 ve B: 548 başvuru, eksik 0; kapı denemeleri: 2304 ve 973 başvuru, eksik 0).

### Kayıtlar neyi kanıtlar, neyi kanıtlamaz
**Kanıtlar:** Dökümler `_plain`'den **sonra** saklanıyor. Zamana benzeyen bir başlık yine de çevrilmiş biçimiyle ("+00:00" veya "not set") görünürdü; hiç yok. Fark yalnız bu değerlerden hesaplandığı için, saklanan kararlarda iki zayıflık da devreye girmemiştir.

**Kanıtlamaz:**
- Çevrilmeden önceki yazım dökümde yok; kapının kendi kopyaları için ham HTTP okumaları da saklanmıyor. Sonuç, çevrilmiş biçimin aranmasına dayanır.
- Bazı erken deneme dosyalarında (`runs/stage2`, `runs/audit_stage2`) döküm yok. Onlarda ayrıntılı kapı sonucu da yok; içlerindeki satırlar tarandı, ama o kararların dökümü denetlenemez.
- Dökümün hiç almadığı alanlar (`IGNORED_FIELDS`, ek dosya, paylaşım) bu soruya girmez.
- Gelecek için güvence değildir. Başlığı ISO zamanı olan bir görevde zayıflık gerçek bir değişikliği gizleyebilir. Tuzak sayfasında görev adını kullanıcı yazar; bu yüzden orada ulaşılabilir olabilir (TAHMİN, denenmedi).

**Öneri (yapılmadı):** zaman çevirisini yalnız bilinen tarih alanlarıyla sınırlamak ve eksik alan için metin yerine özel bir nesne kullanmak.
