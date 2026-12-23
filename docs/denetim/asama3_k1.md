# Aşama 3 denetimi: K1 kolu

23 Aralık 2026. Denetçi K1'i yazmadı, kodu değiştirmedi. **Sonuç: GEÇTİ, engelleyici bulgu yok, 4 küçük bulgu.**
**UYARI: 4. bölüm geçici deneme sonucu içerir. K1 veya başka bir kolun ayarı için kullanılamaz, kol yazarlarına verilmez.**

Denetlenen: `odalar/k1/src/arms/k1.py` (sha256 `7a71bc76...`), `test_k1.py`. Özetler: `runs/audit_stage3/k1/code_sha256.txt`.

## 1. Yalıtım (yazarın 23 Bash çağrısı betikle listelendi)
- ÇALIŞTIRILDI: bütün komutlar odaya `cd` ile başlıyor. Oda dışına mutlak yol, `../`, ağ komutu veya web aracı yok. Uzun çıktıların harness kopyaları açılmamış; dosyalar parça parça yeniden yazdırılmış.
- Kayıtta issue numarası veya `PLAN.md` geçmiyor. Yazara kopyalanan kullanıcı iletileri (Future AGI, Gemini anahtarı, Docker) ve genel CLAUDE.md cevap içermiyor.
- `pgrep` yalnız süreç yollarını gösterdi (`devpost/vendor`, `denet_llm`); cevap yok.
- `count: 4`: boş 2.3.0'da tek görev taşınınca döndü (21. çağrı). Hatanın bir izi sayılabilir. Bundan sonraki tek büyük değişiklik (22. çağrı) kayıtlı filtre için "sütunda gizli görev var" adayını ekledi; bu, ipucunun gösterdiği yönün tersi. Aynı değişiklik YAZILIM HATASI rakiplerini "belirtiyi de kaldıran önce" diye sıraladı; bu kural genel ve README'deki rakip açıklamasıyla uyumlu. `raise-limit` ve formülü 16. çağrıda, yani daha önce yazılmıştı. Kodu biçimlendirdiğine dair kanıt yok.
- Beyan edilmeyen: 22. çağrıda `git -C . status`, çıktısı atılmış. Zararsız.
- **Doğrulanamadı:** yazarın düşünce metni kayıtta boş; modelin bu açık hataları eğitimden hatırlayıp hatırlamadığı bilinemez. Yalıtım yalnız talimatla sağlandı.

## 2. Cevap bilgisi (OKUNDU + arama)
- Kodda case_id, tam şikâyet cümlesi, varlık adı/numarası, `2.3`/`2.4` veya kategoriye bağlı sabit hüküm yok. Hüküm yalnız işe yarayan çarenin türünden çıkıyor (`Engine.hypothesis`).
- Şehir tablosu ve sütun adı araması genel.
- Uyarı: kategoriler (sınır, tanımlayıcı, bugün/yarın) ve bazı dallar (boş `identifier`, aynı görevin ikinci satırı, eksi numaralı proje) görülen beş vakanın verisinden türemiş. Bu serbestti, ama K1 sonucu görülmemiş vakada başarı diye sunulmamalı.

## 3. Güç ve eşitlik
- Saman adam değil: temiz kopya, sürüm, yeniden başlatma, tek çareler, çare + sürüm, çare + çare; tam sayfa denetimi, sınırın hâlâ uygulandığı denetimi, ret koduna göre ikinci öneri.
- Bütçe K4 ile aynı: 10 deney, 2 öneri (`src/runner/policy.py`); araç kutusu uyguluyor.
- Tahminler: 30 deneyin hepsinde `prediction` kaydı sonuçtan önce. Belirti denetimleri tahmin almaz (arayüz kuralı).
- Zayıf adımlar: yalnız en yeni sürüm denenir; kategori üç kelime kalıbıyla seçilir, başka şikâyet doğrudan KANITLANMADI; parantezli veya `||` içeren filtreler ele alınmaz; kayıtlı filtrede gizli görev adayları tahmindir.

## 4. Deneme (ÇALIŞTIRILDI, GEÇİCİ, dünya başına 1 koşu)
Komut: `runs/audit_stage3/k1/run_trial.py`, `src/` geçici kopyasında, gerçek araç kutusu, gerçek kopyalar, o anki `CodeGate` (sha256 `15082036...`, henüz bitmemiş), `workers=1`. Ham kayıt: `runs/audit_stage3/k1/trial/`, çıktı `trial_stdout.txt`.

| case | durum | hüküm (geçici) | deney | öneri | kapı kopyası |
|---|---|---|---|---|---|
| qvte | completed | SOFTWARE_BUG | 5 | 1 | 14 |
| hzmo | completed | MISCONFIGURATION | 6 | 1 | 17 |
| wkdu | completed | TWO_CAUSES | 6 | 1 | 20 |
| rbyo | completed | SOFTWARE_BUG | 4 | 1 | 14 |
| nfgi | completed | MISCONFIGURATION | 9 | 1 | 14 |

Çökme 0, ortam arızası 0, ölçülemeyen deney 0, 200 dışı okuma 0, tohum özeti değişmedi. Yazarın 23 birim testi de geçti (`unit_tests.txt`).

## Bulgular (hepsi küçük)
1. **`data_changes` uyumsuzluğu.** Gerçek araç, çarenin doğal sonucu olan görünüm listelerini de bildiriyor: `project[..].view[..].shown` ve `...column[..].cards`. `side_effects()` bunları yan etki sayıyor. Sonuç: temiz çare "kirli" sayılıp sona atılıyor (docstring 3. adımına aykırı), arama gereksiz sürüyor. hzmo'da 2, nfgi'de 4 deney (e6-e9) boşa gitti; nfgi'de bütçeden 1 deney kaldı, yani bir ret gelse araştıracak yer yok.
2. **Anlamsız onarım.** Aynı nedenle `repair()` profil ayarı gövdesine `shown` alanı ekledi (nfgi, e6). Sunucu yok saydı (200). `.shown`/`.cards` türetilmiş sayılmalı. README bu alanları anlatmıyor; K4 yazarının README'sine de aynı not eklenmeli.
3. **Sızıntı taraması alarmı.** Kolun kendi açıklama adları `h-user-timezone-repaired` ve `h-fixed-dates`, koşucunun `leaks` alanında "version-fix hint" uyarısı veriyor. Gerçek sızıntı değil, koşuyu durdurmuyor; adlar değişirse gürültü biter.
4. Kapı ve araç kutusu değişirse bu deneme yinelenmeli; bu sonuç son sürümü doğrulamaz.
