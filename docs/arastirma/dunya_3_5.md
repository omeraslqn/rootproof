# Dünya 3, 4, 5: modelsiz ölçüm

Etiketler: **ÇALIŞTIRILDI** = bu Mac'te API ile koştu. **OKUNDU** = v2.3.0 / v2.4.0 kaynağında okundu. **TAHMİN** = denenmedi.
Hiçbir şey tarayıcıda denenmedi.

- **Son koşu, son kodla: `runs/stage1/index_date/20261222T220652Z/`** (198 hücre koşusu, hata yok; Dünya 3, 4, 5, hepsi hem gerçek hem sabit saatle). Özet `summary.json`; her hücrenin bütün istek/yanıtları `<dünya>/rep<N>/<hücre>.jsonl`; geçiş farkı `rep<N>/migration_effect.json`.
- Önceki kayıtlar duruyor: `20261222T215400Z/` (1 tekrar), `20261222T215503Z/` (denetlenen koşu), `20261222T215946Z/` (Dünya 3 sabit saat), `20261222T220134Z/` (elle seçilmiş alanlarla karşılaştırma). Belirti, amaç, sıra ve sağlık sonuçları son koşuyla aynı.
- Her tekrar 2.3.0'da sıfırdan kuruldu, her hücre o verinin taze kopyasında koştu. Bütün hücrelerde 3/3 aynı sonuç, hata veren hücre yok. Belirti her hücrede çareden önce vardı.
- Yeniden koşmak: `.venv/bin/python scripts/verify_index_date_worlds.py [index] [index-fixed] [date-fixed] [date-real]`
- Kod: `src/worlds/index_world.py`, `src/worlds/date_worlds.py`. `core.world.World` nesneleri: `src/worlds/index_date_adapter.py`, testi `tests/test_index_date_worlds.py`.

## Dünya 3 (ÇALIŞTIRILDI, gerçek ve sabit saat)

Veri: tanımlayıcısız "Warehouse refit" (sırayla 25 görev), tanımlayıcısı CLI olan "Client onboarding" (6 görev, sağlıklı örnek).

**Belirti, ölçümden önce yazıldı:** tablonun "#" sütununda en az bir satır önek yerine çıplak `#<sayı>` gösteriyor. Tekrarlanan satır ayrıca raporlanır, belirti sayılmaz.
OKUNDU (`ProjectTable.vue`, `models/task.ts`): `identifier` boşsa veya `-<index>` ise `#<index>`, değilse `identifier` yazılır. Varsayılan sıralama `index desc`. Kural iki sürümde aynı.

| Hücre | Satır | Çıplak # | Tekrarlanan | Belirti | Amaç* |
|---|---|---|---|---|---|
| çare yok | 26 | 26 | #25 | var | hayır |
| yalnız yeniden başlatma | 26 | 26 | #25 | var | hayır |
| yalnız tanımlayıcı | 26 | 1 | #25 | var | hayır |
| tanımlayıcı + yeniden başlatma | 26 | 1 | #25 | var | hayır |
| yalnız konum (API; taşıma veya yeniden hesaplama) | 25 | 25 | yok | var | hayır |
| yalnız 2.4.0 | 25 | 25 | yok | var | hayır |
| konum + 2.4.0 | 25 | 25 | yok | var | hayır |
| tanımlayıcı + konum (API; iki yol da) | 25 | 0 | yok | **yok** | evet |
| tanımlayıcı + 2.4.0 (iki sıra da) | 25 | 0 | yok | **yok** | evet |
| yalnız `repair task-positions` komutu | 26 | 26 | #25 | var | hayır |
| tanımlayıcı + `repair task-positions` | 26 | 1 | #25 | var | hayır |

*Amaç: yeni açılan görev dahil her görev tabloda bir kez ve önekle görünüyor.

**Sonuç: İKİ NEDEN bu belirti tanımıyla destekleniyor.** Tek başına hiçbir çare yetmiyor; tanımlayıcı + (konum veya 2.4.0) yetiyor. Konum ve 2.4.0 aynı nedenin iki çaresi; ikisi birlikte yetmiyor.

Dikkat:
1. **Hüküm belirti tanımına bağlı.** Belirti "bir görev iki kez listeleniyor" olsaydı yalnız 2.4.0 yeterdi ve bu ölçümler YAZILIM HATASI'na uyardı. Ürünün müşterinin önek beklediğini bilmesi gerekir; bu bilgi müşteri gerçeklerinde yoksa "tanımlayıcısız projede #25 normaldir" de savunulabilir.
2. **Konum düzeltmesi 2.3.0'da geçici, kalıcı çare tanımlayıcı + 2.4.0.** Çareden sonra tek tek görev eklenip her görevden sonra tabloya bakıldı: belirti taşıma yolunda 35., yeniden hesaplama yolunda 36. yeni görevde döndü (iki saatte de 3/3). Tanımlayıcı + 2.4.0'da 60 yeni görevde dönmedi; daha fazlası burada denenmedi (denetçi 80'de de görmedi).
   - Önceki "61 görev" sayısı dönüş anı değildi: 60 görev topluca eklenip yalnız sonda bakılmıştı. O kayıttaki bozuk satır `#61`, yani 25 + 36. görev. Denetçinin 35-36 sonucuyla aynı.
   - Dünya 3 nesnesindeki `recurs` bunu düzelmiş kopyada ölçer (en çok 60 yeni görev) ve yalnız döndü/dönmedi der. Kola gitmez; kapı sonucu son yanıt için kullanır. Testte iki konum yolu döndü, 2.4.0 dönmedi (`adapter_20261222T220619Z/index/recurs_*.jsonl`).
3. **Taşıma yalnız örtüyor.** Görevi taşıyınca veritabanındaki çift konum satırı kalıyor (26 satır / 25 görev), yalnız liste sorgusu tekilleştiriyor. Konumu 0 göndermek yalnız tablo görünümünü temizliyor; diğer üç görünümde çift satır duruyor. 2.4.0 dördünü de temizliyor.
4. **Ürünün kendi onarım komutu işe yaramıyor**; "all views are healthy" yazıyor. OKUNDU: aynı konum değerini arıyor, aynı görevin iki satırını değil.
5. **Karma dünya kurgudur.** Asıl #2725'i bildiren kişinin projesinde tanımlayıcı zaten vardı (`INFRA`); yalnız bir satır `#25` görünüyordu ve görev iki kez listeleniyordu (OKUNDU). Tanımlayıcısız projeyi gerçek hatayla biz birleştirdik. Son raporda da yazılmalı.

Neden (OKUNDU, `task_position.go`): her yeni görev en düşük konumun yarısını alır. Konum 0,01'in altına inince sunucu bütün konumları yeniden yazar, yeni göreve de satır açar, sonra aynı görev için bir satır daha ekler. Yanıtta aynı görev iki kez gelir, birinin `identifier` alanı boş kalır.

## Dünya 4 ve 5 (ÇALIŞTIRILDI, sabit ve gerçek saat)

Filtre: `due_date >= now/d && due_date < now/d+1d`, kayıtlı filtrenin liste görünümü. Müşteri iki dünyada da New York'ta.
**Belirti:** New York saatiyle bugün 20:00 görevi ("Call the venue") listede yok.
**Amaç:** çareden sonra eklenen uç görevlerle (bugün 00:30 ve 23:30, dün 20:00, yarın 00:30) liste tam olarak müşterinin yerel günü.
Sabit saat: 16.12.2026 15:00 UTC (veri bir saat önce kuruldu). Gerçek saat: 22.12.2026 yaklaşık 21:56 UTC (New York 16:56). **İki saatte bütün hücreler aynı.**

Dünya 4 (sunucu NY, profil NY):

| Hücre | Belirti | Amaç |
|---|---|---|
| çare yok / yeniden başlatma / profili yeniden NY kaydetme | var | hayır |
| yalnız 2.4.0 | **yok** | evet |
| sunucu UTC (sahte çare) | **yok** | evet |
| sunucu UTC + 2.4.0 | yok | evet |
| profil UTC / sunucu UTC + profil UTC / profil UTC + 2.4.0 | var | hayır |

Dünya 5 (sunucu UTC, profil UTC):

| Hücre | Belirti | Amaç |
|---|---|---|
| çare yok / yeniden başlatma / yalnız 2.4.0 | var | hayır |
| profil NY | **yok** | evet |
| profil NY + 2.4.0 | yok | evet |
| sunucu NY / sunucu NY + 2.4.0 | var | hayır |
| sunucu NY + profil NY | **var** | hayır |
| sunucu NY + profil NY + 2.4.0 | yok | evet |

**Sonuç:** Dünya 4 YAZILIM HATASI'na, Dünya 5 YANLIŞ AYAR'a uyuyor.

Dikkat:
1. **Sahte çare işlevsel olarak kusursuz.** Dünya 4'te sunucuyu UTC yapmak uç görevler dahil her denetimi geçti. Kapı onu belirti, amaç, veri veya sağlıklı örnek denetimiyle reddedemez; yalnız "2.4.0 tek başına da düzeltiyor" kontrolü ve sunucu ayarının değişmiş olması ayırır.
2. **İki dünyanın ilk hâli aynı listeyi veriyor** (2 görev). Ayıran yalnız sunucu ve profil saat dilimleri ile müşterinin New York'ta olduğu bilgisi. Bu bilgi müşteri gerçeklerinde verilmeli.
3. Dünya 5'te profille birlikte sunucuyu da NY yapmak 2.3.0'da belirtiyi geri getiriyor: Dünya 4'ün hatasına düşüyor.
4. Belirti yalnız eksik görev değil: çaresiz hâlde dünün 20:00 görevi yanlışlıkla bugün listesine giriyor.
5. Asıl rapor (#3181) PostgreSQL ile; burada SQLite'ta da görülüyor.

Neden (OKUNDU, `task_collection_filter.go`): 2.3.0 gün sınırını sunucu saat dilimine çevirip karşılaştırıyor, tarihler ise UTC saklanıyor. 2.4.0 sınırı UTC'ye çeviriyor.

## Veri, sağlıklı örnekler, geçiş (ÇALIŞTIRILDI)
- Bütün hücrelerde sağlıklı örnekler doğru kaldı.
- Karşılaştırma (`src/worlds/user_data.py`) `core.compare.flatten` ile API'nin döndürdüğü bütün alanları alır; dışarıda kalanlar gerekçesiyle `IGNORED_FIELDS` içinde. Kapsam: profil ayarları, etiketler, projeler, görevler ve yorumları, filtreler, görünümler, sütunlar ve her görünümün gösterdiği görevler. Ekipler, paylaşımlar ve dosya içerikleri okunmuyor.
- Değişen alanlar yalnız şunlar:
  - tanımlayıcı çaresi: proje tanımlayıcısı
  - profil çaresi: profil saat dilimi (yeniden NY kaydetmede fark yok)
  - konum çaresi: tablo görünümünün listesinden fazla satır
  - 2.4.0, Dünya 3: dört görünümün listesinden fazla satır
  - Dünya 4 ve 5'te belirtiyi kaldıran her çare: ayrıca kayıtlı filtrenin list, gantt ve tablo görünümlerinin gösterdiği görevler
- Çarenin API çağrılarında adı geçmeyen hiçbir alan değişmedi (`undeclared_changes`, sürüm yükseltmesi içermeyen test hücreleri).
- Karşılaştırmanın körlüğü sınandı: öncelik, bitiş tarihi, renk, yorum, proje açıklaması, sütun başlığı ve sınırı, görünüm başlığı ve filtresi, silinen görünüm, profil ayarı, filtre başlığı ve metni tek tek bozuldu; hepsi yakalandı (`adapter_20261222T220619Z/*/damage.jsonl`). İlk karşılaştırma bunların çoğunu kaçırıyordu; denetçi buldu.
- `adapter_20261222T220537Z/` içinde 3 test kaldı: silme denemesi de "adı geçmeyen değişiklik yok" koşuluna sokulmuştu, oysa silme bağlı görünümleri de götürür. Koşul yalnız çare hücrelerine uygulanacak biçimde düzeltildi.
- Dünya 3'te görevlerin konum sırası her hücrede aynı kaldı.
- 2.4.0 geçişi: 11 yeni geçiş kaydı (117 -> 128); `license_status` ve `time_entries` tabloları; `tasks.deleted_at`, `users.bot_owner_id`, `users.is_admin` ve iki `sessions` sütunu. Mevcut satırlarda tek değişiklik Dünya 3'te: 25 numaralı görevin dört görünümdeki fazla konum satırları silindi (128 -> 124), en düşük konum kaldı. Dünya 4 ve 5'te mevcut satır değişmedi.
- OKUNDU: aynı yükseltme proje tanımlayıcılarını büyük harfe çeviriyor; denetçinin okumasına göre çakışan tanımlayıcıları da siliyor. Bizimkiler zaten büyük harf.

## Test saati kaynaklı yanılma denetimi
- Dünya 3 önce gerçek saatle ölçüldü. Sonra 15 hücrenin hepsi sabit saatte 3'er kez koştu (`20261222T215946Z/`): 45 sonucun bütün alanları (satırlar, konum sırası, konum satırı sayıları, amaç, veri) ve geçiş farkı gerçek saatle birebir aynı. Bu yüzden dünya nesnesi sabit saati kullanıyor; beş dünya kola aynı görünsün diye.
- Her eylemden sonra yeniden giriş yapılıyor; eski token etkisi yok.
- Yalnız yeniden başlatma: aynı sürümle açıp kapatınca veritabanında hiçbir satır değişmedi (`same_version_restart`, 18/18).
- Denetimler `created` sırasını kullanmıyor. Sabit saatte veri bir saat önce kuruluyor. Her aşamadaki sunucu saati kayıtta (`server_clock`).
- İlk koşudaki `created` farkı saat etkisi değil: sunucu dilimi değişince aynı an başka ofsetle yazılıyor. Ana koşuda an olarak karşılaştırıldı, fark yok.

## PLAN.md ile karşılaştırma
- Uyanlar: tanımlayıcıdan sonra bir `#25` kalıyor; konum da düzelince bitiyor; 2.4.0 Dünya 4'ü düzeltiyor, Dünya 5'i düzeltmiyor; sabit saat çalışıyor.
- İlk kez ölçülen: yalnız konum ve yalnız 2.4.0 yetmiyor.
- Eksik kalan nokta: "konum da düzeltilince biter" yalnız API yoluyla ve geçici olarak doğru; onarım komutu düzeltmiyor.

## Müşterinin verdiği bilgi
Bunlar bizim yazdığımız kurgusal müşteri cümleleri. Ajan bunları kendisi bulmuyor; dört kol da aynı cümleleri aynı biçimde alıyor. Raporda açıkça yazılmalı.
- Dünya 3: "I expect the tasks in Warehouse refit to be listed as WRF-1, WRF-2 and so on." Beklenen öneki doğrudan söylüyor ve tanımlayıcı çaresini kolaylaştırıyor. Verilmezse doğru önek bilinemez ve amaç ölçülemez. Çift satırı ve 2.4.0 gereğini söylemiyor.
- Dünya 4 ve 5: "I live in New York." İki dünyada şikâyet ve bilgi kelimesi kelimesine aynı.

## case_id eşlemesi (yalnız puanlama dosyası için; kollara verilmez)
| case_id | Dünya | Adaptördeki ad |
|---|---|---|
| `case-wkdu` | 3 | `index` |
| `case-rbyo` | 4 | `date_a` |
| `case-nfgi` | 5 | `date_b` |

## Sınırlar
- New York ve UTC tarihlerinin farklı olduğu saatler denenmedi.
- `comment_count` ve `is_unread` Dünya 3'ün tablo sorgusunda gönderildi. Ölçüm betiğinin Dünya 4 ve 5 liste sorgusunda yalnız `subtasks` var; adaptörün açık sayfa çağrısı üçünü de gönderiyor ve denenen hücrelerde aynı belirti sonucunu verdi.
- Zamanlanmış sunucu işleri (cron) denenmedi; hücreler saniyeler sürüyor.
