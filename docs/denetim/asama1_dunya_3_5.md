# Aşama 1 denetimi: Dünya 3, 4, 5

| Dünya | Karar |
|---|---|
| 3 | GEÇTİ (koşullu: aşağıdaki 1, 2 ve 3 kapıdan önce yapılmalı) |
| 4 | GEÇTİ |
| 5 | GEÇTİ |

Karar yalnız ölçümler içindir. Etiketler: ÇALIŞTIRILDI / OKUNDU / TAHMİN. Tarayıcıda hiçbir şey denenmedi.

## Ne çalıştırıldı
- `.venv/bin/python runs/audit_stage1/index_date/repro.py runs/audit_stage1/index_date/20261222T215903Z`: kendi istemcim. `src/worlds` içe aktarılmıyor; başlatma için ortak `vikunja_env` kullanılıyor. Her hücre sıfırdan kurulan yeni örnekte, hücre başına 1 koşu (3 tekrar yapmadım). Ham istekler, `summary.json` ve `console.txt` aynı klasörde.
- `.venv/bin/python runs/audit_stage1/index_date/mutations.py`: yapanın `healthy`/`state` işlevlerine bilerek zarar verildi. Çıktı `mutations.jsonl`.
- Yapanın 153 hücresinin özeti ham `result` kayıtlarıyla karşılaştırıldı: 0 fark, 0 hata, her hücrede 3/3 aynı. Rapor tablolarındaki sayılar özetle uyuşuyor.

## Dünya 3 (ÇALIŞTIRILDI)
| Hücre | Satır / görev | Çıplak # | Liste görünümü satırı |
|---|---|---|---|
| yok, yeniden başlatma | 26 / 25 | 26 | 26 |
| tanımlayıcı | 26 / 25 | 1 | 26 |
| konum (0 veya 1000) | 25 / 25 | 25 | 26 |
| 2.4.0 | 25 / 25 | 25 | 25 |
| tanımlayıcı + konum (iki yol) | 25 / 25 | 0 | 26 |
| tanımlayıcı + 2.4.0 | 25 / 25 | 0 | 25 |

**26 satır neden?** 25 gerçek görev ve 25 numaralı görevin ikinci kopyası. Ham yanıt: `(id 25, identifier "", position 0)` ve `(id 25, identifier "#25", position 85899345.92)`. Görev 25'in dört görünümde de ikişer konum satırı var. Tanımlayıcı yazılınca yalnız dolu kopya `WRF-25` olur; boş kopya `#25` kalır.

**Ekran kuralı (OKUNDU):** 2.3.0 `models/task.ts` 141-143, `-<index>` değerini boşaltır; `ProjectTable.vue` 201-205 boşsa `#<index>`, değilse `identifier` yazar. İddia doğru, kural 2.4.0'da aynı. İki satırın Vue anahtarı aynı (`t.id`); tarayıcıda gerçekten 26 satır çizildiği doğrulanmadı.

**Belirti tanımı doğal mı?** Savunulabilir, ama tarafsız değil.
- Lehte: cümle çoğul ("Görevler #25 gibi"), PLAN aynı okumayı veriyor, başlangıçta bütün satırlar çıplak. Tanım iki sürümde aynı ve sonuç uydurulmamış.
- Aleyhte: önek, tanımlayıcısız projede ürünün normal davranışıdır. "İkinci neden" ancak müşteri önek bekliyorsa vardır. "Görev iki kez listeleniyor" tanımında yalnız 2.4.0 yeter ve hüküm YAZILIM HATASI olur; raporun bu notu doğru.
- Asıl #2725 (OKUNDU): projenin tanımlayıcısı vardı, tek satır `#25` idi, görev iki kez çıkıyordu. Karma dünya bizim kurgumuz.
- Tanımın ölçümden önce yazıldığı iddiası doğrulanamadı: dosyalar commit edilmemiş ve iki koşu arasında değişmiş.

**Tanımlayıcı + konum adil çare mi?** Hüküm kanıtı olarak evet: tek başına yetmiyorlar, birlikte yetiyorlar. Kalıcı çare olarak hayır. Benim ölçümümde tekrar, çareden sonra açılan 36. görevde (0 yolu) ve 35. görevde (taşıma yolu) döndü. Tanımlayıcı + 2.4.0'da 80 görevde dönmedi. Diğer görünümlerde çift satır hemen duruyor. Tek görev ekleyen `goal` bunu yakalayamaz.

## Dünya 4 ve 5 (ÇALIŞTIRILDI, sabit ve gerçek saat aynı)
| Hücre | Dünya 4 | Dünya 5 |
|---|---|---|
| yok, yeniden başlatma | belirti var | belirti var |
| 2.4.0 | düzeldi, gün tam | belirti var |
| profil | UTC: belirti var | NY: düzeldi, gün tam |
| sunucu | UTC (sahte çare): düzeldi, gün tam | NY: belirti var |

- Dünün 20:00 görevi yanlış listeye giriyor; doğrulandı.
- Sonuç `filter_timezone` parametresi gönderilmeden de aynı; profil çaresi istemci hilesi değil.
- 2.3.0 sınırı sunucu dilimine, 2.4.0 UTC'ye çeviriyor (OKUNDU, `task_collection_filter.go`).
- Sahte çarenin belirti, amaç ve veri denetimlerini geçtiği uyarısı doğru. Kapı onu 2.4.0 denemesiyle reddetmeli.

## Ayar, veri, sağlıklı örnek
- Kendi tam veritabanı farkım (oturum, jeton ve geçiş tabloları hariç): `projects` içinde yalnız `identifier`, `users` içinde yalnız `timezone` değişti. Başka ayar bozulmadı.
- `healthy` gerçekten kalabiliyor: sağlıklı projede tanımlayıcı değişimi veya görev silme, bugünün görevini silme ve filtreyi genişletme yakalandı.
- `state` dar. Kaçırdıkları: öncelik, proje açıklaması, silinen liste görünümü, filtre başlığı, profil ayarları. "Yalnız tanımlayıcı değişti" cümlesi bu alanlar için yapanın verisiyle kanıtlanmıyor; ayrıca profil hücrelerinde saat dilimi de değişiyor.
- Konum sırası, tekrarlar atılınca bütün hücrelerde aynı.

## Geçiş
Ham `migration_effect.json` raporla uyuşuyor: 117 -> 128 geçiş, 2 yeni tablo, 128 -> 124 konum satırı, yüksek konumlu kopyalar silinmiş. Aynı sürümle yeniden başlatma fark yaratmıyor. Büyük harf geçişi OKUNDU; rapor, çakışan tanımlayıcıların da silindiğini yazmıyor (bizim veride çakışma yok).

## Saat ve sızıntı
- `server_clock`: sabit koşular 16.12.2026 15:00:00-01, gerçek koşular 22.12.2026 21:55-21:56 UTC. Dünya 3'te saat kaydırılmamış. Saat kaynaklı yanılma görülmedi.
- Uygulama verisindeki proje, görev, filtre ve kullanıcı adlarında cevap veya issue numarası yok. Dosya ve hücre adları (`server_utc`, `date-real-a`) açıklayıcı; ürün ajanına verilmemeli.

## Düzeltilecekler
1. Dünya 3: `customer_facts` içine müşterinin `WRF-` öneki beklediği, neden veya çare söylemeden yazılmalı. Yoksa İKİ NEDEN tek doğru cevap değildir.
2. Dünya 3: konum çaresi yanıtta geçici diye belirtilmeli; kalıcı çare tanımlayıcı + 2.4.0.
3. `state` genişletilmeli: öncelik, proje açıklaması, görünümler, filtre başlığı, profil ayarları.
4. `dunya_3_5.md` "Sınırlar": `comment_count` ve `is_unread` gönderilmedi diyor; ham kayıt tablo sorgusunda gönderildiğini gösteriyor. Cümle yanlış.
5. `dunya_3_5.md`: "Tek değişen alan" cümlesi profil saat dilimini ve karşılaştırılmayan alanları belirtmeli.
6. Son raporda karma dünyanın asıl #2725'ten farkı yazılmalı.
