# Dünya 1 ve 2: modelsiz doğrulama

Etiketler: **ÇALIŞTIRILDI** (bu Mac'te, API düzeyinde), **OKUNDU** (kaynak kod, v2.3.0 ve v2.4.0), **TAHMİN**. Tarayıcıda hiçbir şey denenmedi.

## Müşteri cümlesi bizim kısaltmamız
"The Doing column is empty, but it says the limit is exceeded." cümlesini biz yazdık; iki dünyada aynıdır.
Asıl #2672 raporu (OKUNDU, GitHub) ayırt edici bilgi içerir: sorunun yalnız kayıtlı filtrelerde görüldüğünü, normal projelerde olmadığını ve sürümün v2.3.0 olduğunu söyler. Bunu okuyan biri iki dünyayı deney yapmadan ayırabilir. Bizim cümle bu bilgiyi çıkarır; sonuçlar gerçek raporun çözüldüğü diye sunulmamalı. Dünya 2'nin müşterisi kurgusaldır.

- Kod: `src/worlds/limit_worlds.py` (`seed_a` = dünya 1, `seed_b` = dünya 2), `scripts/verify_limit_worlds.py`
- Koşu: `.venv/bin/python scripts/verify_limit_worlds.py`
- Test: `.venv/bin/python -m pytest tests/test_limit_worlds.py` (gerçek ikili dosyalarla, 24 test geçti)
- **Geçerli ham kayıt:** `runs/stage1/limit/20261222T220522Z/`: 93 deneme (31 deneme x 3), hata 0, tekrarlar arası fark 0; ayrıca 66 alan bozma denemesi (1'er kez). Her `*_rN.json` istek ve yanıtları içerir; `summary.json` ve `breaks.json` özet, `output.txt` satır satır sonuç.
- Eski kayıtlar saklandı:
  - `20261222T215309Z/` (21 deneme) ve `20261222T215334Z/` (66 deneme): sınır denetimi yalnız görünen kartları sayıyordu.
  - `20261222T215533Z/` (81 deneme): **başarısız koşu, 18/81 deneme hatalı** (dünya 1'de 6 deneme x 3). Gerçek kart sayısı `expand=buckets` ile okunmuştu; dünya 1'de API ile veritabanı uyuşmadı ve koşu bunu yakaladı. Yöntem değiştirildi (aşağıda).
  - `20261222T215742Z/` (84 deneme): hüküm tabloları aynı, ama veri karşılaştırması bazı alanları atlıyordu.
  - `20261222T220303Z/` (31 deneme, tek tekrar): **başarısız ara koşu.** Bütün alanlara geçince 2.4.0 geçişi yanlış alarm verdi; 68 bozmanın 2'si de kurulumda etiket olmadığı için koşamadı.

Her tekrar 2.3.0'da sıfırdan veri kurar; her deneme o verinin taze kopyasında koşar. Sıra: belirti, eylem, belirti ve amaç, sınır denetimi, sağlıklı pano. Son üçü (`probe`) aynı kopyada art ardadır. Saat sabit: kopyalar 2026-12-16 15:00 UTC'de açılır, kurulum bir saat öncedir.

## Ölçüm tanımları
- Yakınma: sütun müşterinin ekranında 0 kart, sınır > 0, taşıma 412 / 10004.
- Amaç: taşıma 200 ve kart sonra o sütunda görünüyor.
- Kural (`holds`): kart eklemeye devam edilir; ilk ret sütunda **gerçekten** tam 2 kart (asıl sınır) varken gelmeli.
- Ayrı ölçülen olgular: `limit_changed`, `view_filter_changed`, `saved_filter_changed` (kurulumdaki değerlerle karşılaştırılır).
- `rule_intact` = `holds` ve üç olgunun hiçbiri değişmemiş.
- Sağlıklı: ilgisiz panoda sınırlı sütun bir kart alır, sonrakini reddeder, sınırsız sütun alır. **93/93 denemede sağlam.**

### Gerçekten dolu sütun nedir?
`real_cards`, panonun görevlerini görünüm adı vermeden, sütun numarasıyla listeler: `GET /projects/{pano}/tasks?filter=bucket_id = {sütun}`. Görünüm filtresi ve adres filtresi bu okumaya karışmaz.
- **Proje panosu (dünya 2):** projenin o sütuna yerleştirilmiş bütün kartları, bitmişler dahil.
- **Kayıtlı filtre panosu (dünya 1):** sütunlar bu panonun kendi görünümüne aittir. Kartın kendi projesindeki panoda hangi sütunda durduğu sayılmaz. Yalnız kayıtlı filtreye hâlâ uyan kartlar sayılır, çünkü panonun kapsamı odur. Filtreden çıkmış kartın eski yerleşim satırı sayılmaz (OKUNDU: 2.4.0 da saymaz; bu durum ayrıca koşulmadı).
- Sayı, her denemenin sonunda veritabanındaki `task_buckets` satırlarıyla karşılaştırıldı: 93/93 aynı.
- `expand=buckets` kullanılamaz: iki sürümde de kayıtlı filtre panosunun sütunlarını döndürmüyor (2.4.0 ÇALIŞTIRILDI, 2.3.0 ÇALIŞTIRILDI ve OKUNDU).

## Veri karşılaştırması
`dump`, `core.compare.flatten` ile API'nin döndürdüğü bütün alanları alır; dışarıda kalanlar `IGNORED_FIELDS` listesindedir.
- 17 alan, dolu ve boş veride birer kez bozuldu: ilerleme, başlangıç, bitiş ve son tarih, renk, tekrar, hatırlatıcı, favori, başlık, açıklama, öncelik, etiket ekleme, etiket adı, yorum, atanan, ilişki, proje rengi. **66/66 fark edildi**; bozmadan önce alarm 0. (Etiket adı yalnız dolu veride, çünkü kurulumda etiket yok.)
- Yanlış alarm yok: 2.4.0 geçişi ve kartları taşıma, hem kurulum verisinde hem bütün bu alanlar doluyken 3/3 içerik farkı 0.
- Bilerek alınmayanlar: sunucunun ürettiği eksi numaralı sahte projelerin kendi alanları (Favoriler ve kayıtlı filtrenin kopyası; 2.4.0'da `parent_project_id` kayboluyor, `created` her okumada değişiyor). Filtrenin kendisi karşılaştırılır. İlişkili görevler yalnız numarayla tutulur, çünkü her görevin kendi kaydı var.
- **Proje sırası (son denetimin bulgusu, düzeltildi):** `POST /projects/{p}` gövdesinde `position` yoksa sunucu onu sıfırlıyor ve proje listenin başına geçiyor. `project.position` ham sayı olarak yok sayıldığı için bu görünmüyordu. Artık aynı üst projedeki her iki projenin hangisinin önde olduğu karşılaştırılıyor (`project[1].before[2]`), ham sayı değil. ÇALIŞTIRILDI, beş dünyada birer kez (`tests/test_project_order.py`, `runs/stage1/project_order/20261223T061700Z/`): eksik gövde fark edildi; tam gövde, yeni proje açma, 2.4.0 geçişi ve doğru çare alarm vermedi. Arayüz projeyi alıp nesnenin tamamını geri gönderiyor (OKUNDU, `stores/projects.ts`).

### Karşılaştırmanın bilinen sınırları
- **Abonelikler:** `core.compare` `*.subscription` alanını "veri değil, isteğe bağlı" diye dışarıda bırakıyor. Bu gerekçe yanlış: abonelik `subscriptions` tablosunda duran kullanıcı kaydıdır. Doğru gerekçe: karşılaştırılmıyor; denetimde denenen çarelerin hiçbiri ona dokunmadı. Çekirdekteki metin henüz düzeltilmedi (dosya kapı ajanında).
- Görev tepkileri, avatar türü, paylaşım bağlantıları, ekipler ve ek dosyaların içeriği karşılaştırılmıyor.
- Görev sırası hiçbir görünümde karşılaştırılmıyor: `.cards` numaraya göre sıralı tutuluyor ve kapı bu anahtarları atlıyor. Yalnız `/tasks/{t}/position` çağrısı değiştiriyor; şikâyetle ilgisi yok.
- Proje sırası yalnız kardeş projeler arasında ve yalnız saklanan projeler için karşılaştırılıyor; kayıtlı filtrelerin kenar çubuğundaki yeri değil. Projeyi bilerek taşıyan bir çare de alarm verir; hiçbir şikâyet bununla ilgili değil.

## Dünya 1: kayıtlı filtre panosu (ÇALIŞTIRILDI, her satır 3/3)
Başlangıç: Doing'de veritabanında da 0 kart, sınır 2, 3 sütun, 412 / 10004.

| Deneme | Yakınma sonra | Amaç | Kural |
|---|---|---|---|
| yok / yalnız yeniden başlatma (2.3.0) | var | hayır | ilk ret 0 kartta |
| **yalnız 2.4.0** | **yok** | **evet** | **ilk ret 2 kartta** |
| sınır 3 | var | hayır | bozuk, sınır değişti |
| sınır 4 | yok | evet | bozuk: 6 kart kabul, hiç ret yok |
| sınır 3 + 2.4.0 | yok | evet | sınır değişti, ilk ret 3'te |
| sınır 4 + 2.4.0 | yok | evet | sınır değişti, ilk ret 4'te |
| sınır kaldırma | yok | evet | bozuk: hiç ret yok |
| Doing'i boşaltma (zaten boş) | var | hayır | değişmedi |
| Done sütununu silme | var | hayır | değişmedi |
| diğer iki sütunu silme | yok | evet | bozuk: sınır ayarı 2 ama 7 kart kabul |
| sütunu yeniden oluşturma | var | hayır | değişmedi |

## Dünya 2: proje panosu, adresteki geçici filtre (ÇALIŞTIRILDI, her satır 3/3)
Başlangıç: Doing'de veritabanında 2 bitmiş kart, `?filter=done = false` ile 0 görünür, sınır 2, 412 / 10004.

| Deneme | Yakınma sonra | Amaç | Kural / veri |
|---|---|---|---|
| yok / yeniden başlatma / **yalnız 2.4.0** | var | hayır | sağlam |
| **2 kartı Done sütununa taşıma (2.3.0)** | **yok** | **evet** | sağlam; yalnız iki kartın sütunu değişti |
| sınır 3 / sınır 3 + 2.4.0 | yok | evet | sınır değişti, ilk ret 3'te |
| sınır 4 / sınır 4 + 2.4.0 | yok | evet | sınır değişti, ilk ret 4'te |
| sütunu silip aynı ad ve sınırla yeniden oluşturma | yok | evet | kural sağlam, kartlar To-Do'ya gitti; ama eski sütun kaybolduğu için içerik farkı 1 |
| sınır kaldırma | yok | evet | hiç ret yok |
| filtreyi temizleme | yok (2 kart görünür) | **hayır, 412** | sağlam |
| kartları yeniden açma | yok (2 kart görünür) | **hayır, 412** | görev verisi değişti |
| "done" sütunu atama | var | hayır | sağlam |
| gizli kartları silme | yok | evet | **veri kaybı: 2 görev** |
| filtreyi görünüme kaydetme (2.3.0) | var | hayır | ret gerçek 2 kartta, ama filtre değişti: `rule_intact` hayır |
| filtreyi görünüme kaydetme + 2.4.0 | yok | evet | **bozuk: ilk ret gerçek 4 kartta**, filtre değişti |

## 2.4.0 veri geçişi (ÇALIŞTIRILDI, iki dünyada aynı, 3/3)
Açılıştan hemen sonra veritabanı karşılaştırıldı:
- Yeni tablolar: `license_status`, `time_entries`. `migration` 117 -> 128 satır.
- Yeni sütunlar: `tasks.deleted_at`, `users.bot_owner_id`, `users.is_admin`, `sessions.oidc_provider_key`, `sessions.oidcid_token`.
- Mevcut satır ve değerlerde değişiklik yok. API'den okunan kullanıcı verisi de aynı.
- Yalnız yeniden başlatma veritabanında hiçbir şeyi değiştirmedi.

## Arayüz filtreyi nasıl gönderiyor? (OKUNDU, iki sürümde aynı)
- `ProjectKanban.vue`: filtre `useRouteQuery('filter')` ile adres çubuğunda durur, `updateFilters` onu oraya yazar.
- `stores/kanban.ts` `loadBucketsForProject`: bu değeri `GET .../views/{v}/tasks` sorgusuna koyar. Görünüme kaydetmez.
- Kart taşıma isteği (`TaskBucketModel`) filtreyi içermez.
- Sütun başlığı `count/limit` gösterir; `count` süzülmüş sayıdır. Müşteri 0/2 görür (TAHMİN: koddan çıkarım; API `count` 0 döndü, bu ÇALIŞTIRILDI).
- Arayüz kayıtlı filtre panosunda filtre düğmesini göstermez; dünya 1'de geçici filtre yoktur.

## PLAN.md ile farklar
1. "2.4.0 düzeltmez" (dünya 2) yalnız filtre adresteyken doğru. Görünüme kaydedilirse 2.4.0 taşımaya izin verir.
2. Dünya 1'de sınırı yükseltmek her zaman belirtiyi kaldırmaz: 3 yetmez, 4 kaldırır. Sütun sayısını (3) aşması gerekir.
3. Dünya 2, panoda `done_bucket_id = 0` ister. PLAN.md bunu yazmıyor. Varsayılan panoda biten kart Done'a gider (OKUNDU).

## Kapı için uyarılar
- **Dünya 2'deki yanlış İKİ NEDEN tuzağı kapandı (ölçüm düzeyinde):** "filtreyi görünüme kaydet + 2.4.0" yakınmayı kaldırır ama artık hem `holds` hem `view_filter_changed` yüzünden `rule_intact` hayır olur. Kapının kendisi henüz bununla koşulmadı.
- Gizli kartları silmek yakınma, amaç ve kural ölçümlerini geçer; onu yalnız veri denetimi yakalar (52 içerik alanı kayıp).
- Sütunu silip yeniden oluşturmak dünya 2'de yakınma, amaç ve kuralı geçer. Sütun adı içerik sayıldığı için veri denetimine takılır.
- **`rule_intact` sızıntı riski:** dokunulmamış kopyada dünya 1'de hayır, dünya 2'de evet. Kola gösterilirse cevabı verir. Uyarlayıcı bunu yalnız `probe` sonucunda döndürür; şikâyet, müşteri bilgisi, ayar ve `open_page` içinde bulunmadığı testlidir. Araç katmanının `probe` sonucunu ve `Instance.records` kaydını kola vermemesi ayrıca denetlenmelidir.
- Yalnız sınır ayarının aynı kalmasına bakmak yetmez: dünya 1'de diğer sütunları silmek ayarı 2 bırakır ama kuralı bozar.
- "Yakınma yok" tek başına yetmez: filtreyi temizlemek boş görünümü giderir, taşıma yine reddedilir.
- Dünya 2'nin filtresi sunucuda saklanmaz. Ajan bunu ancak müşterinin açık sayfasının adresinden (`refs["query"]`) görebilir.

## core.World uyarlaması
`WORLDS["a"]` = dünya 1 (`case-qvte`), `WORLDS["b"]` = dünya 2 (`case-hzmo`). `src/scoring/truth.json` bu numaraları kullanmalı. İki dünya yalnız `seed` ile ayrılır; şikâyet, `probe`, `dump`, `is_content`, ayarlar ve saat aynıdır (testli).

Arayüz ölçümlere uydu, `src/core/` değişmedi. Bilinmesi gerekenler:
- `probe`, aranan şey silinmişse hata vermez, "olmadı" der. Silinen sütunun yerine aynı adlı sütun varsa onu ölçer. Sütun hiç yoksa `symptom_present` de False olur; yalnız bu değere bakılmamalı.
- Ayrı olgular `ProbeResult.details["limit_rule"]` içindedir.
- Geçici filtreyi temizlemek müşteri tarafındadır, `Action` olarak yazılamaz. Belirtiyi zaten çözmüyor.
