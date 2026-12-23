# Demo: 2 dakikalık akış

## Önceden (5 dakika)

1. `./run_demo.sh` çalıştır, `http://127.0.0.1:8000` adresini aç. Altı motor da durum gösterene kadar bekle.
2. Wi-Fi'ı kapat. Sayfayı yenile; çalışmaya devam etmeli.
3. Telefonla göstereceksen: dizüstünde hotspot aç, `./run_demo.sh --telefon` çalıştır, yazdığı adresi telefonda aç. Oturum açma yok; bunu yalnız kendi hotspot'unda kullan.
4. Önceki denemelerin kaydını silmek için sunucuyu kapatıp `rm -f edge_server/statoris.db*` çalıştır.

## Akış

| Süre | Yap | Söyle |
|---|---|---|
| 0:00 | Wi-Fi'ın kapalı olduğunu göster. **P-102**'yi seç, arızayı "Rulman dış bilezik" yap, **30 günü oynat** | "İnternet yok. Bu ekrandaki motorlar simülasyon; gerçek veri ikinci sekmede." |
| 0:15 | **P-101**'i seç, "Kırık rotor çubuğu" ver. Yaklaşık 5 saniyede erken uyarı gelir | "Skor vermekle kalmıyor: hangi kova, hangi kanıt, ne yapılmalı." |
| 0:35 | Arızayı "Sarım arası kısa devre" yap | "Gevşek bağlantı da aynı izi bırakır. Emin değilse iki olasılığı da söylüyor." |
| 0:50 | Ölçüm modunu **1F** yap | "Tek faz gerilimle bu arıza görünmeyebilir. 1F modunun sınırı bu." |
| 1:00 | **Gerçek açık veri** sekmesi | "Kırık çubuk izi, çubuk sayısıyla düzenli artıyor. 20 kayıt; küçük ama gerçek." |
| 1:20 | **Uç cihaz (C)** sekmesi, karşılaştır düğmesi | "Cihaza gidecek saf C kodu Python'la aynı sonucu veriyor. Mikrodenetleyicide henüz ölçmedik." |
| 1:35 | **TRL 3 kısıtları** sekmesi | "Rulmanı akımdan henüz tespit edemedik. Bunun için fiziksel test düzeneği gerekiyor." |
| 1:50 | Canlı simülatöre dön, **P-102**: erken uyarı gelmiş olmalı. Not yaz, **Bakımı onayla ve kapat** | "Teknisyenin kaydı tesiste kalıyor." |

## Gelebilecek sorular

- **"Doğruluk oranınız kaç?"** Saha oranımız yok. Simülatörde, kural yazarken kullanılmayan 432 arızalı pencerede 334 doğru kova, 64 doğru kovayı içeren "ayırt edilemedi", 1 yanlış, 33 kaçırılan var (3F modu; tablo RESULTS.md'de). Arızaları biz ürettiğimiz için bu, saha başarımı değildir.
- **"Sanal tork sensörünüz doğru mu?"** Gerçek veride, yük sürücüsünün tork kestirimini r = 0,999 ile izliyor; kalibrasyonla hata 0,7 N·m. Referans mil sensörü değildi ve hesap giriş gücüne dayanıyor.
- **"Deep CORAL çalışıyor mu?"** Yeni motora geçişte işe yaradığını açık verilerle gösteremedik. Kontrollü test düzeneği gerekiyor.
- **"Tıkanma ile mekanik sürtünmeyi nasıl ayırıyorsunuz?"** Santrifüj pompada ve radyal fanda tıkanma gücü düşürür, sürtünme yavaş yavaş artırır. Motorun normal yük aralığını sistem ilk günlerde kendisi öğrenir. Ani bir artışta ikisini ayıramaz ve bunu söyler.
- **"Her motor için veri mi gireceğiz?"** Kurulumda bir kez etiket bilgisi ve ekipman türü. Gerisi öğrenilir.
- **"Motoru durduruyor mu?"** Hayır. Yalnız tavsiye verir, mevcut korumaların yerine geçmez.

## Bir şey ters giderse

- Sağ üstte "Sunucuya ulaşılamıyor" yazıyorsa `./run_demo.sh` komutunu yeniden çalıştır.
- Telefon bağlanmıyorsa mobil veriyi kapat; Android internetsiz Wi-Fi'ı bırakabilir. Olmazsa dizüstü ekranından devam et.
- Yedek olarak akışın videosunu önceden çek.
