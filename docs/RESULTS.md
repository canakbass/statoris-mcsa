# Statoris — Ölçülen Sonuçlar

_Bu dosya `scripts/run_benchmarks.py` tarafından üretilir; elle düzenlenmez._

## M2 — Python ↔ saf C öznitelik motoru

- Ölçüm: 2026-12-03 20:35 · x86_64 · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · `-std=c99 -O2 -Wall -Wextra -Werror -pedantic`
- Öznitelik şeması v1, 36 öznitelik; tolerans öznitelik başına (DECISIONS J5)
- **Süreler bu PC'de ölçülmüştür; MCU süresi değildir.** MCU ölçümü donanım adımında yapılacak.

### Eşdeğerlik

| Kaynak | Pencere | Eşdeğer |
|---|---|---|
| `[FİZİKSEL SİMÜLASYON]` 7 senaryo × 3 mod (16 kHz, 16,5 s) | 21 | **21/21** |
| `[GERÇEK AÇIK VERİ SETİ]` garcia_perez (fs 3200 Hz) | 24 | **24/24** |
| `[GERÇEK AÇIK VERİ SETİ]` kaist (fs 16000 Hz) | 15 | **15/15** |
| `[GERÇEK AÇIK VERİ SETİ]` liman_c (fs 4096 Hz) | 42 | **42/42** |
| `[GERÇEK AÇIK VERİ SETİ]` mit_itsc (fs 10000 Hz) | 12 | **12/12** |
| `[GERÇEK AÇIK VERİ SETİ]` paderborn (fs 16000 Hz) | 10 | **10/10** |
| `[GERÇEK AÇIK VERİ SETİ]` srp_pump (fs 1000 Hz) | 18 | **18/18** |
| `[GERÇEK AÇIK VERİ SETİ]` wang_brb (fs 16000 Hz) | 20 | **20/20** |

### Ayak izi ve süre

| Ölçü | Değer |
|---|---|
| Kod (`size` text) | 19 465 B (19.0 KB) |
| Başlatılmış veri (data) | 0 B |
| Çalışma alanı `sizeof(stat_workspace_t)` (MCU'da .bss) | 272 388 B (266 KB) |
| C süresi, 16,5 s / 16 kHz / 6 kanal pencere (medyan, bu PC) | 62.6 ms |
| Python referans süresi (aynı pencere, medyan) | 44 ms |

Yalnız 16 kHz çalışan cihazda `-DSTAT_FRAME_MAX=3200` çalışma alanını ~20 KB küçültür. Sıcak döngü float32'dir (ESP32-S3'te double donanımı yok).

### Bellek ayrımı ("TinyML < 100 KB" hedefi yalnız model içindir)

| Bileşen | Bellek |
|---|---|
| TinyML otomatik kodlayıcı: kod + INT8 model + arena (14 öznitelikli sentetik TEST modeli) | 2137 B |
| DSP + FFT çalışma tamponu (`stat_workspace_t`, model DEĞİL) | 272 388 B (266 KB) |

TinyML hedefi (< 100 KB) model + arena içindir; DSP tamponu ayrı bir bütçedir (ARCHITECTURE §9).

### C süresinin nedeni (gprof, bu PC)

| İşlev | Süre payı | Çağrı (5 pencere) |
|---|---|---|
| `bin_phasor_w` | %63.64 | 12300 |
| `stat_features_compute` | %30.30 | 5 |
| `window_frame` | %6.06 | 2460 |
| `rfft_mag` | %0.00 | 48320 |
| `band_peak` | %0.00 | 40 |

İlk sürüm örnek başına `cos/sin` çağırıyordu (aynı PC'de ~176 ms); döner fazör yinelemesine geçildi. Güncel süre yukarıdaki tabloda.

## M3 — Gerçek açık veride değerlendirme

- Kaynak: Kaggle `statoris-m3-eval` (2026-12-03T20:24:59Z); 10164 öznitelik satırı, 0 hata.
- Bölme: koşul (yük/çalışma noktası) başına, **birim** (rulman / kayıt / dosya) bazında; aynı birim eğitim ve testte bulunmaz (kodda assert).
- Anomali modeli: yük/koşul başına Mahalanobis (Ledoit–Wolf), yalnız sağlam eğitim; eşik = modele girmeyen ayrılmış sağlam birimlerin skorlarının %99'u (DECISIONS G5).
- Etiketler: tümü `[GERÇEK AÇIK VERİ SETİ]`.

### E1 — Sanal tork, ölçülmüş torka karşı (SRP, 3F)

| Ölçü | Değer |
|---|---|
| Pencere | 898 (2 duran makine penceresi veri kalitesi kapısında elendi) |
| Pearson r | **0.9986** |
| Eğim (T_sanal = a·T_ölçülen + b) | 1.088 |
| Kesişim | 10.71 N·m |
| Fark (T_sanal − T_ölçülen), medyan ± std | 13.59 ± 1.35 N·m |
| Sınıf dışı kalibrasyondan sonra ortalama mutlak hata (ham: 13.9 N·m) | **0.68 N·m** (%95: 1.30) |
| 1F ile 3F sanal tork farkı (ölçülen torka göre DEĞİL; dengeli şebeke), medyan / %95 mutlak | -0.87% / 1.79% |

| Sınıf | n | T_sanal | T_ölçülen | Fark |
|---|---|---|---|---|
| healthy | 200 | 54.4 | 40.3 | 14.3 |
| process_C | 100 | 25.7 | 13.5 | 12.1 |
| process_D | 100 | 32.8 | 20.6 | 12.1 |
| process_E | 98 | 65.9 | 51.0 | 15.1 |
| process_F | 100 | 71.6 | 56.5 | 15.0 |
| process_G | 100 | 46.6 | 33.8 | 12.8 |
| process_H | 100 | 56.5 | 40.9 | 15.6 |
| process_I | 100 | 42.3 | 28.8 | 13.6 |

**Sınırlar (sonucu okurken şart):**
- Rs bilinmediği için 0 alındı. Bu durumda sanal tork = **giriş gücü / senkron hız**; akı modelinin ek katkısı bu sette sınanmadı.
- ~14 N·m fark toplam kayba karşılık gelir. Akım yalnız 17–20 A arasında değiştiği ve torkla birlikte arttığı (r = 0.93) için bakır, demir ve sürtünme kaybı **ayrıştırılamaz**.
- Eğim 1.09: kutup çifti ya da √3 gibi büyük ölçek hatası yok; %10 mertebesinde bir ölçek farkı dışlanamaz.
- Referans bir mil tork sensörü değil, yükleme sürücüsünün kestirimi.
- Akım yönü (tüm düzenek için tek sabit, 898/898 pencere) seçilirken ölçülen tork kullanıldı; seçim tamamen bağımsız değil.

### E2 — Anomali tespiti (yalnız sağlam veriyle öğrenme)

| Set | Protokol | Sağlam / arıza | AUROC [%95 GA] | Eşikte FPR / TPR | Kanıt değeri |
|---|---|---|---|---|---|
| garcia_perez | motor içi (aynı motor, kalkış kaydı bazında ayrık) | 150 / 1344 | 0.934 [0.917, 0.949] | 0.11 / 0.78 | Sınırlı: sağlam/1 mm/2 mm oturum karışıklığı (README); kırık çubuk özniteliği pencerelerin ~%50'sinde hesaplanamıyor (kısa kuyruk) |
| mit_itsc | motor içi (aynı motor, kayıt bazında ayrık) | 353 / 2251 | 0.989 [0.985, 0.993] | 0.29 / 0.98 | **Kanıt değil**: sağlam kayıtların tümü ayrı ve son oturumda (kayıt sayacı); 'A' etiketi şiddet değil (aşağıda) |
| liman_c | MOTOR GRUBU KARIŞIK (OOD): sağlam ve arızalı farklı motorlar | 128 / 352 | 1.000 [1.000, 1.000] | 0.19 / 1.00 | **Kanıt değil**: sağlam ve arızalı farklı fiziksel motorlar (OOD); yüksek AUROC motor farkını yansıtır |
| paderborn | motor içi (aynı test düzeneği, rulman bazında ayrık) | 480 / 2079 | 0.462 [0.353, 0.566] | 0.16 / 0.12 | **Başarısız** (şans altı); motor PMSM |
| kaist | motor içi ZAMANSAL (yük başına tek sağlam kayıt; ilk %60 öğrenme) | 11 / 222 | 0.930 | — | Gösterge: yük başına tek sağlam kayıt, zamansal bölme, sağlam test penceresi çok az |
| srp_pump (3F) | motor içi (aynı düzenek, dosya bazında ayrık) | 200 / 698 | 1.000 [1.000, 1.000] | 0.06 / 1.00 | **Kanıt değil**: her sınıf ayrı kayıt bloğunda (oturum karışıklığı), yük düzeyi de farklı; pompa emüle |

**Paderborn teşhisi:** Tek başına I₂/I₁ koşul başına AUROC 0.70–0.85 veriyor, ama 9 öznitelikli Mahalanobis 0.46'ye düşüyor; olası neden PMSM'de anlamsız kalan öznitelikler (sınanmadı). Test sonucuna bakarak öznitelik seçmek sızıntı olacağından **düzeltilmedi**; ürün için ders: öznitelik maskesi motor türüne göre ÖNCEDEN tanımlanmalı (DECISIONS B5/ekipman maskesi).

**MIT teşhisi** (I₂/I₁, sağlama (A=0) karşı, koşul içi AUROC ortalaması; kayıt sayacı aralığı):

| Düzey | AUROC(I₂/I₁) | Kayıt sayacı |
|---|---|---|
| A=0 (sağlam) | — | 2264–2616 |
| A=1 | 0.08 | 0–740 |
| A=2 | 0.55 | 759–1490 |
| A=3 | 0.97 | 1513–2238 |
| A=4 | 0.07 | 17–758 |
| A=5 | 0.98 | 776–1512 |
| A=6 | 1.00 | 1528–2263 |

'A' şiddet sırası olsaydı AUROC A ile tekdüze artardı; A=1 ve A=4'te sağlamdan DÜŞÜK, A=3/5/6'da yüksek. En olası yorum: A = (kısa devre fazı × seviye) kodu; kısa devrenin fazına göre motorun doğal dengesizliği büyüyor ya da sönüyor (fiziksel olarak tutarlı, I₂ artığının açısı bunu ayırır). Ayrıca sağlam kayıtların tümü ayrı ve en son oturumda. **Sonuç: M0'daki etiket kestirimi yanlıştı; MIT sonuçları kanıt olarak kullanılmaz.**

**Garcia-Perez teşhisi:** Yüklü kayıtlarda BRB yan bandı pencerelerin %43'inde hesaplanamıyor (kalkış sonrası kuyruk kısa). Hesaplanabilenlerde 3–10 mm ile sağlam arası AUROC 0.76 (oturum karışıklığı riski var). Karışıklıktan bağımsız doz–yanıt (3–10 mm içinde derinlik ↔ BRB dB): Spearman ρ = 0.10, p = 3.9e-02, n = 392. **Zayıf ama anlamlı.**

**Wang doz–yanıt** (kırık çubuk yan bandı, dB; satır = kırık çubuk sayısı, sütun = yük):

| Kırık çubuk | torque10 | torque20 | torque30 | torque40 |
|---|---|---|---|---|
| 0 | -52.1 | -55.2 | -50.7 | -47.9 |
| 1 | -50.0 | -45.4 | -44.7 | -42.3 |
| 2 | -44.9 | -39.8 | -37.8 | -34.8 |
| 3 | -40.7 | -36.1 | -33.2 | -31.2 |
| 4 | -38.6 | -34.8 | -31.8 | -28.5 |

Yan bant **4 yükün 4'ünde tekdüze artıyor**. Her hücre tek kayıt (n = 20); sağlam kayıtların gerilim kablolaması farklı (ayrı oturum), o yüzden en temiz kanıt 1→4 çubuk artışıdır. Tek kırık çubuk sağlamdan yalnız birkaç dB ayrılıyor.

**Eşik uyarısı:** MIT, LIMAN-C ve Paderborn'da eşik yeni sağlam kayıtlarda %16–29 yanlış alarm verdi; AUROC yüksek olsa bile eşik sahaya hazır değil.

### E3 — CORAL ile soğuk başlangıç (yeni yük/koşul/frekans)

| Set (hedef sayısı) | AUROC uyarlamasız | yalnız ortalama kaydırma | CORAL | hedefte sıfırdan | Kanıt değeri |
|---|---|---|---|---|---|
| kaist_yukler (3) | 0.502 | 0.777 | 0.662 | — | Gösterge değil: hedef başına 4–15 sağlam test penceresi |
| paderborn_kosullar (4) | 0.570 | 0.514 | 0.508 | 0.434 | Taban model başarısız (E2) → CORAL anlamsız; zarar veriyor |
| mit_frekanslar (7) | 0.792 | 0.840 | 0.863 | — | Kanıt değil: MIT oturum karışıklığı (E2) |

**Sonuç:** Bu açık verilerle CORAL'ın soğuk başlangıca katkısı **gösterilemedi**. MIT'te ortalama artış var, ama o set karışıklık nedeniyle kanıt değil; KAIST'te örnek çok az; Paderborn'da taban model çalışmıyor. 'Deep CORAL' iddiası için temiz kanıt, aynı motorda kontrollü yük değişimi olan bir veriyle (ESP32 + gerçek motor adımı) üretilmeli.

### E4 — Tam mod (3F) / 1F / yalnız akım

| Ölçü | 3F | 1F | Yalnız akım |
|---|---|---|---|
| Wang: kırık çubuk yan bandı AUROC (n=20) | 0.984 | 0.984 | 0.984 |
| SRP: proses anomali AUROC | 1.0000 | 1.0000 | 0.9994 |
| Sanal tork / güç kullanılabilir mi | evet | evet (tork hatası %95 ≤ 1.8%) | hayır |

| Set | Bağımsız kayma (akımdaki f±fᵣ) bulunan pencere oranı |
|---|---|
| garcia_perez | %1 |
| kaist | %2 |
| liman_c | %3 |
| mit_itsc | %36 |
| paderborn | %0 |
| srp_pump | %11 |
| wang_brb | %100 |

**LIMAN-C (yalnız akım):** Kırık çubuk yan bandı AUROC 0.79 (kırık çubuk -30 dB, sağlam -41 dB). Motorlar farklı olduğu için tespit kanıtı sayılmaz. Bu setteki ilk sonuç (0,44) bir yapılandırma hatasıydı: birimi belgesiz akım 6,39 A'ya bölünmüş, kayma yanlış çıkmış, yan bant yanlış yerde aranmıştı.

**Mod farkı:** Bu verilerde 3F'nin *tespit* üstünlüğü ölçülemedi (Wang'da üç mod aynı). 3F'nin farkı tanım gereği: sanal tork, VUF ve I₂ artığı yalnız gerilimle hesaplanır.

### M3 özeti — söylenebilecek ve söylenemeyecek olanlar

| Söylenebilir | Söylenemez / henüz kanıt yok |
|---|---|
| Elektriksel güçten hesaplanan tork, yük sürücüsünün tork kestirimini r = 0.999 ile izliyor; kalibrasyonla hata 0.7 N·m (SRP, 898 pencere) | Akı modelinin ya da Rs telafisinin doğruluğu; mil torku doğruluğu |
| Kırık çubuk yan bandı 4 yükün 4'ünde çubuk sayısıyla tekdüze artıyor (Wang, n = 20) | Rulman hasarının akımdan tespiti (Paderborn 0.46) |
| 1F ve 3F sanal tork, dengeli şebekede %95 ≤ %1.8 farklı | 3F'nin tespit üstünlüğü; sargı kısa devresi (MIT), proses ayrımı (SRP), LIMAN-C: karışıklık var |
| — | CORAL katkısı; yanlış alarm oranı; erken uyarı süresi |

## M4 — Karar motoru `[FİZİKSEL SİMÜLASYON — BORU HATTI GÖSTERİMİ]`

Kurallar yazılırken kullanılmayan tohumlar. Arızaları simülatör ürettiği için bu, saha başarımı değildir.

| Mod | Arızalı pencere | Doğru kova | Doğru kovayı içeren "ayırt edilemedi" | Yanlış kova | Kaçırılan | Ölçüm sorunu denen | Sağlamda yanlış uyarı |
|---|---|---|---|---|---|---|---|
| 3F | 432 | 334 | 64 | 1 | 33 | 0 | 0 / 36 |
| 1F | 432 | 299 | 65 | 1 | 57 | 10 | 0 / 36 |

- 3F modunda kaçanlar: clogging 12, interturn 7, friction_creep 14
- 1F modunda kaçanlar: clogging 12, interturn 29, friction_creep 16
