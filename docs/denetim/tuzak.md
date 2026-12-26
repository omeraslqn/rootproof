# Denetim: "Tuzağı sen kur" (26 Aralık 2026)

Bağımsız denetçi; işi yapan ben değilim. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Tarayıcı, `src/ui/`, model ve Gemini denenmedi. Kendi kayıtlarım `runs/audit_trap/` altında; betik `audit.py`. Koşular tek tek yapıldı, her birinde en çok 2 kopya.

**Sonuç: GEÇTİ.** Yanlış kesin hüküm bulunmadı ve hüküm adresten değil deneylerden çıkıyor. Ekrandaki anlatım için bölüm 2'nin sonundaki şartlar geçerli.

## 1. Sızıntı
Araştıran kısım ilk deneyden önce yalnız vakayı (`Case`) ve beş aracı alır (OKUNDU: `run.py`, `batch.py`; ÇALIŞTIRILDI: `audit.py leak`, `leak.log`, iki vaka dosyası).
- Aynı sınır ve adlarla iki neden arasında yalnız `open_page` ve `state` farklı. Vaka kodu, müşteri sözü, saat, sürümler, sunucu ayarları ve iletiler aynı.
- `state` farkı adresten fazladır: yalnız hatada kayıtlı süzgeç ve onun panosu var; yanlış ayarda bitmiş kartların Doing sütununda durduğu **ilk deneyden önce okunabiliyor**. Bu, kurulumun kendisi; nedenin izi zaten budur.
- 20 koşunun başlangıç kaydında (`start`) nedene göre değişen alan yalnız koşu adı (saat), veri özeti ve vaka özeti. Donmuş kod özetleri aynı.
- Seçim koşu bitene kadar diskte değil; komut satırında görünmez. Süreler bittikten sonra yazılıyor; iki nedenin süreleri iç içe (7-16 sn).
- Kurulum hatası seçime göre farklı çıkabilir, ama o zaman araştırma hiç başlamaz.

## 2. Hüküm deneylerden mi, adresten mi?
**Deneylerden (ÇALIŞTIRILDI).** Donmuş playbook ve kapı değiştirilmeden, iki ayrı yoldan ayrıldı.

**a) Adres değiştirildi, kurulum aynı kaldı** (`swap.log`). Playbook'un gördüğü ve yazdığı her yerde proje numarasının işareti ters çevrildi; araçlar gerçek numarayla çalıştı. Kapı gerçek kurulumu ölçtü.

| Gerçek neden | Playbook'un gördüğü adres | Hüküm |
|---|---|---|
| hata, sınır 2 ve 5 | proje panosu gibi (`/projects/902/...`) | YAZILIM HATASI, 2/2 |
| yanlış ayar, sınır 2 ve 5 | kayıtlı süzgeç panosu gibi (`/projects/-902/...`) | YANLIŞ AYAR, 2/2 |

**b) Adres türü aynı kaldı (kayıtlı süzgeç panosu), neden değişti** (`cross.log`).

| Kurulum | Hüküm |
|---|---|
| 2.3.0, hata + gizli bitmiş kartlar | İKİ NEDEN (doğru; sürüm tek başına, kart taşıma tek başına yetmedi) |
| 2.3.0, sınır 4, üç sütun: şikâyet yok | KANITLANMADI |
| 2.4.0 kurulu, yalnız gizli bitmiş kartlar | KANITLANMADI: kart taşıma belirtiyi sildi, ama daha yeni sürüm olmadığı için rakip açıklama sınanamadı |
| 2.4.0 kurulu, sorun yok | KANITLANMADI |

Eksi numaralı adres hiçbirinde YAZILIM HATASI'na yetmedi. Bu bilgi set1 ilk koşusundaki 4 kayıtla da uyuşuyor.

**Vikunja'nın izin vermediği:** 2.3.0'da kayıtlı süzgeç panosunda **yalnız** yanlış ayar kurulamıyor. Sınır sütun sayısından büyükse gizli kartlar sayılmıyor, şikâyet oluşmuyor; küçük veya eşitse hata da devrede (ölçüldü, 8 durum). Proje panosunda bu hata da yok. Yani adres ile neden bu iki seçenekte tam örtüşüyor.

**Adres neyi yönlendiriyor (OKUNDU `k1.py`, kayıtlarla uyumlu):** İlk üç deney her zaman aynı: şikâyeti ölç, yalnız 2.4.0, yalnız yeniden başlatma. Adres yalnız sonra denenecek kart taşıma adayını etkiler: eksi numaralı panoda ve gizli kart görülmediyse, süzgece uymayan kartları taşımayı tahmin eder. Adres ters çevrilince bu aday denenmedi, hüküm değişmedi.

**Ekrandaki dürüst anlatım şunları söylemeli:**
1. Çözen, bu iki neden türü bilinerek yazılmış bir playbook'tur; yapay zekâ ajanı değil. (`NOTE` bunu kısmen söylüyor.)
2. "Neden araştırmaya söylenmez, ama kurulum onu ele verebilir: hata yalnız kayıtlı süzgeç panosunda oluşur, bu yüzden açık sayfanın adresi iki nedende farklıdır. Bilen biri adresten tahmin edebilir. Hüküm adresten değil, kopyalardaki deneylerden çıkar."
3. "Araştırma iki nedeni ayırt edecek hiçbir şey görmüyor" veya "kör" **denmemeli**.
4. Yanlış ayarda önerilen çare bitmiş kartları Done'a taşımaktır; panonun eksik "bitti sütunu" ayarı değişmez. "Ayarı düzeltti" denmemeli.

`NOTE` bugün 2. maddeyi içermiyor. Sayfaya konmadan önce eklenmeli; bu bir metin eksiğidir, ölçümü etkilemez. Denetim sürerken arayüzde ayrı bir adres notu (`ADDRESS_NOTE`, `src/ui/server.py`) belirdi; o iş başka denetçide, burada değerlendirilmedi.

Örnek (OKUNDU, set1 run2/09, sınır 2): yanıt iki gizli karttan yalnız **birini** taşımayı söylüyor, çünkü bir kartlık yer açmak yetiyor. 4. madde bu yüzden önemli: şikâyet giderilir, düzenin kendisi değişmez.

## 3. Kayıtlardan yeniden sayım (ÇALIŞTIRILDI)
Hükümler `events.jsonl` son satırlarından yeniden sayıldı, `reveal.json` ve planla koşu koşu eşlendi.

| Set | Doğru / yanlış / kanıtlanmadı |
|---|---|
| set1, ilk | 16 / 0 / 4 |
| set1, yeniden | 20 / 0 / 0 |
| set2 | 12 / 0 / 0 |

- **Önceden yazılma:** plan dosyalarının özetleri `plan_written.txt` ile aynı; zamanları ilk koşudan önce (set1 17:54:17 / 17:54:18; set2 18:02:54 / 18:04:24 UTC). Planlar sabit tohumlu betikten bayt bayt yeniden üretildi. Commit olmadığı için sıra yalnız dosya saatleri ve özetlerle destekleniyor; dış kanıt yok.
- set1 planı ilk koşudan 8 saniye önce bir kez değişmiş ("=" izinli değildi). `plan_written.txt` söylüyor, `docs/devir/tuzak.md` söylemiyor.
- set1'in ikinci koşusu bağımsız kanıt değildir; notlar bunu doğru yazıyor.
- **4 kanıtlanmadı açıklaması doğru:** dördünde de şikâyet ölçümü iki kez "yok" çıktı, kart taşıma 200 döndü; başka deney yapılmadı. Sınır-sütun sayısı ilişkisi kendi ölçümümle de aynı.
- **Düzeltme yalnız kurulumda:** saklanan ilk kodla fark: `world.py` iki nedene de aynı iki sütunu ekliyor, `run.py` şikâyeti önceden ölçüyor, `setup.py`'de yalnız bir yorum. Kapı ve playbook özetleri iki koşuda aynı.

## 4. Kendi ayarlarım (ÇALIŞTIRILDI)
`own.log`: 9 ayar x 2 neden = **18 koşu: 18 doğru, 0 yanlış, 0 kanıtlanmadı.** Sınır 1, 2, 3, 4, 5; 3-16 görev; sütun, proje ve başka görev adları, sayılar, "null" benzeri sözler, birleşik ve geniş harfler, 40 karakterlik neredeyse aynı adlar.

`invalid.log`: 23 geçersiz girdinin 22'si düz bir cümleyle geri çevrildi, hiçbirinde klasör oluşmadı. **Küçük kusur:** 100.000 iç içe köşeli parantezde komut düzgün ret yerine Python izi basıyor (`RecursionError`, çıkış 1). Arayüz girdiyi kendisi ayrıştırıyorsa boyutu sınırlasın.

`tests/test_trap.py`: 30 test geçti (`runs/audit_trap/test_trap.txt`).

**Benim hatalarım:** `swap_auditor_error.log`: ilk ad çevirici sabitleri de metne çevirdi, dört koşu geçersiz; saklandı, sayılmadı. Düzeltip yeniden koştum.

## 5. Donmuş kod
`dondurma-2` etiketine göre `src/gate`, `arms`, `toolbox`, `scorer`, `worlds`, `core`, `llm`: fark yok; izlenmeyen dosya da yok.

## 6. `runs/trap/` (35 MB)
- **Vikunja veritabanı veya sunucu günlüğü yok.** Hepsi metin: `raw.jsonl` 14,1 MB, `events.jsonl` 8,5 MB, `gate.jsonl` 8,4 MB, kalan 1 MB'tan az. Sıkıştırılınca **1,6 MB**; git'e bu büyüklükte girer.
- **Gerekli kanıt:** planlar ve `plan_written.txt`, `reveal.json`, `events.jsonl`, `gate.jsonl`, `result.json`, `frozen.json`, `summary.json`, `run1_code/`, `threshold.*`, konsol çıktıları.
- **Çıkarılabilir:** boş `.lock` dosyaları. Çok gerekirse `raw.jsonl` (ham HTTP; deney sonuçları `events.jsonl` içinde de var), ama kazanç sıkıştırılmış 0,4 MB. Öteki koşularda da tutulduğu için kalmasını öneririm.
- Kişisel yol, kullanıcı adı veya anahtar kalıbı bulunmadı.

## Yapılacaklar
1. Sayfadaki metne adres farkını ekle (bölüm 2, madde 2 ve 4). **Yayımdan önce zorunlu.**
2. İstenirse: aşırı iç içe JSON için düzgün ret; set1 planının koşudan önce bir kez değiştiğini nota yaz.

**Denetlenmeyen:** sayfa ve canlı arayüz bağlantısı, uçbirimde soru sorarak giriş, süreç öldürme, tepe kopya sayısı (koddan OKUNDU).
