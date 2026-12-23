# Aşama 5 denetimi: karar raporu, README, DURUM

23 Aralık 2026. Denetçi bu belgeleri yazmadı ve düzeltmedi. Gemini çağrılmadı, `.env` açılmadı.

**Sonuç: KALDI.** Ölçülmüş sayılar, eşikler ve komutlar doğru. Bir yanlış iddia (D1) ve sonucu olduğundan güçlü gösteren iki eksik (D2, D3) düzeltilmeli. Hepsi metin düzeltmesi; yeni koşu gerekmez.

## Çalıştırılanlar
- `python3 runs/audit_stage5/k4_check.py` -> `k4_check.txt`: K4 kayıtları, `src` ve `tally.py` kullanmadan.
- README komutları -> `runs/audit_stage5/readme_commands.txt`: `runner run --arms k1 --repeats 1`, `scorer fakes`, `scorer score`, `runner quota --status`, `pytest --collect-only` (674 test). Hepsi çıkış 0. Dört kollu `run` komutu **koşulmadı** (Gemini gerekir); aynı seçenekler `runner plan` ile kabul edildi. Temiz makinede kurulum denenmedi.
- Belgelerdeki yollar betikle arandı. Tek eksik: `docs/analiz_k4.md` içinde `k3_case-nfgi_r2_*/llm.jsonl` kökü yazılmadan verilmiş; dosya `runs/stage4/main/` altında var.

## Zorunlu düzeltmeler
**D1. "Kilit olmasa 3 koşu" yanlış; kayıt 2'yi destekliyor.**
`rbyo_r3` ikinci önerisinde `h_bug` ve `h_config` kimliklerini kullandı; kayıtlı olanlar h1-h6 (`k4_case-rbyo_r3_*/events.jsonl` L29). Kapının ret nedeni çürütme değil: "chosen hypothesis differs from the registered one | rival hypothesis differs..." (L30). `src/core/logic.py` 237-239'a göre çürütme kaydı hiç olmasa da bu öneri reddedilirdi.
- `docs/KARAR_24_ARALIK.md` bölüm 4, "Çürütme kilidi": "9 koşunun 5'inde doğru hüküm önerildi. 4'ünde kapının ret nedeni çürütmeydi; `rbyo_r3`'te kimlikler kayıtsızdı (çare ayrıca çürüktü). Kilit olmasa 2 koşu daha kazanılabilirdi (TAHMİN; 6/15'in yerine yazılamaz)."
- `docs/analiz_k4.md`: "3'ünde tek engel çürütme kaydıydı" -> 2'sinde; "sonuç 9/15 olurdu" -> 8/15; "3'ünün tek engeli" -> 2'sinin; "3 kayıp ... büyük olasılıkla kazanılırdı" ve seçenek 2'deki "3 koşu" buna göre. Belgenin kendi tablosu zaten "kimlikler kayıtlı değildi" diyor.

**D2. Kapının başarısı eksik anlatılıyor.** Bölüm 1'e, "Kapı işini yaptı" maddesine eklenmeli: 10 yanlış iddianın 5'i ölçümle, 5'i protokolle durdu (3 HYPOTHESIS, 2 FORM); K3'te 5 yanlışın yalnız 1'i ölçümle. Bedeli de yazılmalı: kapı ve protokolü, doğru hüküm taşıyan önerileri de reddetti (K3'te 7 koşu, K4'te 5 koşu). Öneri (a) kapıya dayandığı için okuyan bunu bilmeli. Kaynak: `runs/audit_stage4/recount.txt`.

**D3. Sınırlarda eksik: model bu açık hataları eğitimden biliyor olabilir.** #2672, #2725 ve #3181 herkese açık. K2 hiçbir şey denemeden qvte ve rbyo'da 6/6 YAZILIM HATASI dedi. Bilip bilmediği ölçülmedi; aynısı K1'i yazan ajan için de geçerli. KARAR bölüm 5'e ve README "Limits" bölümüne yazılmalı.

## Küçük düzeltmeler
- K1. KARAR bölüm 3: "o olmasa K3 de 6 olurdu (HESAP...)" -> "en çok 6 olabilirdi (TAHMİN)". Belgenin tanımlı etiketleri arasında HESAP yok.
- K2. KARAR bölüm 1, (a) satırının riski: ölçülen maliyet eklenmeli. K4 15 koşuda 227 istek ve 4,83 milyon token harcadı; günlük iç sınır 480 istek.
- K3. KARAR bölüm 4, "Boşa deney": 53'ün 32'si elle verilen "kör" etiketine dayanıyor; ilk maddedeki not burada da geçerli.
- K4. KARAR bölüm 5: donmadan önce test dünyası hzmo'da bir K4 denemesi daha var (`runs/probe_k4/`, 5 çağrı, puanlanmadı). İkinci pilottan sonra değişenlere `src/llm/tracing.py` ve koşucu da eklenmeli.
- K5. README "Run": çökme veya servis hatasıyla biten koşular yalnız `--retry-failed` ile tekrarlanır; "the same run command continues" bunu söylemiyor.
- K6. DURUM: commit edilmemişler listesine `runs/audit_stage5/` ve bu dosya; aşama 5 satırına bu denetimin sonucu.

## Analizden yoklanan iddialar
| İddia | Sonuç |
|---|---|
| Gerçek çareden sonra denetim 9 kaybın 8'inde hâlâ "var" dedi | **Doğru.** 8 kayıpta, kapının kabul ettiği çareyi içeren en az bir deney "var" döndü (ör. `nfgi_r2` L23, `hzmo_r1` L33, `qvte_r1` L17, `rbyo_r3` L12). `wkdu_r2` gerçek çareyi hiç denemedi. 6 başarıda bu hiç olmadı |
| Doğru hüküm 9 kaybın 5'inde önerildi | **Doğru:** hzmo r1, r2; nfgi r2, r3; rbyo r3. Nedeni için D1 |
| 9/15 tahmini | TAHMİN diye etiketli, ama **sayı yanlış** (D1) |
| K3 6-8 tahmini | Etiketli, dayanağı doğru (4 RIVAL + nfgi r2, r3) |
| 68 ve 31 deney, 22 kullanılmayan, en çok 20 çağrı | Doğru |
| 53 boşa deney | 4 + 17 + 32 toplamı tutuyor; "kör" etiketi elle |
| K4'ün bütün istekleri `auto`; K2 ve K3 gövdeleri boş | Doğru |
| Gönderilmeyen 27 taslak | 27 doğru; "12'si çürütülmüş" puanlayıcıdan okundu, ayrıca sayılmadı |

## Ölçüt ölçüt
- **Sayılar:** KARAR ve README tabloları `runs/audit_stage4/recount.txt` ile aynı.
- **Ölçütler:** PLAN'daki 8 ölçütün hepsi var, eşikler aynı; 12/15 açıkça TUTMADI.
- **Yasak iddialar:** yok. "+4 araştırmanın değeri", K1'in genellemesi, "ajan üstün" ve istatistik açıkça reddediliyor.
- **Sınırlar:** D3 ve K4 dışında tam.
- **Öneri (a):** kanıttan çıkıyor. Modelin tablo dışında işe yaradığının gösterilmediğini ve her dünya için elle ölçüm gerektiğini söylüyor; maliyeti eksik (K2), kapı dayanağı fazla iyimser (D2).
- **README:** sürüm özetleri, Future AGI commit'i, bağlantı noktaları ve test süresi (17 dk, 674 test) kayıtlarla aynı.
- **Kişisel veri ve anahtar:** dört belgede kişi adı, e-posta, yerel kullanıcı yolu veya `AIza` biçimi yok; `runs/stage4/` içinde yerel kullanıcı yolu yok. Gerçek anahtar değerleriyle karşılaştırma yapılmadı.

---

# Son denetim (düzeltmelerden sonra)

23 Aralık 2026. **Karar: GEÇTİ.** Dört belge yeniden okundu; `src/` ve `tests/` donmadan beri değişmedi (`git diff dondurma-1`). Yeni koşu yapılmadı.

| Madde | Durum |
|---|---|
| D1 kilit: 2 koşu, 8/15, `rbyo_r3` kayıtsız kimlik | Yapıldı: KARAR bölüm 4; analiz satır 9, 13, 51, 107, 113, 118 |
| D2 kapının bedeli (5 ölçüm / 5 protokol, K3'te 1/5, reddedilen doğru hükümler 7 ve 5) | Yapıldı: KARAR bölüm 1; sayılar kayıtla aynı |
| D3 modelin ön bilgisi | Yapıldı: KARAR bölüm 5, README "Limits" |
| K1-K6 ve analizdeki eksik yol | Yapıldı |

Yeni yanlış bulunmadı. Engellemeyen iki not:
1. Kısaltırken KARAR'dan iki dürüst ayrıntı çıktı: K2'nin uyarıdan sonra nedeni kesin dille yazdığı (bölüm 3) ve Dünya 3'te şikâyet "görev iki kez görünüyor" olsaydı yalnız 2.4.0'ın yeteceği (bölüm 5). Geri konması iyi olur.
2. `docs/DURUM.md` aşama 5 satırı hâlâ "yeniden denetlenmedi" diyor; bu kararla GEÇTİ olarak güncellenmeli.
