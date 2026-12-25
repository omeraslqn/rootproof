# Kapıda genel boşluk: telafi eden ayar "yanlış ayar" sayılıyor

25 Aralık 2026, denetçi. Kapı sahibine genel gereksinimdir; yeni dünya ayrıntısı içermez. `src/` değiştirilmedi.

## Bulgu
Kapı, "bir ayar belirtiyi siliyor, yeni sürüm tek başına silmiyor" sonucunu YANLIŞ AYAR hükmüne yeterli sayıyor. Ayarın önceden **yanlış** olduğunu hiçbir denetim sormuyor. Kusur iki sürümde de varsa, kusuru telafi eden doğru olmayan bir değer de bu koşulu sağlar.

- YAZILIM HATASI ile YANLIŞ AYAR'ı ayıran tek denetim `VERSION_ONLY`. Yeni sürüm kusuru gidermiyorsa bu denetim ayırt edemez.
- Sunucu ayarları `dump` içinde yok. `DATA` ve `MINIMAL` onların yan etkisini göremez; yalnız `probe` görür.

## Kanıt (ÇALIŞTIRILDI, değişmemiş `CodeGate`)
**1. Eski `date_a` dünyası** (bilinen yazılım hatası, müşteri New York'ta):

| Öneri (YANLIŞ AYAR) | 2.4.0 kusuru gideriyor (gerçek durum) | Yeni sürüm kusuru gidermiyor (sürüm adımı 2.3.0'ı yeniden başlattı) |
|---|---|---|
| sunucu saati GMT | ret, **yalnız** `VERSION_ONLY` | **KABUL**, 3/3 kurulum |
| profil saati Honolulu | ret, **yalnız** `VERSION_ONLY` | **KABUL**, 3/3 kurulum |
| sunucu saati Berlin (karşı örnek) | denenmedi | ret (`GOAL`), 3/3 kurulum |

Belirti, amaç, kural, sağlıklı örnek, veri ve öteki saatler Honolulu'da bile geçti. Yani güçlü bir `probe` tek başına yetmiyor. İkinci sütun gerçek bir sürüm değil, benzetimdir.

**2. Sahte uygulama** (`tests/test_gate.py` düzeni): sonuç = girdi + `ayar`; 10 ve üstü girdide iki sürüm de 3 eksik verir. `ayar = 3` 12 için doğru, 5 için yanlış sonuç verir.
- `probe` yalnız 12'yi ölçerse: **KABUL**.
- `probe` 5'i de ölçerse: `HEALTHY` reddeder.
- Yeni sürüm kusuru giderirse: `VERSION_ONLY` reddeder.

**3. Hafif biçim:** eski `date_b`'de profil saati America/Bogota da kabul edildi. Hüküm doğru, değer yanlış (aralıkta New York ile aynı, yazın değil).

## Gereksinim
1. YANLIŞ AYAR ve İKİ NEDEN, ancak çaredeki her ayarın **kurulu değeri müşteri hakkında bilinen bir gerçekle çelişiyorsa** ve **yeni değeri ona uyuyorsa** kabul edilsin. Belirtinin silinmesi yetmez.
2. Bu gerçeği dünya bildirsin (ör. "müşterinin saat dilimi X"), beklenen hüküm veya çare olarak değil. Hem sunucu ayarlarını hem kullanıcı ve nesne ayarlarını kapsasın.
3. Dünya bir ayar için gerçek bildirmediyse kapı kesin hükmü reddetsin (güvenli taraf).
4. Ret, kola gizli denetimler gibi yalnız `VERDICT` olarak bildirilsin; hangi değerin doğru olduğu sızmasın.
5. Testler: yukarıdaki sahte uygulamanın üç durumu; `date_a` benzetiminde GMT ve Honolulu ret; eski beş dünyanın doğru çareleri yine kabul; `date_b`'de Bogota ret.
6. Değişiklik `dondurma-2`'den önce yapılıp ayrı denetçiye verilsin.

**Kapı değişmezse asgari önlem:** her dünya donmadan önce listelenen bütün sunucu ve profil ayarlarının yanlış değerleri, sürümlü ve sürümsüz, `probe` ile taranmalı; temiz çare çıkan her değer kapıda denenmeli. Bu yalnız taranan değerleri kapsar. "Kapı yanlış kesin hüküm geçirmez" genel bir söz olarak yazılamaz.

**Sınır:** sürüm benzetimi tek eski dünyada yapıldı. Serbest metinli ayarlar (ör. filtre metni) taranmadı.
