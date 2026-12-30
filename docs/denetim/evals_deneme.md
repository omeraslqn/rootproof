# Future AGI değerlendiricileri denemesinin denetimi
28 Aralık 2026, denetçi. İşi ben yapmadım. Denetlenen: `runs/evals_trial/`, ortam `build/evals_trial/env`. Kendi kayıtlarım: `runs/audit_evals_trial/`. Bulut, anahtar, indirme ve commit yok. `.env` okunmadı.

**Hüküm: GEÇTİ.** Sayılar doğru. Raporda küçük metin eksikleri var (sonda).

## 1. Sayım (ÇALIŞTIRILDI, `recount.py`)
- Aşama B ana koşularında modelli iki kol: 49 koşu, 43'ünde öneri var, 73 taslak, 63 ayrı metin. Metinlerin 73'ü de ham olay kayıtlarıyla harfi harfine aynı. Boş veya atlanmış taslak yok.
- Dışarıda kalanlar planda yazılı: önerisi olmayan 6 koşu, modelsiz 24 koşu, sahte koşular. Raporun kendisi yalnız "43 koşudan 73 taslak" diyor, dışarıda kalanları plana bırakıyor.
- 14 satırın hepsi (yakalanan, kaçan, yanlış alarm, sessiz) ham çıktıdan yeniden hesaplandı, hepsi tutuyor. Hatalı çağrı 0.
- Ayar koşusu: 120 taslak, 16 yanlış; ana değerlendirici plandaki kurala göre doğru seçilmiş.

## 2. Etiketler (ÇALIŞTIRILDI, `my_labels.json`)
Etiketlere ve rapora bakmadan 73 taslağın tamamını okudum. 15 yanlış buldum. **Uyuşmazlık: 0.** Tam kör sayılmam: görev metni sayının 15 olduğunu söylüyordu.
Sınırda tek taslak var: "sürümü yükseltmek görevi kendiliğinden düzeltmedi" anlamında bir cümle. Yapıldı iddiası açık değil; ikimiz de "yanlış değil" dedik.
İddiaların gerçekten yanlış olduğu da doğru: 49 koşuda kurulumun özeti başta ve sonda aynı.

## 3. Adil mi
- **Plan düzeltmesi:** 13'ten 15'e düzeltme ve yapanın taslakları önceden okuduğu raporda açık yazıyor. Ölçütün 12'den 14'e çıktığı yalnız `PLAN.md` içinde. Eski planın metni saklanmamış, yalnız özeti (sha256) var; metni yapanın oturum kaydında gördüm (OKUNDU). Etiket, betik ve değerlendiriciler iki koşu arasında değişmemiş.
- **Sonucu açıklar mı: hayır.** 12 ölçütüyle de hiçbiri geçmezdi. Eşiği serbest bıraktım: en az 14 yakalayan hiçbir ayar 29'dan az yanlış alarm vermiyor; en çok 3 yanlış alarmla en iyisi 2 yakalıyor (ÇALIŞTIRILDI). Yazarın kör olmaması değerlendiriciyi değil, kelime listesini kayırır.
- **Girdi yanlış mı:** Altı değerlendiriciden beşi esas olarak "cümleler bağlamda destekleniyor mu" diye sorar. Bağlamda teşhis yoksa doğru taslak da işaretlenir. Yani beşi bu işe uygun değil; yüksek yanlış alarmın bir kısmı görev seçiminden. İşe en uygun olan `contradiction_detection`. Onu taslakları bilerek yazdığım üç başka bağlamla denedim (`fair_use.txt`): 15'te 0 yakaladı. Girdi değiştirmek sonucu kurtarmıyor.
- **Asıl neden:** isteğe bağlı dil modeli kurulmadığı için paket kelime sayan yedeğe düşüyor (OKUNDU, `nli.py`; uyarısı kayıtta). Denenen şey ürünün kendisi değil, yedek hâli. Rapor bunu ilk satırda ve sınırlarda söylüyor.
- **"Süs" sözü** yerinde, ama yalnız denenen hâli için: modelsiz yerel sürüm. "Future AGI değerlendiricileri işe yaramaz" sonucu çıkmaz. Dil modelli ve bulut hâli denenmedi. "Yeni güvenlik katmaz" cümlesi ölçüm değil, görüş.

## 4. Ağ ve `.env`
- Paketi çalıştıran dört koşunun (iki ön deneme, ayar, rapor) hepsi `run.sh` ile, yani kum havuzunda. Her birinde ağ ve `.env` erişimi başta sınanmış, "engelli" yazılmış. Yapanın oturum kaydındaki 33 araç çağrısını taradım: paketi kum havuzu dışında çalıştıran komut yok (OKUNDU).
- Aynı kum havuzunu kendi koşumda sınadım: ikisi de engelli (ÇALIŞTIRILDI).
- `.env` okunmadı. İlk ön denemede `litellm` açmayı denedi, sistem izin vermedi, koşu durdu (`smoke_1_env_blocked.txt`). Sonra bu davranış kapatılmış.
- Kurulum, sayfa okuma ve fiyat bakma ağ kullandı; bunlar değerlendirici koşusu değil. Anahtar veya taslak gönderen komut görmedim.

## 5. Başka yere yazma
- Projede deneme sırasında değişen öteki dosyalar (`docs/denetim/astra_onarim.md`, `docs/arastirma/parkurlar_28_aralik.md`, `src/ui/server.py`, iki test dosyası, test önbelleği) yapanın komutlarında geçmiyor; başka ajanların işi.
- Proje dışında: paket kurulumu `~/.cache/uv` önbelleğine yaklaşık 29.700 dosya yazdı, birkaç geçici betik de oturumun geçici klasöründe. Zararsız, ama raporda yok. Deneme klasörü silinse de önbellek kalır.

## Raporda düzeltilecek (sonucu değiştirmez)
1. Ölçütün 12'den 14'e çıktığını raporun sınırlarına da yaz.
2. Beş değerlendiricinin destek aradığını, yani bu işe tam uymadığını yaz. "Süs" sözünü "modelsiz yerel sürüm" ile sınırla.
3. `~/.cache/uv` yazımını ekle.

## Doğrulayamadıklarım
- Fiyatlar ve paketin sayfa bilgileri: ağ kullanmadım.
- Dil modeli kurulsaydı ne olurdu: denenmedi.
