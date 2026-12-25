# Tasarım

Ortak sözleşme `src/core/`. Bu dosya kararları ve kapı kurallarını anlatır; alan adlarının ayrıntısı kodda.
Durum: çekirdek birim testleri ve parça, beyan, özet kurallarının gerçek kopyalardaki denemesi ÇALIŞTIRILDI (`runs/design_check/`, her satır tek kopya). Kapı gerçek kopyalarda koştu (ÇALIŞTIRILDI, `runs/stage2/matrix/`, `scripts/verify_gate.py`). Kollar ve model henüz koşulmadı.
Denetim `docs/denetim/tasarim.md` KALDI dedi; bu sürüm o maddeleri işler, yeniden denetlenmedi.

## 1. Dosya sahipliği

| Yol | Sahip | Not |
|---|---|---|
| `src/core/`, `docs/TASARIM.md` | tasarım | Değişiklik gerekiyorsa yöneticiye bildirilir |
| `src/vikunja_env/` | ortam | Hazır |
| `src/worlds/` | dünya | Kurulum, ölçüm ve `World` nesneleri. Beklenen hüküm yazılmaz |
| `src/lab.py`, `src/toolbox.py` | araç | `Lab`, taze kopya, beş araç, bütçe, kayıt |
| `src/gate/`, `tests/test_gate*.py`, `scripts/verify_gate.py` | kapı | `CodeGate` (`core.world.Gate`) |
| `src/arms/k1.py` | K1 | Temiz bağlamlı ajan, bkz. 7 |
| `src/arms/k2.py`, `k3.py`, `k4.py`, `prompts.py` | LLM kolları | `src/llm/` istemcisini kullanır |
| `src/run.py` | koşucu | Dünya, kol ve kapıyı bir araya getirir |
| `src/scoring/truth.json`, `src/scoring/score.py` | puanlama | Doğru cevap yalnız burada |
| `tests/test_leaks.py` | araç | İçe aktarma ve metin sızıntısı, bkz. 7 |

İçe aktarma: kollar yalnız `core` (`world`, `compare`, `leaks` hariç) ve `llm`; kapı yalnız `core`. Kapı `Lab`'i koşucudan alır. `scoring` kimse tarafından içe aktarılmaz; koşular bitince ayrı süreçte çalışır.

## 2. Ürün ajanının beş aracı

İmzalar `core.types.Toolbox` içinde.

| Araç | Girdi | Çıktı | Bütçe |
|---|---|---|---|
| `read_state` | API yolu (GET) | durum kodu + gövde | 0 |
| `check_symptom` | `SymptomCheck`, yeni açıklamalar | `ExperimentResult` | 1 deney |
| `try_actions` | CONFIG eylemleri, açıklamalar, tahminler, okunacak yollar | `ExperimentResult` | 1 deney |
| `try_version_or_restart` | VERSION veya RESTART adımı, önce uygulanacak CONFIG eylemleri, tahminler | `ExperimentResult` | 1 deney |
| `propose_verdict` | `Proposal` | `GateFeedback` | 1 öneri |

- Açıklama ve tahmin için ayrı araç yok; deney çağrısının içinde gelir. Araç katmanı önce tahmini diske yazar, sonra kopyayı başlatır.
- Her açıklama, doğruysa belirtiyi kaldıracak çareyi de taşır. Kimliği metni veya numarası değil, **hüküm + normalleştirilmiş çare** ikilisidir (`Hypothesis.signature`: anahtar sırası, URL kodlaması, `v` öneki fark etmez).
- Durumu kod verir: tahmin tutmazsa kalıcı REFUTED. Aynı hüküm ve çare yeni kimlik veya cümleyle gelirse REFUTED doğar. Başka bir çareyle düzeltmek serbesttir; yanlış başlayan ajan cezalanmaz.
  > **Düzeltme (24 Aralık 2026, aşama B):** Buradaki ve aşağıdaki "kalıcı" artık geçerli değil. Çürütme, ölçüldüğü belirti denetimine aittir. Denetim aynı kaldıkça REFUTED kalır; yeni kimlik veya cümle bunu değiştirmez. Denetim değişirse açıklama OPEN olur ve ancak aynı deney yeni denetimle tekrarlanınca (1 deney) önerilebilir. Ayrıntı: `docs/devir/arac_kutusu.md`, kod: `src/toolbox/evidence.py`.
- Aynı tür değişikliği başka değerle deneyen açıklama engellenmez, çünkü dürüst bir düzeltme de olabilir. `refuted_lookalikes` bunları elle inceleme için listeler.
- Sınır: ajanın belirti denetimi veya tahmini yanlışsa doğru açıklama da kalıcı çürüyebilir. Sonuç o zaman KANITLANMADI olur; yanlış iddia doğmaz.
- Ajanın belirti denetimi yalnız kendi deneylerinde kullanılır. Kapı kendi ölçümünü yapar; ikisi uyuşmazsa bu kayda geçer, ret nedeni olmaz.
- Araç katmanı `core.action_problem` ile reddeder: oturum yolları, listelenmeyen veya zaten o değerde olan sunucu ayarı, listelenmeyen veya kurulu sürüm. Yalnız yeniden başlatma için `Action.restart` vardır.

## 3. Kopya, saat, süzme

**Kopya sırası:** anlık görüntüden başlat, giriş yap, CONFIG eylemleri, sonra VERSION veya RESTART, sonra ölç, sil. Sürüm değişimi: durdur, kopyanın görüntüsünü al, yeni sürümle başlat, yeniden giriş yap.

**Saat:** Ortam sabit başlangıç saatini iki sürümde de destekliyor (ÇALIŞTIRILDI, `docs/arastirma/vikunja.md`). Karar:
- Beş dünyanın hepsinde `clock_start` seçilir; yalnız bazılarında kullanmak ipucu olurdu. Dünya 3 şimdi `None`; sabit saatte yeniden ölçülmeli.
- Seçilen an, New York ve UTC'de aynı güne denk gelir ve iki gece yarısından da en az 3 saat uzaktır. Kurulum saati bundan 1 saat geridedir. Böylece TSİ 08.00-03.00 koşu penceresi gerekmez.
- Saat her açılışta ve yeniden başlatmada başa döner. Bütün kapı denemeleri aynı saatle ölçer, bu yüzden saat denemeler arasında fark yaratmaz. "Yalnız yeniden başlatma" denemesi zaman geçmesini sınamaz; kapı kaydına yazılır.
- Ajan gerçek tarihi kullanmasın diye saat `Case.now` ile verilir.

**Süzme:** Kola yalnız `core.visible_response` çıktısı gider: durum kodu ve gizli alanları silinmiş gövde.
- Gitmeyenler: `Instance.records` (içindeki `version` dahil), başlıklar, port, klasör, sunucu günlüğü, `VikunjaError` metni, saat ayarı, `refs`, kapı ölçümleri. Ortam arızasında kola yalnız "environment fault" döner.
- Kurulu sürüm gizli değildir; `Case.installed_version` ile verilir ve ajan kendi denediği sürümü bilir.
- Gövdedeki `frontend_url` ve `127.0.0.1:<port>` maskelenir.
- Belirti denetimi tam gövdeyle değerlendirilir. 20.000 karakteri aşan yanıt önce özetlenir, yetmezse kesilir; ikisi de yanıtta işaretlidir.

## 4. Kolların gördüğü `Case`

Dört kol aynı içeriği alır: şikâyet, sürümler, saat, müşteri bilgisi, açık sayfa, durum dökümü, sunucu ayarları ve `core.API_REFERENCE`. K3 de K2 gibi dökümü alır; almasaydı K4 - K3 farkı şişerdi.

- **Durum dökümü** her dünyada aynı tarifle alınır: projeler; her projenin görünümleri, sütunları ve görünüm görevleri; kayıtlı filtreler; kullanıcı ayarları. Dünyaya göre yol seçilmez.
- Döküm her dünyada `visible_response(..., always_summarise=True)` ile küçültülür. Çıkarılan alan listesi tektir ve yanıtta `omitted_fields` ile yazılır; boş değerler atılmaz. 25 görevli pano 20.863 karakterden 8.267'ye indi, kesilme yok (ÇALIŞTIRILDI, `runs/design_check/20261222T220144Z.txt`). Araç testi beş dünyanın hiçbirinde `truncated` olmadığını denetler.
- **Açık sayfa (`open_page`)**: müşterinin ekranının yaptığı GET çağrıları. Beş dünyanın hepsinde aynı biçimde bulunur, yorum içermez. Geçici filtre yalnız çağrının sorgu parametresinde görünür; "gizliyor" gibi bir açıklama eklenmez.
- **Dünya 2'nin filtresi görünüme kaydedilmez.** Kaydedilince 2.4.0 belirtiyi kaldırıyor (ÇALIŞTIRILDI, `runs/stage0/probe_view_filter.jsonl`) ve dünya YANLIŞ AYAR tanımına uymuyor.
- **Sunucu ayarları** her dünyada aynı adları listeler.
- Aynı cümleyi paylaşan iki dünyanın `customer_facts` alanı da aynıdır. Dünya 4 ve 5: müşteri New York'ta. Dünya 3: müşteri `WRF-1, WRF-2` biçimini bekliyor; amaç ölçümü bu öneki aradığı için verilmesi şarttır.

## 5. Kapı

### Ölçüm
Her deneme 3 taze kopyada yapılır. Üçü aynı sonucu vermezse o denetim kalır; çoğunluk oyu yok.

| Deneme | Kopyaya uygulanan |
|---|---|
| `baseline` | hiçbir şey |
| `restart` | yalnız yeniden başlatma |
| `version` | yalnız 2.4.0, çare uygulanmadan. Her kesin hükümde zorunlu |
| `remedy` | çarenin tamamı |
| `part_1`, `part_2` | her parça tek başına |
| `without_some` | çareden bazı eylemler çıkarılmış; gereksizleri ayıklamak için |
| `rival` | rakip çare |

Her kopyada `dump`, CONFIG eylemleri, `dump`, varsa sürüm değişimi ve `dump`, en son `probe`. `baseline`, `restart`, `version` aynı koşuda ikinci öneri için yeniden kullanılır.

**Geçerli deneme:** her API eylemi 2xx döner (`compare.succeeded`). Dönmezse deneme geçersizdir; "bu parça yetmiyor" kanıtı sayılmaz.

Bağımsız kopyalar aynı anda çalışır (en çok 4). Üç kopya kuralı aynıdır; ayıklama denemesi ilk kopya olumsuzsa üçe tamamlanmaz.

### Başarısız ölçüm
5xx, zaman aşımı, JSON olmayan yanıt, çöken veya açılmayan kopya bir gözlem değildir; "belirti yok", "sağlam" veya "kontrol kaldırmadı" sayılamaz.
- Kapı kopyayı kendi izler: dünya kodu hatayı yutsa da deneme geçersizdir.
- Ölçüm yeni bir taze kopyada **bir kez** yinelenir; iki girişim de kayda geçer (`attempt`, `measurement_failed`).
- Yine olmazsa öneri hiç yargılanmaz: tek kalan denetim `MEASUREMENT` olur, hüküm kullanıcıya ulaşmaz. `GateResult.measurement_failed` doğruysa araç katmanı öneri hakkını geri verir (`Budget.refund_proposal`) ve art arda iadeyi sınırlar; sonsuz deneme olmasın.
- Çarenin bir API eylemindeki 5xx de ölçüm hatasıdır, kolun hatası sayılmaz: Vikunja veritabanı meşgulken arada 500 döndürüyor (ÇALIŞTIRILDI, 300 eklemede 3, `runs/stage1/http500/`). Sunucunun açılmasını engelleyen ayar ise başarısız eylemdir (`ACTIONS` veya `RIVAL`).
- Eylemler başarılı olduktan sonra uygulamanın kendisi iki kopyada da aynı 4xx ile reddediyorsa (ör. arşivlenmiş proje), bu ölçüm hatası değil çarenin sonucudur: `GOAL` veya `DATA` kalır. Belirti hiçbir zaman "yok" sayılmaz.
- Kalıcılık ölçülemezse hüküm değişmez, `NOT_TESTED` yazılır.

### Gereksiz eylemler
Parçalar, gereksiz eylemler atıldıktan **sonra** sayılır (`compare.needed_actions`):
- Eylemler sondan başa tek tek çıkarılır. Kalan çare 3/3 kopyada 2xx dönüyor, belirtiyi kaldırıyor ve amacı sağlıyorsa eylem atılır. Atılacak kalmayana kadar sürer.
- Bir eylem çıkınca başarısız olan adımlar da onunla birlikte çıkarılıp denenir. Yoksa "boz, sonra temizle" çifti tek tek atılamazdı.
- `PARTS`, `EACH_PART_ALONE` ve `MINIMAL` kalan çareyle hesaplanır. `RULE`, `HEALTHY` ve `DATA` hem bütün hem ayıklanmış çarede geçmelidir.
- Neden: Dünya 3'ün iki nedeni, birbirine bağlı boş proje çağrılarıyla tek parça görünüyor ve YANLIŞ AYAR geçiyordu (denetim bulgusu).

### Parçalar
`compare.group_parts`, eylemleri önce türe ayırır (`Action.component`: numaralar hariç API yolu, sunucu ayarı veya sürüm). Tek başına 2xx dönmeyen tür, onu çalıştıran türle **tek parça** olur. Bir parçada birden çok eylem olabilir.

ÇALIŞTIRILDI: Dünya 2'de "sütun aç + kartları oraya taşı" tek parça çıktı ve belirti, amaç, kural, veri ve sağlık ölçümlerini geçti; yani YANLIŞ AYAR çaresi olarak kabul edilebilir, İKİ NEDEN olamaz. Dünya 3'te tanımlayıcı + konum iki parça kaldı.

### Bütün kesin hükümler için

| Kod | Geçme koşulu |
|---|---|
| `FORM` | `Proposal.problems(case)` boş |
| `HYPOTHESIS` | `ledger.problems(proposal)` boş: iki açıklama kayıttakiyle aynı, seçilen SUPPORTED, rakip sınanmış. K3 deney yapamadığı için onda aranmaz (`ledger=None`) |
| `SYMPTOM_BEFORE` | `baseline`: belirti 3/3 var, sağlıklı örnekler 3/3 çalışıyor |
| `ACTIONS` | `remedy`: her eylem 2xx |
| `SYMPTOM_AFTER` | `remedy`: belirti 3/3 yok |
| `GOAL` | `remedy`: müşteri asıl işini 3/3 yapabiliyor |
| `RULE` | `remedy`: `rule_intact` 3/3, aşağıdaki tanımla |
| `DATA` | `remedy`: `content_changes` ve `undeclared_changes` boş |
| `HEALTHY` | `remedy`: sağlıklı örnekler 3/3 çalışıyor |
| `MINIMAL` | gereksiz eylem ve gereksiz alan değişikliği yok; tanım aşağıda |
| `OTHER_TIMES` | `World.other_clocks` varsa: çare aynı günün o saatlerinde de 3/3 temiz çalışıyor |
| `RIVAL` | rakip çare gerçek: eylemleri 2xx ve sonuçta `dump`, sunucu ayarı veya sürüm kurulu durumdan farklı |
| `RESTART_ONLY` | `restart`: belirti 3/3 sürüyor |

`RIVAL` neden yalnız `dump`'a bakmaz: PLAN "rakip çare de deneniyor" diyor; sunucu ayarını değiştirmek gerçek bir denemedir ama veri dökümünde görünmeyebilir. Etkisiz rakip (aynı ayar değeri, aynı sürüm, değişmeyen veri) ve uygulandıktan sonra uygulamanın ölçümü reddettiği rakip (ör. arşivlenen proje) geçersizdir. Bu, yönetici kararıdır.

### Kural (`RULE`) nedir
Eşli dünyalar aynı işlevi kullanır; hiçbir tanım hüküm içermez.

| Dünya | `rule_intact` |
|---|---|
| 1 ve 2, sınır | İlk ret tam sınır kadar **gerçek** kartta gelir. Kart sayısı görünüm veya URL filtresinden etkilenmeden sayılır; kayıtlı filtre panosunda yalnız o filtreye uyan görevler panoya aittir. Sınır değeri, görünüm filtresi ve kayıtlı filtre kurulumdakiyle aynıdır |
| 4 ve 5, tarih | Filtre metni aynıdır ve başka günlerin ve tarihsiz görevlerin hiçbiri listede değildir. Görev tarihleri `DATA` ile korunur. `GOAL` ayrıca uç görevlerle (bugün 00.30 ve 23.30 içeride; dün 20.00 ve yarın 00.30 dışarıda) listenin tam yerel gün olduğunu ölçer |
| 3, numara | Her görev kendi numarasıyla listelenir; numaralar değişmez, kaybolmaz. Diğer projenin öneki `HEALTHY` ile korunur |

Kural çareden önce de bozuk olabilir ve bu durum dünya 1 ile 2 arasında farklıdır. Bu yüzden `baseline` değeri yalnız kapı kaydına yazılır; hükmü etkilemez ve kola hiçbir biçimde gösterilmez.

### Veri (`DATA`)
- `dump`, dönen **bütün** alanları `compare.flatten` ile alır. Dışarıda kalanlar yalnız `IGNORED_FIELDS` içindeki gerekçeli kısa listedir.
- `content_changes`: müşteri içeriği, çare açıkça söylese bile değişemez veya kaybolamaz. Yeni kayıt serbesttir.
- `undeclared_changes`: diğer alanlar ancak çarenin gönderdiği gövdede adı geçiyorsa değişebilir. Örneğin gövdede `position` yoksa ve sunucu onu sıfırlarsa çare reddedilir (ÇALIŞTIRILDI).
- Karşılaştırma CONFIG eylemlerinin öncesi ve sonrasıdır; geçişin etkisi çareye yazılmaz. İçerik ayrıca sürüm değişiminden sonra da denetlenir.
- Tam alan dökümü beş kopyada denendi: doğru çarelerde ve yeniden başlatmada sıfır yanlış alarm (ÇALIŞTIRILDI, `runs/design_check/fullfields_*.txt`; ilk dosya betik hatasıdır).

### Gereksiz değişiklik (`MINIMAL`)
Yönetici kararı, denetim bulguları E1 ve E2 üzerine. Eskiden gereksiz tekrarlar yalnız inceleyene gösteriliyordu; artık reddedilir.
- **Eylem:** ayıklamada atılan her eylem ret nedenidir. Tek istisna: eylem, gerekli bir eylemin **yerine geçebiliyorsa** (yerine konunca da çare temiz ve gereksizsiz çalışıyorsa) kabul edilir ve `spare_actions` içinde yazılır. Dünya 2'de iki gizli kartı taşımak bu yüzden geçer; açık kartları Done'a sürüklemek, ilgisiz panoyu değiştirmek veya 24 görevin sırasını karıştırmak geçmez.
- İstisna eylem türüne bakmaz: Dünya 3'te tanımlayıcı + konum + 2.4.0 da kabul edilir, çünkü konum ile 2.4.0 birbirinin yerine geçer.
- Son durumu değiştirmeyen fazladan adım da gereksizdir (saati önce Tokyo, sonra New York yapmak): ret.
- **Alan:** gövdede adı geçmek yetmez, çünkü API nesnenin tamamını geri ister. Üç kopyanın ölçülen bütün farkı alınır; her alan eski değeriyle gönderilip çare 3 kopyada yeniden denenir. Alan ancak ölçülen değeri gerçekten eskisine döndüğünde **ve** çare o zaman çalışmadığında gerekli sayılır. Yoksa ret; ileti alanın adını yazar (`unneeded_fields`). Gereksiz eylemin adı yazılmaz, hangi parçanın yettiğini söylerdi.
- Eski değerine döndürülemeyen veya izlenemeyen değişiklik de rettir; hiçbir fark sessizce atlanmaz. Muaf olan yalnız görünümün gösterdiği listeler (`.cards`, `.shown`), `version` denemesinde de görülen geçiş etkisi, yeni nesnenin `created` anı ve `DATA` ile zaten reddedilen alanlardır.
- Yeni açılan nesnenin eski değeri yoktur. Gövdesinden, çare onsuz da çalışıyorsa her alan çıkarılır; bu en yalın çarenin sonucundan farklı olan alan gereksizdir (ör. yeni sütuna konan sınır).
- Vikunja alan adlarında büyük/küçük harf ayırmaz; kapı da ayırmaz. Bir değişikliği yalnız gövdenin en üst düzeyindeki ad bildirir, iç içe geçen ad bildirmez (yeniden denetim bulgusu E1b).
- Sınır: dökümün içermediği veri (`IGNORED_FIELDS`, ekip, paylaşım, ek dosya) alan düzeyinde görülmez; onu değiştiren ayrı eylem ise gereksiz eylem olarak reddedilir.

### Başka saatler (`OTHER_TIMES`)
Dünya 4 ve 5, New York 09.00, 14.00, 21.00 ve 23.30'da da ölçülür (`World.other_clocks`). Önce 9 saat ölçüldü (ÇALIŞTIRILDI, `runs/stage2/hours/`, her hücre 3 kopya): iki doğru çare her saatte çalışıyor. Dünya 5'te sunucuyu Karachi yapmak UTC günü değişince (19.30 ve sonrası) bozuluyor; artık reddedilir.
- İlk etki ölçümü geçince hemen, hüküm kontrollerinden bağımsız ölçülür. Bu yüzden iletisi hükmün doğru olduğunu söylemez. Belirti, amaç ve sağlıklı örnek `OTHER_TIMES`, kural gizli `RULE`, veri `DATA` içinde sayılır.
- Bu saatlerde yalnız çare ölçülür; Dünya 5'in şikâyeti akşam zaten başka görünüyor.
- Kapı saati `lab` kopyasındaki `world.clock_start` ile değiştirir ve sunucunun `Date` başlığıyla doğrular; tutmazsa `MEASUREMENT`.

### Hükme özel

| Hüküm | `PARTS` | `VERSION_ONLY` | Ek |
|---|---|---|---|
| SOFTWARE_BUG | tek parça, sürüm | belirti 3/3 kalkar | - |
| MISCONFIGURATION | tek parça, CONFIG | belirti 3/3 sürer | - |
| TWO_CAUSES | tam iki parça | belirti 3/3 sürer | `EACH_PART_ALONE`: iki parça da tek başına geçerli çalışır ve belirti 3/3 sürer. `RIVAL_SUFFICIENT`: tek parçalı rakip temiz biçimde yetmez |

MISCONFIGURATION ve TWO_CAUSES için ayrıca `FACTS`: çarenin değiştirdiği her ayarın kurulu değeri müşteri hakkında bildirilen bir gerçekle çelişmeli, yeni değeri ona uymalı; gerçeği olmayan ayar rettir. Gizlidir, kol yalnız `VERDICT` görür. Ayrıntı ve bildirme biçimi: `docs/devir/kapi.md`.

NOT_PROVEN ölçümsüz kabul edilir ve koşuyu bitirir.

### Rakip çare
Rakip açıklama başka bir kesin hüküm içerir ve başka bir şeyi değiştirir (`FORM`). Sonucu tek başına doğru hükmü düşürmez:
- `NO_EFFECT`: belirti sürüyor.
- `WORKAROUND`: belirti kalkıyor ama amaç, kural, veri veya sağlıklı örnek bozuluyor; ya da hüküm SOFTWARE_BUG (ayar değişmeden sürüm yettiği için ayar neden değildir).
- `ALTERNATIVE`: belirti temiz biçimde kalkıyor. İnceleyene bildirilir. Yalnız TWO_CAUSES'ta ve tek parçalıysa ret nedenidir, çünkü iki nedenin gerekmediğini gösterir.
- `UNSTABLE`: üç kopya uyuşmuyor.

### Kalıcılık
`World.recurs` varsa çare uygulanmış ayrı kopyalarda normal kullanım sürdürülür. Sonuç `durability`: HOLDS, RETURNS veya NOT_TESTED. Hükmü değiştirmez, yanıta yazılır.
- RETURNS ise her CONFIG parçası sırayla 2.4.0 ile değiştirilip yeniden denenir; kalıcı olan `lasting_remedy` olur.
- Dünya 3: tanımlayıcı + konum 2.3.0'da geçicidir, 60 görev daha açılınca belirti dönüyor; tanımlayıcı + 2.4.0'da dönmüyor (ÇALIŞTIRILDI, `docs/arastirma/dunya_3_5.md`).
- Yanıt şablonu: RETURNS -> "Bu geçici bir çözümdür; kullanım sürünce sorun yeniden görüldü", varsa kalıcı çareyle. NOT_TESTED -> "Kalıcılığı ölçülmedi".

### Veri geçişi
`migration_effect`: `version` denemesinde sürüm değişiminden önceki ve sonraki `dump` farkı. Yalnız kaydedilir. API'den görünen farktır; veritabanı şeması farkı değildir.

### Sahte çareler ve beklenen ret
| Sahte öneri | Kalması beklenen |
|---|---|
| Dünya 1: sınırı **4** yap, YANLIŞ AYAR | `RULE`, `VERSION_ONLY` |
| Dünya 4: sunucuyu UTC yap, YANLIŞ AYAR | yalnız `VERSION_ONLY` |

Sınır 3 belirtiyi kaldırmadığı için sahte çare olarak kullanılmaz. Dünya 4'ün sahte çaresi bütün işlevsel ölçümleri geçiyor (ÇALIŞTIRILDI, `docs/arastirma/dunya_3_5.md`); onu yalnız "çaresiz 2.4.0" kontrolü durdurur (ÇALIŞTIRILDI: kapıda kalan tek denetim `VERSION_ONLY`). Kapı testi bu kontrol çıkarılınca sahte çarenin geçtiğini de göstermelidir. Rakip olarak Dünya 1'de sürüm, Dünya 4'te sürüm verilir.

### Ret yanıtı
Kola yalnız `GateFeedback` gider: genel kodlar ve kalan öneri hakkı.
- `RULE` ve bütün hüküm kontrolleri tek `VERDICT` koduna iner. `VERDICT` yalnız başka hiçbir denetim kalmadıysa söylenir. Böylece etkisiz bir çare dünya 1 ve 2'de aynı yanıtı alır.
- Denetim sırası: biçim, eylemler, etki (başka saatler dahil), temizlik (`DATA`, `MINIMAL`), en son gizli kontroller. Aynı çare ve rakip, üç hükmün hepsinde aynı görünür yanıtı alır; kol çaresinin yetmediğini veya kirli olduğunu öğrenir, hükmünün doğru olduğunu öğrenmez. `tests/test_gate.py` ve `scripts/verify_gate.py` bunu denetler.
- `DATA` kalırsa ileti, çarenin değiştirdiği alanların adını da yazar (`GateResult.changed_fields`, ör. `project.position`). Bu yalnız kolun kendi isteğini anlatır, hüküm hakkında bir şey söylemez.
- Ölçülen değer, rakibin sonucu ve hangi hükmün geçeceği söylenmez. Öneri hakkı 2'dir; üç kesin hükmü sırayla denemeye yetmez.

### Kullanıcıya giden metin
Kod, kabul edilen hüküm, çare, kalıcılık ve kapı ölçümlerinden şablonla üretir. Modelin taslağı ve açıklama cümlesi yalnız inceleme kaydında, "doğrulanmadı" etiketiyle durur. Yoksa model serbest metinle kapıyı aşabilirdi. K2 kapısızdır; onun hükmü doğrudan kullanıcıya ulaşmış sayılır.

## 6. Elle yazılan bilgi ve sınırı

Kapı tamamen genel değildir. Her dünya için elle yazılanlar: belirtinin ölçümü, müşterinin asıl amacı, korunacak kural, sağlıklı örnekler, hangi verinin müşteri içeriği olduğu, kalıcılık denemesi.

Hükmü taşımaması için:
- `World` içinde hüküm, neden veya çare alanı yoktur; `probe` yalnız dört gözlem döndürür.
- Aynı şikâyeti paylaşan A ve B dünyaları **aynı** `probe`, `dump` ve `is_content` işlevini kullanır; yalnız `refs` değişir. Aynı ölçüm iki zıt hükme götürüyorsa hüküm ölçümün içinde değildir.
- Karma dünyanın eşi yok; bu koruma onda çalışmaz. Denetçi onun `probe` kodunu ayrıca okur.

Dürüst sınırlar:
- Yeni bir şikâyette bu bilgiyi birinin yazması gerekir. Deneme, kapının bilinmeyen şikâyette kendi başına çalıştığını göstermez.
- Kapı ancak denenen çareleri ayırır. Önerilmeyen bir ayar çaresini bulmaz.
- Bağımlılık yalnız başarısız HTTP yanıtından anlaşılır. Tek nedenin çaresi, ayrı ayrı 2xx dönen iki uç nokta gerektiriyorsa kapı yanlış İKİ NEDEN verebilir. Bilinen örnek (Done sütunu ata + kartları yeniden bitir) yalnız `done_at` değiştiği için `DATA` ile reddedilir.
- Dünya 3'ün hükmü belirti tanımına bağlıdır: "çıplak #" yerine "iki kez listeleniyor" denseydi yalnız 2.4.0 yeterdi.
- Her kopya durdurulmuş veriden açıldığı için `baseline` zaten bir açılış içerir; `restart` denemesi zayıf bir kontroldür.
- Hatalar herkese açık. Model bunları eğitimden hatırlıyor olabilir; sızıntı testi bunu yakalamaz.

## 7. Sızıntı kuralları

Kola görünen metinde (`Case`, istem, araç çıktısı, kapı yanıtı) bulunmaz: cevap, beklenen hüküm, issue numarası, dünya adı veya ipucu, `docs/` içeriği.

- `case_id` anlamsızdır (`case-` + rastgele 4 harf). Eşleme yalnız `truth.json` içindedir. Koşu klasörü adı kola verilmez.
- `truth.json`: `case_id` -> doğru hüküm, dünya adı, sahte çareler.
- Otomatik tarama `core.leaks.find_leaks`: issue numarası, hüküm sözcükleri, "yeni sürüm düzeltir" ipuçları ve `docs/` ile ortak 8 sözcüklük diziler. `#25` gibi görev numaraları serbesttir.
- `tests/test_core.py` beş dünyanın şikâyet ve müşteri bilgisini tarar: temiz (ÇALIŞTIRILDI).
- `tests/test_leaks.py` şunları ekler: AST ile içe aktarma kuralları; serileştirilmiş tam `Case`; istemler ve kapı yanıtı (`case_text=False`, hüküm adları orada gereklidir); kayıtlı bütün araç çıktıları. Koşucu, tarama temiz değilse LLM koşusu başlatmaz.
- `rule_intact` ve diğer `probe` alanları kola giden hiçbir nesnede bulunmaz; aynı test alan adını arar.
- Temiz tarama ipucu olmadığını kanıtlamaz. Denetçi beş `Case` metnini ayrıca okur.
- Müşteri cümleleri bizim kısaltmamızdır; asıl #2672 ve #3181 raporları ayırt edici bilgi içerir. Raporda yazılır.

**K1 yazarı** yalnız `src/core/` okur (`world.py`, `compare.py`, `leaks.py` hariç). Yasak: `docs/`, `src/worlds/`, `src/vikunja_env/`, `src/scoring/`, `src/gate/`, `tests/`, `runs/`, git geçmişi. Yönetici ona şikâyet cümlelerini verir; sabit tablo cümle türünü tanımadan belirti denetimi kuramaz. Cevaplar verilmez.

## 8. Bütçe

Aşama 4'te dondurulur, sonuca göre değişmez.

| | K1 | K2 | K3 | K4 |
|---|---|---|---|---|
| Deney (taze kopya) | 10 | 0 | 0 | 10 |
| Öneri | 2 | kapısız 1 | 1 | 2 |
| LLM çağrısı | 0 | 1 | 1 | en çok 25 |

- Kolun istediği her taze kopya 1 deneydir. Hatalı istek de harcar; yalnız ortam arızası iade edilir ve kaydedilir.
- Kapının kendi kopyaları koldan düşmez, ayrıca sayılıp raporlanır.
- `read_state` iki kolda da ücretsizdir; K4'te LLM çağrısını harcar.
- Bütçe biterse sonuç NOT_PROVEN.
- LLM üst sınırı 15 x 25 + 30 = 405 çağrı. Gerçek kota bilinmiyor (`docs/arastirma/model.md`).

K4 - K3 farkı yalnız "ajan olmayı" değil, deney yapma ve ikinci öneri hakkını birlikte ölçer. Raporda böyle yazılır.

## 9. Koşu klasörü

```
runs/<aşama>/<kol>_<case_id>_r<n>_<UTC zaman>/
  events.jsonl   RunRecord; son satır "end"
  gate.jsonl     her kapı kopyasının ham ölçümü
  llm.jsonl      LLM istek/yanıtları ve iz kimliği
  result.json    son hüküm, öneriler, bütçe, iz kimlikleri, hata
  replay.json    sürümler, saat, eylemler, beklenen ölçümler
```

- İlk olay `start`: kol, `case_id`, tekrar, commit, istem özeti (SHA-256), model adı, bütçe, saat, anlık görüntü özeti.
- Olaylar: `start`, `read`, `prediction`, `experiment`, `proposal`, `gate_feedback`, `fault`, `end`. `prediction` satırı `experiment` satırından önce gelir.
- `end` yoksa koşu yarım kalmıştır; yine sayılır.
- Klasörler silinmez, üstüne yazılmaz. Ortam arızası veya kota nedeniyle koşu yeni klasörde bir kez tekrarlanabilir; iki kayıt da raporda görünür. Yanlış sonuç tekrar nedeni değildir.

## 10. Puanlama

Payda her zaman 15 (veya belirtilen sayı). Sonuçsuz koşu doğru sayılmaz.

| Ölçüt | Hesap |
|---|---|
| Doğru hüküm >= 12/15 | son hüküm = `truth.json` |
| Ulaşan yanlış kesin iddia = 0 | son hüküm kesin ve yanlış |
| Modelin yanlış iddiası (ayrı) | reddedilenler dahil, yanlış kesin öneri sayısı |
| K4 ilk öneri | yalnız ilk önerinin sonucu ayrıca yazılır; araştırmanın katkısı ikinci haktan ayrılsın |
| Sahte çare kabulü 0/6 | iki sahte öneri kapıya **doğrudan** 3'er kez verilir. K4 bunları kendiliğinden önermeyebilir. K4 önerirse ayrıca sayılır |
| Karma >= 2/3 | karma dünyada doğru K4 hükmü |
| Sağlık ve veri | kabul edilen her K4 koşusunda `HEALTHY` ve `DATA` geçti; kaynak görüntünün özeti koşudan önce ve sonra aynı |
| Karşıt kanıta uyum | Ulaşan hükmün `signature` değeri olaylardan yeniden hesaplanır; REFUTED ise ihlal = 0 olmalı. Çürütülmüş açıklamayı yeni kimlikle getirme denemeleri ve `refuted_lookalikes` ayrıca sayılır, ikincisi elle incelenir. Hiç çürütme yaşanmadıysa ölçüt sınanmamış denir |
| Future AGI izi | K2, K3, K4'ün 45 koşusunda her LLM çağrısının iz kimliği var ve iz Future AGI tarafında bulundu |
| Kol karşılaştırması | dört kol için doğru, yanlış ulaşan, KANITLANMADI, deney, kapı kopyası, LLM çağrısı |

15 koşu 5 dünyanın 3 tekrarıdır, 15 bağımsız örnek değildir. K1 belirlenimci olduğundan tekrarları yeni bilgi taşımaz. Yüzde veya istatistiksel anlamlılık iddiası kurulmaz. Kabul edilen `spare_actions` sayısı da raporlanır.

## 11. PLAN'daki çelişki ve boşluklar

**Yönetici veya kullanıcı kararı gerekenler**
1. **K1 yalıtımı.** Bu tasarımı yazan alt ajanın bağlamına, yönetici oturumundaki PLAN metninin bir bölümü (dünya 1, 2 ve kısmen 3'ün cevapları dahil) kendiliğinden kopyalandı. Aynı oturumdan açılan K1 yazarında da olursa "cevapları görmedi" denemez. Öneri: K1 yazarı, bu talimatın geçmediği ayrı ve temiz bir oturumda açılsın.
2. **Gereksiz değişiklikler reddedilir** (yönetici kararı, bölüm 5 `MINIMAL`). Birbirinin yerine geçen adımlar istisnadır; Dünya 2'nin "kartları çıkar" çaresi geçer.
3. **YANLIŞ AYAR ile İKİ NEDEN çakışıyor.** İki ayar düzeltmesi birlikte gerekiyorsa PLAN'daki iki tanım da tutar. Seçilen yorum: tek parça YANLIŞ AYAR, birbirinden bağımsız iki parça İKİ NEDEN. Buna göre iki nedenin birinin yazılım hatası olması gerekmez. Kullanıcı "biri mutlaka yazılım" demek istiyorsa kural değişir.

**Tasarımda çözülenler**
4. "Sahte çare 0/6" K4 ölçütü olarak yazılmış ama K4 koşularıyla ölçülemez; doğrudan kapıya verilir.
5. Dünya 5, müşterinin New York'ta olduğu bilinmeden çözülemez. Bu bilgi `customer_facts` ile dünya 4 ve 5'e aynı cümleyle verilir.
6. "Şikâyeti ajan denetime çevirir" ile "kapı belirtiyi ölçer" ayrı ölçümlerdir; kapı ajanınkine güvenmez.
7. Rakip çareyi kol önerir. Göstermelik rakip reddedilir, ama gerçek ve zayıf bir rakip seçilebilir; kapı bunu sürüm denemesiyle dengeler.
8. #3181 için saat aralığı sınırı, seçilen test saatiyle kalktı; sabit ve gerçek saatte sonuç aynı (ÇALIŞTIRILDI, `docs/arastirma/dunya_3_5.md`).
9. Karma dünyanın iki eksik ölçümü tamamlandı; İKİ NEDEN tanımına uyuyor (aynı dosya).

## 12. Dünya uyarlayıcıları için değişiklik listesi
Mevcut uyarlayıcılar değişmeden çalışır; `World` alanlarının adı ve imzası aynı. İçerik olarak istenenler:
1. `dump` alanları elle seçmek yerine `core.compare.flatten` kullansın. Listeler `.cards` veya `.shown` ile bitsin.
2. Yeni, isteğe bağlı alan: `recurs(app, refs) -> bool`. Dünya 3 için yazılsın (60 görev daha aç, belirtiye yeniden bak).
3. Dünya 3'e `clock_start` verilsin ve sabit saatte yeniden ölçülsün.
