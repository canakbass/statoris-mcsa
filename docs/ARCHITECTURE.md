# Statoris — Sistem Mimarisi (v0.2, 2 Aralık 2026)

Bu belge, TRL 3 → TRL 4 yazılım ve saf C eşdeğerlik demosunun mimarisini tanımlar. Kararların tek kaynağı
**[DECISIONS.md](DECISIONS.md)**'dir. Bu belge mimariyi anlatır; ikisi çelişirse DECISIONS.md geçerlidir ve bu belge düzeltilir.
v0.2, bağımsız mimari denetimin 30 bulgusunu içerir (DECISIONS §K).

**Diyagramlar** (`docs/diagrams/`):
[01 Sistem](diagrams/01_sistem_mimarisi.svg) ·
[02 Çok hızlı sinyal yolu](diagrams/02_cok_hizli_sinyal_yolu.svg) ·
[03 Karar akışı](diagrams/03_karar_akisi.svg) ·
[04 Yaşam döngüsü](diagrams/04_yasam_dongusu.svg) ·
[05 Kanıt haritası](diagrams/05_kanit_haritasi.svg) ·
[06 Prototip v0](diagrams/06_prototip_v0.svg) ·
[07 Filo topolojisi](diagrams/07_filo_topolojisi.svg)

---

## 1. Genel akış

```
 CT×3 (+ V×3 Tam Mod | V×1 Hızlı Pilot | bara düğümünde paylaşılan V)
        │ 24-bit eşzamanlı ADC, fs = 16 kHz, kalibrasyon (kazanç + faz)
        ▼
┌──────────────────────── Düğüm: MCU (saf C99, malloc yok, yalnız ÇIKARIM) ────┐
│ A. Hızlı yol     0,2 s çerçeve → temel öznitelikler, sanal tork, dq_flags       │
│ B. Yavaş yol     1 kHz, 16,4 s → MCSA spektral öznitelikler                      │
│ C. Durum kapısı  veri kalitesi · çalışıyor · kararlı · besleme rejimi · yük λ    │
│ D. Anomali       dilime göre normalize → Mahalanobis + TinyML AE (sunucudan)     │
│ E. Yerel uyarı   sunucu eşiklerinin belgelenmiş alt kümesi → lamba (DURDURMAZ)   │
└───────────────┬────────────────────────────────────────────────────────────────┘
                │ Ethernet (varsayılan) / RS-485 / harici antenli Wi-Fi
                │ öznitelik vektörü + skorlar + (boot_id, sayaç), ~1 kayıt / 16 s
                ▼
┌────────────── Tesis içi sunucu (Python, internetsiz, UPS) ─────────────────────┐
│ F. Öğrenme      7–14 gün: dilim istatistikleri (Ledoit–Wolf), AE eğitimi → düğüm│
│ G. İzleme       seviye tabanlı alarm + kalıcılık; eğim yalnız kategori için     │
│ H. Atama        fizik değişmezleri + grup katkıları → 4 kova / ayırt edilemedi  │
│ I. Olaylar      ölçüm sorunu · besleme olayı · alışılmadık yük · bara olayı     │
│ J. Arayüz       duyarlı web (dizüstü + telefon), SQLite-WAL, vardiya özeti      │
└────────────────────────────────────────────────────────────────────────────────┘
```

**Neden çok hızlı (multi-rate) yapı?** Simülatörde ölçüldü: %20 yükte kayma s = 0,0064, yani kırık çubuk
yan bantları 50 Hz'den yalnız 2sf = **0,64 Hz** uzakta. Ayırmak için ≲ 0,1 Hz çözünürlük, yani ≥ 10 s pencere gerekir.
16 kHz'de 10 s × 6 kanal float32 = 3,8 MB eder; STM32H7'nin ~1 MB RAM'ine sığmaz. Düşük frekans bandı 1 kHz'e
seyreltilir ve 16 384 örneklik pencere (16,4 s, Δf = 0,061 Hz) bu hızda tutulur.

---

## 2. Öznitelikler (v1 sözleşmesi — Python ve C birebir aynı)

Öznitelikler anma değerine oranlanır (birimsizdir). Her kayıt `FEATURE_SCHEMA_VERSION` ve `dq_flags` taşır.

### A. Hızlı yol (0,2 s çerçeve, 16 kHz)
| Ad | Tanım | Mod |
|---|---|---|
| `f_s`, `df_s` | Temel frekans ve pencere içi değişimi (Hann + parabolik ara değerleme) | 1F/3F |
| `I_rms_a/b/c`, `V_rms_*` | RMS | V: 3F |
| `P`, `Q`, `S`, `PF`, `λ` | Güçler; yük oranı λ = P/(P_anma/η_anma) (1F'de I/I_anma) | 3F tam / 1F varsayımlı |
| `I2_I1` | Akım negatif/pozitif sıra oranı (fazörlerden) | 1F/3F |
| `VUF` | V2/V1 | **yalnız 3F** |
| `I2_res`, `I2_res_ang` | **Karmaşık** artık: I2 − Y_n·V2 (Y_n: kilitli rotor admitansı, etiket bilgisinden başlatılır, öğrenmede güncellenir); büyüklüğü ve I1'e göre açısı | **yalnız 3F** |
| `THD_I`, `THD_V`, `H5_I`, `H7_I` | Harmonikler | V: 3F |
| `Te`, `Te_ripple` | Sanal tork: ψ = ∫(v − Rs·i) (sürüklenme bastırmalı integratör), Te = 3/2·p·(ψα iβ − ψβ iα) | 3F tam / 1F varsayımlı |
| `contact_events` | Faz RMS'inde ani düşüş/sıçrama sayacı (Mahalanobis'e girmez; ayrı kural) | 1F/3F |
| `env_hf` | Akım zarfı 1–5 kHz bant enerjisi — **yalnız destekleyici** kanıt | 1F/3F |
| `dq_flags` | Kanal sıfır/düz · kırpılma/doyum · faz RMS oranı > eşik · P < 0 · f aralık dışı · eksik örnek · kararsız besleme | — |

**Sanal tork sapmaları (C8):** Demir kaybı (~V², simülatörde ölçülen ~1,0 N·m, anmanın %2'si) ve pano–motor kablo kaybı (~I²)
dilim başına kestirilip düşülür; sabit sayılmaz. Rs girilmediyse tipik değer varsayılır ve "varsayımlı" diye işaretlenir.

### B. Yavaş yol (1 kHz, 16 384 örnek, Δf = 0,061 Hz)
| Ad | Tanım |
|---|---|
| `slip`, `slip_src` | **Birincil:** f ± f_r eksantriklik çizgilerinden bağımsız kestirim. **Yedek:** s_anma·Te/T_anma (±%30). Kaynağı kaydedilir |
| `BRB_lsb_db`, `BRB_usb_db`, `BRB_f` | f(1 ∓ 2s) çevresinde ±%30 kayma toleranslı pencerede tepe / temel (dB) ve tepe frekansı. **Yük ≥ %40 kapısı** |
| `ECC_db` | f ± f_r yan bantları |
| `BRG_o_db`, `BRG_i_db` | f ± k·BPFO / BPFI; f + k·BPFI > Nyquist olan k aranmaz. Geometri yoksa geniş bant enerjisi |
| `LF_power_ripple` | P(t)'nin 0,5–40 Hz bant gücü / ortalama P |

**Dürüst sınır:** Düşük yükte kırık çubuk teşhisi fiziksel olarak zayıftır. Arayüz yük dilimi başına bir "teşhis yeterlilik"
tablosu gösterir; yük < %40 iken BRB öznitelikleri gri görünür.

---

## 3. Durum kapısı (sırayla)

1. **Veri kalitesi:** `dq_flags` ≠ 0 → skorlanmaz. Kalıcıysa **Ölçüm sorunu** olayı açılır ve kurulum ekibine yönlenir (C9).
2. **Çalışıyor mu:** I_rms > %10 I_anma.
3. **Besleme rejimi:** pencere içi df > 0,05 Hz ya da |f − f_nom| > 1 Hz → "kararsız besleme", skorlanmaz; filo genelindeyse **Besleme olayı** (B9).
4. **Kararlı mı:** Pencerede P'nin değişim katsayısı < eşik. Çevrimli yüklerde P kümeleri ayrı çalışma durumudur (B5).
5. **Yük:** λ → `%20–40 · %40–60 · %60–80 · %80–120`.
   - λ öğrenilmiş en düşük dilimin altında ya da en yüksek dilimin üstünde **ve** T dakikadan uzun süredir orada → **Alışılmadık yük** = Kova 2 olayı (kuru çalışma, kaplin kopması, tıkanma, aşırı yük) (D10).
   - Dilim hiç öğrenilmemişse "kapsam dışı": skor yok, olay yok.

---

## 4. Anomali katmanı — etiketli arıza verisi gerektirmez [B4]

**Eğitim sunucuda, çıkarım düğümde** (G3). Her yük dilimi için yalnız sağlam veriyle:
1. **İlk sağlık kontrolü (D9):** Devreye almada mutlak (öğrenilmeyen) eşikler: VUF > %2, I2/I1 > %5, BRB > −45 dB, THD_V > %8.
   Aşılırsa temel çizgi "şüpheli" diye etiketlenir. Bu kontroller izleme boyunca paralel çalışır.
2. **Mahalanobis:** μ ve Σ (**Ledoit–Wolf büzüştürme**, öznitelik başına varyans tabanı). Sayım öznitelikleri hariç (G5).
3. **TinyML otomatik kodlayıcı:** 24→12→6→12→24, INT8 (~1 KB ağırlık; bütçe ≤ 20 KB, G6). Mahalanobis'i yenemiyorsa bu raporlanır.
4. **Eşik:** Öğrenmenin **ayrılmış son %20'lik** diliminden (iyimser eşiği önlemek için).
5. **Çapa ve uyarlama (B8):** Devreye alma temel çizgisi çapa olarak saklanır. Uyarlanan μ yalnız Normal pencerelerle ve çapadan
   sınırlı uzaklıkta güncellenir. Erken Uyarı'da uyarlama durur.

---

## 5. İzleme ve kova ataması (sunucu) [B5, B6]

**Durumlar (D1):** `Öğrenme · Normal · İzle · Erken Uyarı · Kritik`. Ayrıca olay türleri: `Ölçüm sorunu`, `Besleme olayı`, `Alışılmadık yük`, `Bara olayı`.

**Alarm kuralı (D2):** **Seviye tabanlı**: eşik aşımı + N pencere kalıcılık. Eğim alarm koşulu değildir; yalnız sıralamada ve
"hızla / yavaş kötüleşiyor / sabit" kategorisinde (D6) kullanılır. Böylece basamak arızaları (çubuk kırılması, kaplin hasarı) da yakalanır.

**Atama:** Önce anomaliyi süren öznitelik grupları bulunur (grup başına z-skor katkısı), sonra fizik değişmezleri uygulanır:

| Kova | Birincil kanıt | Ayırt edici değişmez |
|---|---|---|
| 1 Şebeke / Pano | `VUF`↑, `THD_V`↑, `contact_events`↑ | Negatif sıra akımı gerilimle açıklanıyor (`I2_res` ≈ 0). Aynı baradaki ≥ k motorda eşzamanlıysa → **bara olayı** |
| 2 Proses / Yük | Alışılmadık yük, `LF_power_ripple`↑, dilim içi P–I–cosφ kayması, yük dağılımı kayması | Elektriksel arıza imzaları (BRB, ECC, BRG, I2_res) normal |
| 3 Motor İçi | `I2_res`↑ (sargı) veya `BRB_*_db`↑ (rotor) | Gerilim dengeliyken artık negatif sıra; yan bant **bağımsız kestirilen kayma** ile birlikte kayıyor |
| 4 Mekanik | `ECC_db`↑, `BRG_*_db`↑ (birincil); `env_hf`↑ (destekleyici) | Yan bantlar f_r / rulman frekansında |

**Ayırt edilemeyen durumlar birinci sınıf çıktıdır:**
- `I2_res`↑ → "**Kova 1 (motor tarafı gevşek bağlantı) / Kova 3 (sargı) — ayırt edilemedi**". Eylem: klemens sıkılığı ve termal kamera, ardından sargı testi. Dengeli pano geriliminde motor tarafındaki yüksek dirençli bağlantı da I2 üretir.
- **Yük yönü (santrifüj pompa, radyal fan):** tıkanma, kapalı vana ve kuru çalışma gücü **düşürür** → Kova 2. Haftalar içinde yavaş artış → Kova 4 (sürtünme). Ani artış (debi artışı ya da mekanik sıkışma) → "Kova 2 / Kova 4 — ayırt edilemedi". Normal yük aralığı öğrenme döneminde otomatik bulunur. Hacimsel ve eksenel makinede tıkanma gücü artırır; bu yüzden ekipman türü kurulumda bir kez seçilir (DECISIONS B2).
- **1F modu:** VUF ve I2_res yok. Kova 1 "Sınırlı Teşhis (1F)"; I2/I1 yükselirse "Şebeke **veya** sargı (1F modunda ayrılamaz)".
- **Proses sınırı (açıkça söylenir):** Debi ve basınç ölçmeden "talep değişti" ile "tıkanma" ayrılamaz; teknisyen "proses değişti" bayrağı girebilir.

**Kalan süre (D6):** Gün sayısı değil, kategori gösterilir. Gün cinsinden tahmin ancak sahada kapatılan olaylarla kalibre edilince verilir.

**Uyarı kartı:** kova · güven · kanıt listesi (öznitelik, değer, öğrenilmiş aralık) · Türkçe eylem · durum ikon + metin + renk ile.

---

## 6. Alan uyarlaması (CORAL) [B7]

Motor başına öğrenilen temel çizgi, aynı motordaki alan kaymasını zaten büyük ölçüde emer. CORAL'ın işleri:
1. **Soğuk başlangıç:** Öğrenme dolmadan, ilk birkaç saatin pencereleriyle hedefin öznitelik kovaryansı **kaynağınkine
   (simülasyon + açık veri)** hizalanır; kaynak AE ilk günden kaba bir skor verir.
   - **Risk:** Hedefte zaten arıza varsa, hizalama o arızayı da "beyazlatıp" silebilir. Bu yüzden soğuk başlangıç skoru **yalnız ilk sağlık
     kontrolü (D9) geçildiyse** gösterilir ve "kaba" etiketi taşır.
2. **İkinci görüş sınıflandırıcısını** yeni motora taşımak.

**Ölçüm planı:** Her deney CORAL'lı ve CORAL'sız aynı bölmeyle koşulur; iki sonuç da raporlanır.
- Paderborn: çalışma koşulları arasında
- KAIST: 0 ↔ 2 ↔ 4 N·m
- LIMAN-C: yük dilimleri arasında

Sonuç kötü çıkarsa o da raporlanır.

---

## 7. Veri setlerinin rolleri

| Set | Rol | Dürüst sınır |
|---|---|---|
| Simülatör | **Boru hattı gösterimi**: 4 kova, 30 günlük senaryo, 3F/1F, PWM, bara gerilimi | Arıza imzaları dedektörün aradığı frekanslara enjekte edildiği için doğrulama döngüseldir; **başarım iddiası yalnız açık veriden** gelir. Kırık çubuk genliği AMPİRİK tablodur (J4) |
| KAIST | Kova 4 (iç/dış bilezik, eksen kaçıklığı, dengesizlik), asenkron motor akımında; yükler arası CORAL | Gerilim yok; VFD (48,5 Hz); BPFO dosyalarında iki akım kanalı boş; bir kanal ~%22 düşük kazançlı |
| LIMAN-C | Kova 3 (çubuk, sargı) + Kova 4 (rulman), 6 yük dilimi | Her durum ayrı motor → motor grubu dışı (OOD) raporlanır; birim belgesiz |
| Wang | 3I+3V: sanal tork, VUF, kırık çubuk (Tam Mod) | fs = 50 kHz **kestirimi**; Normal klasöründe gerilim sırası etiketsiz düzeltildi |
| Garcia-Perez | Kırık çubuk şiddet kademesi (0–10 mm) | Tek faz, kalkış sonrası kısa kuyruk |
| MIT | Kova 3 sargı kısa devresi, VFD 30–60 Hz | Kanal ve etiket anlamları kestirim |
| SRP | Kova 2 yük rejimleri; tork geri beslemesi var (tam yük ~40 N·m, gaz etkisi ~20 N·m) | Emüle pompa, 1 kHz, santrifüj değil |
| Paderborn | "Rulman hasarı stator akımında görünür mü" + CORAL koşul kayması | **PMSM**, asenkron iddialarının kanıtı olamaz |
| `[ÖN DOĞRULAMA — PMSM]` | Önceki 48 KB / R² = 0,9998 çalışması | Yalnız alıntı; bu depoda yeniden koşulmaz |

---

## 8. Değerlendirme protokolü (eğitimden önce sabit)

- **Sızıntı yasağı:** Bölmeler `split_group` ile fiziksel birim düzeyinde yapılır.
- **Anomali:** Eğitim yalnız sağlam kayıtlarla. Metrikler: AUROC ve sabit yanlış alarm oranında duyarlılık. **Günlük yanlış alarm
  TRL 3'te ölçülemez** (açık veriler dakikalar mertebesinde); simülasyondaki erken uyarı süresi "gösterim" diye raporlanır.
- **Atama:** Kova başına duyarlılık/kesinlik, karışıklık matrisi, "ayırt edilemedi" oranı.
- **Çapraz set:** Bir sette eşik ayarlayıp başka sette test etmek ayrıca raporlanır.
- **Eşdeğerlik (J5):** Python–C toleransı öznitelik başına (doğrusalda bağıl + mutlak taban; dB'de ±0,05 dB, yalnız gürültü tabanının 10 dB üstünde).
- Tüm sayılar betikle üretilir ve `docs/RESULTS.md`'ye otomatik yazılır.

---

## 9. Kaynak bütçesi (tasarım tahmini)

| Kalem | Tahmin |
|---|---|
| Hızlı yol çerçevesi 3200 × 6 × int32 | 77 KB |
| Yavaş yol tamponu 16 384 × float32 + yerinde gerçek FFT | 64–128 KB |
| Dilim istatistikleri (4 × (24 + 24²) float) | ~10 KB |
| AE (INT8 ağırlık + aktivasyon) | ≤ 20 KB |
| **Toplam RAM** | **~200–250 KB** → STM32H7 (1 MB) rahat; ESP32-S3 (512 KB SRAM) sığar ama sıkışık |

**Ölçülen değerler** betikle üretilen [RESULTS.md](RESULTS.md) dosyasında (kod, çalışma alanı, süre). Mikrodenetleyicide henüz ölçülmedi.

---

## 10. Ürün kararları (2 Aralık 2026)

| Konu | Karar | Ayrıntı |
|---|---|---|
| Çıkış | Yalnız tavsiye; PLC'ye yazılmaz, motor durdurulmaz | I5, D8 |
| Ağ | **Fabrika ağından yalıtılmış ayrı ağ** (kendi erişim noktamız). "Gerçek hava boşluğu" iddia edilmez. Wi-Fi yasaklı tesislerde kablosuzsuz mod | E3 |
| Mobil | Prototip: duyarlı web. Ürün: yerel ön plan servisli Android uygulaması + bakım odasında uyarı panosu | D12 |
| Besleme | 24 V DC ya da 230 V AC kumanda beslemesi | I1 |
| Bağlantı | Ethernet varsayılan (izole anahtar); OT ağına yalnız salt okunur Modbus TCP/OPC-UA; ikincil izole RS-485 (salt okunur) | A3 (onaylandı) |
| Topoloji | Tek motorlu düğüm + bara düğümü | A1, diyagram 07 |
| "2 hafta önceden" | Kategori ("hızla kötüleşiyor"); gün sayısı ancak saha kalibrasyonundan sonra | D6 |

## 11. Prototip v0 kapsamı (demo)

İlke: **her alan tasarımda düşünülür, prototip ilkel ve basit tutulur.** Bkz. [06](diagrams/06_prototip_v0.svg).

| Var (çalışır) | Tasarımda var, prototipte YOK (açıkça söylenir) |
|---|---|
| Simülatör: 6 sanal motor, 12 arıza, 3F/1F, 30 günlük bozulma | Fiziksel kart, CT, gerilim modülü; MCU'da gerçek zamanlı koşum |
| Python ve eşdeğer saf C öznitelik motoru; canlı karşılaştırma | CT doyum testi, OTA güncelleme, devreye alma ekranları |
| Veri kalitesi kapısı, alışılmadık yük, Mahalanobis; TinyML INT8 | İlk sağlık kontrolü, motor başına öğrenme, yavaş uyarlama |
| Fizik kuralları → 4 kova + "ayırt edilemedi" | Bara olayı, kalan süre kategorisi, eşik ekranı |
| FastAPI + SQLite-WAL: olay, onay, bakım kaydı, uyarısız arıza | Roller, oturum açma, HTTPS, lisans, rapor, destek paketi |
| Dört sekmeli web arayüzü; internetsiz; telefondan açılır | Android uygulaması, uyarı panosu, Modbus/OPC-UA |

## 12. Açık kalan konular (proje durduğunda)

1. KAIST: README'deki 3010 rpm, akımdan okunan ~1455 rpm ile çelişiyor (Description_v1.pdf ile netleşecek; büyük olasılıkla aktarma sonrası mil).
2. Bağımsız kayma kestirimi (f ± f_r) açık verilerin çoğunda nadiren çalışıyor: pencerelerin %0–36'sı, yalnız Wang'da %100 ([RESULTS.md](RESULTS.md), E4).
3. 1F modunda sanal torkun 3F'den farkı yalnız dengeli şebekede ölçüldü (SRP, %95 ≤ %1,8). Dengesiz şebekede ölçülmedi.
4. 4TU santrifüj pompa seti (kavitasyon, 3I+3V, 20,8 GB) indirilmedi ([MANUAL_DOWNLOADS.md](../data/MANUAL_DOWNLOADS.md)).
