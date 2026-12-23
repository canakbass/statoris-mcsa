# Statoris — Karar Kaydı (v0.2, 2 Aralık 2026)

Her satır kapanmış bir karardır: **karar · gerekçe · prototipteki karşılığı**.
v0.2, bağımsız mimari denetimin 30 bulgusunu içerir. Her bulgunun nasıl kapatıldığı **§K**'de listelenir.
Kullanıcı onayları **§Z**'dedir (Z1–Z3 onaylandı, 2 Aralık 2026). Açık madde yoktur.
Mimari ayrıntı: [ARCHITECTURE.md](ARCHITECTURE.md) · Filo: [07 Filo topolojisi](diagrams/07_filo_topolojisi.svg)

Durum etiketleri: **✅ var** (prototipte çalışır) · **◐ basit** (kısaltılmış hâli) · **○ yok** (tasarımda var, prototipte yok; açıkça söylenir)

---

## A. Filo ve topoloji (bir fabrikada çok cihaz)

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| A1 | Düğüm ↔ motor | İki ürün seçeneği, ikisi de v1'de: **(a) tek motorlu düğüm** (3 CT + 3 V ya da 1 V); **(b) bara düğümü**: bir gerilim seti + N×3 CT, aynı baradaki motorlar için | Bir MCC'de onlarca motor aynı baraya bağlıdır; her motora ayrı gerilim ucu açmak pahalıdır ve 50 ayrı izolasyon noktası demektir (denetim #23) | ○ |
| A2 | Sunucu | **Saha ya da alan başına 1 sunucu**. Kapasite bağlantı türüne göre belirlenir: Ethernet → yüzlerce düğüm; RS-485 → hat başına ≤ 32 birim yük ve ≤ 1200 m; Wi-Fi → ≤ ~30 istemci | Veri hızı çok düşük (~0,5 MB/gün/motor); asıl sınır fiziksel bağlantıdır (#22) | ◐ dizüstü = sunucu |
| A3 | Düğüm → sunucu ve dış dünya (**onaylandı, 2 Aralık**) | **Varsayılan: Ethernet.** Düğümler kendi izole Ethernet anahtarımız üzerinden sunucuya bağlanır (E3 ile uyumlu). **Müşteri isterse** sunucu, tesisin OT ağına **salt okunur** bir Modbus TCP / OPC-UA sunucusu açar: PLC/SCADA bizden okur, **biz hiçbir otomasyon değişkenine yazmayız** (I5, D8). **İkincil:** izole RS-485, salt okunur Modbus RTU yardımcı birimi (slave) olarak. Eski panolarda düğüm–sunucu hattı da RS-485 olabilir | Bant genişliği (#22) + yalnız tavsiye ilkesi | ○ süreç içi çağrı |
| A4 | Sunucu yokken | Düğüm otonom çalışır; 7 günlük halka tampon tutar. Tampon kayıtları `(boot_id, sayaç)` taşır (bkz. A8) | Tek arıza noktası olmamalı | ○ |
| A5 | Kimlik | Düğüm UID + QR. **Motor seri numarası varlıktan bağımsız** tutulur; motor taşınsa da geçmişi kopmaz | Motorlar sarılır ve başka pompaya taşınır (#16) | ◐ |
| A6 | Devreye alma | QR → varlığa bağla → etiket bilgisi (B2) → **kablolama testi (A7)** → **ilk sağlık kontrolü (D9)** → öğrenme başlar | Sahada en çok hata kurulumda olur | ○ |
| A7 | Kablolama testi | Faz sırası, CT polaritesi, V–I eşleşmesi. Arama uzayı: gerilim permütasyonu × akımın toplu işareti. Kısıtlar: **Q > 0** (endüktif motor) ve P > 0. Kalan **60° belirsizliği**, etiketteki cosφ ile o anki I/I_anma'dan beklenen cosφ'ye en yakın aday seçilerek çözülür; adaylar yakınsa "CT yönünü kontrol et" uyarısı verilir. **CT doyum testi** ayrıca yapılır (tepe/RMS oranı, kırpılma). 1F modunda gerilim kaynağı türü sorulur (faz-nötr / faz-faz / kumanda trafosu) | Denetim #9 doğrulandı: üç CT birden ters takılınca eski algoritma yanlış ama tutarlı eşleşme buluyordu (%30 yükte gerçek φ = 54°, bulunan −6°) | ◐ algoritma ve testleri var, ekranı yok |
| A8 | Zaman | Sunucu RTC tek zaman kaynağıdır. Düğüm `(boot_id, tekdüze sayaç)` gönderir; sunucu her bağlantıda düğüm başına bir ofset kestirir, tampondaki kayıtlar bu ofsetle zamanlanır. Saat geri giderse olay açılır. RTC pil durumu izlenir | Tampon gecikmeli geldiğinde ve düğüm yeniden başladığında zaman bozulmasın (#18) | ○ |
| A9 | Veri modeli | `Site → Alan → Pano/Bara → Varlık (motor + ekipman) → Düğüm`; `Öznitelik kaydı → Olay → Bakım işlemi`; `Model sürümü`; `Motor (seri no)` ayrı varlık | Bara olaylarını gruplamak (#13) ve motor taşınmasını izlemek (#16) için | ◐ olay ve bakım kaydı |
| A10 | Filo ekranı | Risk sırasına göre motor listesi; **bara görünümü** (aynı baradaki motorlar yan yana) | Bara kaynaklı olaylar tek bakışta görünsün | ◐ motor listesi |

## B. Motor, besleme ve varlık yapılandırması

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| B1 | Kapsam (v1) | 3 faz sincap kafesli asenkron, DOL ya da Y-Δ, 0,75–200 kW. **VFD'li motorlar "deneysel"** (onaylandı). **Pistonlu kompresör v1'de desteklenmez** (tork titreşimi f±k·f_r'de güçlü yan bant üretir) | Doğrulanmamış iddia vermemek (#15) | ✅ |
| B2 | Etiket bilgisi (zorunlu) | P_anma, V_anma, I_anma, f, rpm_anma, kutup çifti, **η_anma, cosφ_anma**, bağlantı (Y/Δ), **yolverme türü** (DOL / Y-Δ / yumuşak yolverici + bypass / VFD + bypass), **CT yeri** (hat / sargı kolu / VFD çıkışı), **CT kaynağı** (doğrudan açılır CT / mevcut koruma CT'si sekonderi), CT oranı ve sınıfı, mod (3F/1F), ekipman türü, **motor tarafında kompanzasyon kondansatörü var mı** | Yük dilimi (B4), kablolama testi (A7), sanal tork ve rejim ayrımı bunlara dayanır (#2, #14, #24) | ○ |
| B3 | Etiket bilgisi (isteğe bağlı) | Rulman tipi, rotor çubuk sayısı, stator oluk sayısı, **kablo uzunluğu ve kesiti**, ölçülmüş Rs | Kablo kaybı sanal torka yüke bağlı bir sapma ekler (#25) | ○ |
| B4 | Yük dilimleri | Yük ölçütü **λ = P_giriş / (P_anma/η_anma)**; 1F modunda **I/I_anma**. Dilimler: `%20–40 · %40–60 · %60–80 · %80–120`. Dilim sınırları öğrenme sonunda gözlenen yük dağılımına göre kaydırılabilir. Dilimde yeterli veri yoksa "öğrenilmedi" | Ölçülen P elektriksel giriştir; anmada ≈ 1,1·P_anma olur. Eski tanım tam yükteki motoru "kapsam dışı" sayıyordu (#2) | ✅ |
| B5 | Çevrimli yükler | Vidalı kompresör gibi yüklü/boşta çevrimli ekipmanda P kümelenir; her küme ayrı "çalışma durumu" olarak öğrenilir. VFD'de dilim (yük × frekans) | Kararlılık kapısı çevrimli yükte pencerelerin çoğunu atardı (#15) | ◐ yalnız yük |
| B6 | VFD (**onaylandı, 2 Aralık**) | f izlenir, PWM bandı dışlanır. Demoda ve raporlarda açıkça **"Deneysel / Faz-2 Ar-Ge Hedefi"** olarak işaretlenir | Doğrulanmamış iddia vermemek | ✅ PWM düğmesi + etiket |
| B7 | Bakım sonrası | "Bileşen değiştirildi" → ilgili dilimler yeniden öğrenmeye girer. **Kör dönem olmaz**: bu sırada skor eski temel çizgiye göre üretilmeye devam eder ve 24–48 saat boyunca bir "bakım sonrası doğrulama" kartı gösterilir; yanlış montajdan kaynaklanan erken arızalar böylece yakalanır. **"Sensör yeniden takıldı" / "Düğüm değiştirildi"** → yalnız sensöre duyarlı öznitelikler (I2, faz açıları, kanal dengesi) kısa süre yeniden öğrenilir. "Motor değiştirildi" → tam sıfırlama | #16 | ◐ bakım onayı simülasyonda arızayı giderir |
| B8 | Yavaş uyarlama | **Çapa** (devreye alma temel çizgisi) dondurulur ve saklanır. Uyarlanan μ yalnız "Normal" pencerelerle güncellenir; çapadan uzaklığına üst sınır konur ve bu uzaklığın kendisi izlenir. Erken Uyarı'da uyarlama durur | Yavaş bozulmanın "yeni normal" diye öğrenilmesi engellenir (#5) | ○ |
| B9 | Besleme rejimi | Her pencereye **rejim** etiketi verilir: **pencere içi** frekans değişimi > max(0,05 Hz; yarı-pencere çözünürlüğünün ¼'ü) ya da nominalden sapma > 1 Hz → "kararsız besleme (ör. jeneratöre geçiş)", skorlanmaz. Kararlı ama nominalden biraz farklı frekans (ör. 49,8 Hz) bayraklanmaz (M2'de LIMAN-C verisinde görüldü), ayrı "besleme olayı" sayılır. Yumuşak yolverici bypass'sız çalışıyorsa ve VFD bypass'ı varsa her rejim ayrı öğrenilir | Jeneratöre geçişte bütün filo aynı anda anormal görünmesin (#14) | ◐ f sapması kapısı |
| B10 | Kompanzasyon | Motor tarafında kondansatör varsa öznitelikler I yerine **I_aktif** ve sanal tork ile normalize edilir; yan bant dB'leri bilgi amaçlı gösterilir | Kondansatör temel akımı düşürür ve dB oranlarını kaydırır (#14) | ○ |

## C. Sinyal ve öznitelik

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| C1 | Öznitelik sözleşmesi | `ARCHITECTURE.md §2`, sürümlü (`FEATURE_SCHEMA_VERSION`) | Filoda farklı sürümler olacak | ✅ |
| C2 | Değişken fs | fs parametredir; bant sınırları fs/2'ye göre kısılır. **f + k·BPFI > Nyquist ise o k aranmaz** (ör. 2 kutuplu motorda k = 2) | #26 | ✅ |
| C3 | Kısa kayıtlar | Yavaş yol penceresi kaydın izin verdiği kadardır; Δf öznitelikle saklanır | Açık veriler 4–10 s | ✅ |
| C4 | Birimler | Anma değerine oranlanır; birimi bilinmeyen setlerde yalnız oran ve dB öznitelikleri kullanılır | | ✅ |
| C5 | 1F modunda tork | PLL ile dengeli 3 faz V yeniden kurulur; tork "varsayımlı" etiketi taşır, hata payı simülatörde ölçülür | | ✅ |
| C6 | **Negatif sıra artığı** | `I2_res = I2 − Y_n·V2` **karmaşık (fazör) olarak** hesaplanır. Y_n'nin ilk değeri etiket bilgisinden gelir (kilitli rotor admitansı ≈ I_kalkış/I_anma oranından), sonra öğrenmede güncellenir. Ayrıca I2_res'in I1'e göre **açısı** da öznitelik olarak saklanır | Büyüklük farkı arızayı küçültüp eksi bile gösterebiliyordu (#7) | ✅ |
| C7 | Kayma | **Birincil: spektrumdan bağımsız kestirim**, f ± f_r eksantriklik çizgilerinden (çubuk sayısı biliniyorsa rotor oluk harmonikleri de). **Yedek:** s ≈ s_anma·Te/T_anma, ±%30 belirsizlikle. BRB arama penceresi ±%30 kayma toleransıyla açılır; bulunan tepe frekansı da kaydedilir. Kova 3 değişmezi ("yan bant kayma ile birlikte kayar") **yalnız bağımsız kayma ile** sınanır | Etiket toleransı ±%20; eski sınama döngüseldi (#8) | ◐ yedek ve geniş pencere |
| C8 | Sanal tork sapmaları | Demir kaybı (~V²) ve kablo kaybı (~I²) **dilim başına** kestirilip düşülür; sabit sayılmaz. Rs girilmediyse etiket gücünden tipik değer varsayılır ve "varsayımlı" diye işaretlenir | #25 | ○ |
| C9 | **Veri kalitesi bayrakları** | Her öznitelik kaydı bir `dq_flags` bit alanı taşır: kanal sıfır/düz · kırpılma/doyum · faz RMS oranı > eşik (ör. 1,5) · P < 0 · f aralık dışı · eksik örnek · kararsız besleme (B9). **Bayraklı pencere skorlanmaz.** Kalıcı bayrak **"Ölçüm sorunu"** olayı açar; bu olay bakım ekibine değil kurulum ekibine yönlenir | Düşen CT'nin "sargı arızası – Kritik" üretmesi engellenir. Açık veride gerçek örnekleri var: KAIST boş kanallar ve %22 kanal kazanç farkı (#3) | ✅ |
| C10 | env_hf | Kanıt haritasında **destekleyici (○)**. Gerçek motor deneyinde doğrulanana kadar Kova 4'te birincil kanıt yalnız ECC ve BRG yan bantlarıdır | 1–5 kHz bandına oluk harmonikleri, PWM ve rezonans hâkim (#26) | ✅ |

## D. Karar mantığı ve uyarı yönetimi

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| D1 | Durumlar | `Öğrenme · Normal · İzle · Erken Uyarı · Kritik` + ayrı olay türleri: `Ölçüm sorunu`, `Besleme olayı`, `Alışılmadık yük` | Tek liste; ARCHITECTURE §5 buna eşitlendi (#21) | ✅ |
| D2 | Alarm kuralı | **Seviye tabanlı**: eşik aşımı + N pencere kalıcılık → Erken Uyarı. Eğim alarm koşulu **değildir**; yalnız sıralama ve kalan süre kategorisi için kullanılır. Basamak arızaları (çubuk kırılması, kaplin hasarı) da böylece yakalanır | Eğim şartı basamak arızalarını susturuyordu (#5) | ✅ |
| D3 | Gruplama | Aynı varlık + kova için tek açık olay. **Aynı baradaki ≥ k motorda eşzamanlı Kova 1 → tek "bara olayı"** | Bara kaynaklı alarm yağmurunu önlemek (#13) | ◐ motor başına tek olay; bara olayı yok |
| D4 | Olay yaşam döngüsü | Onayla · ertele (süreli; **Kritik'e yükselirse erteleme bozulur**) · kapat. Kapatma sonuçları: **doğru / yanlış / doğrulanamadı / erken** + bulgu (kova, bileşen, eylem) | #12, #30 | ◐ onayla ve kapat; erteleme yok |
| D5 | Kritiklik | A/B/C; sıralamayı ve eşik marjını etkiler | ○ |
| D6 | Kalan süre | **Sayı değil kategori**: "hızla kötüleşiyor / yavaş kötüleşiyor / sabit". Gün cinsinden süre, ancak sahada kapatılan olaylarla kalibre edildikten sonra verilir (ürün) | Skor uzayında doğrusal ekstrapolasyon fiziksel değildir; "12 gün nereden çıktı?" sorusuna cevabımız olmaz (#19) | ○ |
| D7 | Yanlış alarm bütçesi | **Saha düzeyinde** tanımlanır: hedef ≤ 2 yanlış Erken Uyarı / hafta / saha, kritikliğe göre ağırlıklı. **TRL 3'te ölçülemez**: açık veriler dakikalar mertebesinde. Ölçüm ilk gerçek motor deneyinde başlar | Motor başına bütçe 50 motorda günde 1,5 alarm eder (#13, #20) | ○ (ölçülemez, böyle söylenir) |
| D8 | Koruma rölesi değildir | "Statoris bir motor koruma cihazı değildir; mevcut korumaların yerine geçmez." | Sorumluluk | ✅ metin |
| D9 | **İlk sağlık kontrolü** | Devreye almada **mutlak, öğrenilmeyen** eşikler: VUF > %2 · I2/I1 > %5 · BRB yan bandı > −45 dB · THD_V > %8 · ECC yan bandı aşırı. Aşılırsa öğrenme **"şüpheli temel çizgi"** etiketi alır ve kullanıcıya gösterilir. Bu mutlak kontroller izleme boyunca da paralel çalışır | Kestirimci bakım cihazı çoğu zaman zaten şüpheli motora takılır; mevcut arıza "normal" diye öğrenilmesin (#4). Eşikler literatürdeki kural-başparmağı değerlerdir; sahada ayarlanır | ○ |
| D10 | **Alışılmadık yük** | "Çalışıyor (I > %10 I_anma) ama λ öğrenilmiş en düşük dilimin altında ya da en yüksek dilimin üstünde" durumu T dakikadan uzun sürerse **Kova 2 olayı** açılır: kuru çalışma, kaplin/kayış kopması, tıkanma (düşük yük) ya da aşırı yük; yönü D11. "Kapsam dışı" (hiç öğrenilmemiş) ile "alışılmadık" ayrı durumlardır | Eski kapı Kova 2'nin vaat ettiği arızaları skorlamadan atıyordu (#1) | ✅ |
| D11 | Kova 2'nin kanıtı | (a) Alışılmadık yük (D10), (b) `LF_power_ripple`, (c) dilim içinde P–I–cosφ ilişkisinin kayması, (d) öğrenilmiş yük dağılımının (çalışma çevrimi) kayması. (e) **yük yönü**: santrifüj pompa ve radyal fanda düşüş = tıkanma/kuru çalışma, yavaş artış = sürtünme (Kova 4), ani artış = belirsiz. Normal aralık otomatik öğrenilir; yalnız ekipman türü kurulumda bir kez seçilir. **Bilinen sınır:** proses ölçümü (debi, basınç) olmadan "talep değişti" ile "tıkanma" ayrılamaz; teknisyen "proses değişti" bayrağı girebilir | Dilime koşullu model yük değişimini komşu dilimde normal görür (#6) | ✅ |
| D12 | Uyarı teslimi | **Prototip:** arayüzde vardiya özeti (açık ve onaylanmamış olaylar). **Ürün:** bakım odasında sesli/ışıklı uyarı panosu (sunucuya kablolu); isteğe bağlı GSM modemle SMS, yalnız müşteri yazılı onay verirse ve tek yönlü. Onaylanmamış Kritik X dakika sonra yükseltilir. **Lamba tek kaynaktan:** düğümün sert eşikleri, sunucu eşiklerinin belgelenmiş bir alt kümesidir; lamba yanarken arayüz "Normal" gösteremez | Gece vardiyasında kimse Wi-Fi kapsamında olmayabilir (#11) | ◐ açık olay listesi |
| D13 | Eşik yetkisi | Eşik değişikliği yalnız **Bakım yöneticisi** rolüne açıktır; denetim izine yazılır; geri alınabilir | #30 | ○ |

## E. Kullanıcılar, ağ ve güvenlik

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| E1 | Roller | Teknisyen · Bakım yöneticisi · Yönetici | | ◐ tek rol |
| E2 | Kimlik | Yerel hesaplar. Yönetici parolası unutulursa sunucuda fiziksel erişimle (konsol + donanım düğmesi) sıfırlanır | #28 | ○ |
| E3 | Ağ | **"Fabrika ağından yalıtılmış ayrı ağ"**: kendi erişim noktamız, fabrika BT ağına ve internete köprü yok. **"Gerçek hava boşluğu" iddiası kullanılmaz**: hücresel verisi açık kişisel telefonlar bağlanır. Kurulum kontrol listesi müşteri BT'sinin Wi-Fi onayını (kanal planı, WIDS) içerir. **"Kablosuzsuz mod":** Wi-Fi yasaklı tesislerde (savunma) yalnız kablolu bağlantı ve bakım ofisinde sabit ekran/kiosk | #10 | ✅ hotspot |
| E4 | Şifreleme | Ürün: yerel sertifika otoritesi + HTTPS; düğüm mesajlarında HMAC | | ○ |
| E5 | Güncelleme | İmzalı paket; USB bellek **ya da** USB'nin yasak olduğu tesislerde servis dizüstüsünden kablolu aktarım. Geri alma desteklenir | #28 | ○ |
| E6 | Denetim izi | Onaylar, eşik değişiklikleri, model sürümleri ve saat atlamaları | ○ |
| E7 | KVKK | Yalnız kullanıcı adı ve işlem kaydı | | ✅ |
| E8 | Uzaktan destek | **"Destek paketi dışa aktar"**: seçili varlığın öznitelikleri, model sürümleri ve olay günlüğü, imzalı zip olarak; müşteri bunu kendi kanalıyla gönderir. Ürün: müşterinin açıp kapattığı, süreli ve salt okunur uzak oturum seçeneği, **açık bir istisna** olarak belgelenir. Destek sözleşmesinde yerinde ziyaret SLA'sı | İnternet yokken her sorun saha ziyareti olmasın (#28) | ○ |
| E9 | Erişilebilirlik ve dil | Durum her yerde **renk + ikon + metin** ile gösterilir. Arayüz Türkçe; İngilizce v2 | Renk körlüğü (#30) | ✅ |

## F. Veri ve depolama

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| F1 | Saklama | Öznitelikler 90 gün tam çözünürlük, sonra saatlik özet; olaylar süresiz | ○ |
| F2 | Ham pencere | Servis modunda ve Erken Uyarı anında 1 pencere; motor başına ≤ 50. Ethernet'te aktarılır, RS-485'te yalnız istek üzerine | Bant genişliği bütçesi (#22) | ○ |
| F3 | Yedek ve dayanıklılık | Günlük SQLite yedeği; **sunucu UPS üzerinde**, kesintide düzgün kapanır; SQLite WAL + `synchronous=FULL`. Fabrika sıfırlama ve kurtarma prosedürü yazılır | Elektrik kesintisinde veritabanı bozulmasın (#28) | ◐ WAL |
| F4 | Rapor | Aylık PDF/CSV: kesinlik, **kaçırılan arıza sayısı**, medyan erken uyarı süresi | #12 | ○ |
| F5 | **Uyarısız arıza kaydı** | Varlık ekranında "Uyarısız arıza / duruş bildir" düğmesi; son 30 günün skor geçmişi bu kayda geriye dönük bağlanır | Kaçırılan arıza ölçülmezse duyarlılık bilinmez (#12) | ✅ |

## G. Model yaşam döngüsü

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| G1 | Kapsam | Motor başına model. **Soğuk başlangıç kaynağı: simülasyon + açık veri** (filo verisi değil). İleride, müşteri sözleşmesinde isteğe bağlı bir maddeyle anonim öznitelik paylaşımı olabilir | Bulutsuz sistemde filo verisi toplanamaz (#29) | ◐ altı motor ortak temel çizgi kullanır |
| G2 | Sürümleme | varlık · sürüm · eğitim aralığı · öznitelik şema sürümü · metrikler | ○ |
| G3 | Nerede eğitilir | **Sunucuda.** Düğüm yalnız çıkarım yapar: Mahalanobis istatistiklerini ve AE ağırlıklarını sunucudan alır. (ARCHITECTURE'daki "MCU'da Welford" ifadesi kaldırıldı) | Tek doğru kaynak (#21) | ✅ |
| G4 | Sahadan öğrenme | Kapatılan olaylar etiketli örnek olarak birikir | | ◐ |
| G5 | Mahalanobis sağlamlığı | **Ledoit–Wolf büzüştürme** + öznitelik başına varyans tabanı. Sayım öznitelikleri (`contact_events`) Mahalanobis'e girmez, ayrı kural olur. **Eşik, öğrenmenin ayrılmış son %20'lik diliminden** alınır | Tekil Σ ve iyimser eşik ilk hafta yanlış alarm patlatır (#27) | ✅ |
| G6 | AE bütçesi | 24→12→6→12→24 INT8 ≈ 1 KB ağırlık. Hedef **≤ 20 KB** (ağırlık + aktivasyon). DSP tamponları ayrıca raporlanır | Tek sayı (#21) | ✅ |

## H. Ticari ve lisans

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| H1 | Lisans (**onaylandı, 2 Aralık**) | Çevrimdışı imzalı dosya: site kimliği + N düğüm kotası + bitiş tarihi. **Süre dolunca:** temel canlı izleme ve kritik eşik alarmı **sürer**; 4 kova kök neden teşhisi, bozulma trendi/RUL raporları, geçmiş analiz ve **yeni model güncellemeleri kilitlenir**. **Bilinen sonuç ve önlem:** Bu dönemde bakım yapılırsa (B7) yeniden öğrenme yapılamaz ve eski temel çizgi yanlış alarm üretebilir. Bu yüzden o motor "temel çizgi doğrulanmamış — lisans gerekli" durumuna geçer; kritik alarm yalnız mutlak eşiklerle (D9) sürer. Saat geri alma koruması: tekdüze "en son görülen zaman" | İş modeli korunur, güvenlik izlemesi kesilmez (denetim #17 riski bilinçli kabul edildi) | ○ |

## I. Kurulum ve donanım (ürün)

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| I1 | Besleme | 24 V DC **ya da 230 V AC** kumanda beslemesi (iki giriş seçeneği); yalıtımlı; süperkapasitörle son kayıt | Pek çok panoda kumanda 230 V AC (#24) | ○ |
| I2 | CT seçimi | Aralıklar: 5/10/20/50/100/200 A. Küçük akımlarda iletken birkaç tur sarılarak geçirilir. Bant genişliği ≥ 5 kHz. **Mevcut koruma CT'si sekonderinden ölçmek** desteklenir; sekonder açık devre bırakılmaz (yazılı güvenlik talimatı, kısa devre köprülü klemens) | 0,75 kW motor ~1,8 A çeker; 50 A CT'nin %3,6'sı (#24) | ○ |
| I3 | Kalibrasyon | Fabrika kalibrasyonu + sahada **kanallar arası göreli denge temel çizgisi** (devreye almada öğrenilir) | Açılır CT her takılışta değişir; sahada referans yok (#24) | ○ |
| I4 | Gerilim ucu | Sigortalı, galvanik yalıtımlı; CAT III 600 V hedefi | | ○ |
| I5 | Uyarı çıkışı | Kuru kontak → yalnız lamba/siren | Kullanıcı kararı | ○ |
| I6 | Yerel gösterge | 3 LED + durumu metinle gösteren küçük etiket (renk körlüğü) | | ○ |
| I7 | Kurulum yetkisi | Pano içi kurulumu **yetkili elektrikçi** yapar, kilitleme-etiketleme (LOTO) prosedürüyle. Kurulum kılavuzu bunu zorunlu tutar | #29 | ○ |
| I8 | Sertifika yol haritası | CE (LVD, EMC; Wi-Fi varsa RED), güvenlik için IEC 61010-1, EMC için EN 61326-1. "Akredite laboratuvar" desteği bu adımdır | #29 | ○ |

## J. Doğrulama ve dürüstlük

| # | Konu | Karar | Gerekçe | v0 |
|---|---|---|---|---|
| J1 | Sızıntı yasağı | `split_group` ile fiziksel birim düzeyinde bölme | | ✅ |
| J2 | Kaynak etiketleri | Her ekranda ve raporda | | ✅ |
| J3 | Sayılar | Betikle üretilir, `docs/RESULTS.md`'ye otomatik yazılır | | ✅ |
| J4 | **Simülatörün rolü** | Simülatör sonuçları **"boru hattı gösterimi"** diye etiketlenir; **başarım iddiası yalnız açık veriden** gelir. Gerekçe: arıza imzaları dedektörün aradığı frekanslara enjekte ediliyor, yani doğrulama döngüsel. Simülatöre gerçekçilik için f kayması (±0,1 Hz), ±%5 gerilim değişimi ve CT faz hatası eklenir. Kırık çubuk genliği **AMPİRİK dB tablosudur** (formül birincil kaynakla doğrulanamadı) | #20 | ✅ |
| J5 | Eşdeğerlik toleransı | Python–C toleransı **öznitelik başına**: doğrusal büyüklüklerde bağıl + mutlak taban; dB özniteliklerinde ±0,05 dB, yalnız tepe gürültü tabanının 10 dB üstündeyse | Gürültü tabanındaki bir binin log değeri float32 ile float64 arasında 1e-4'ten fazla değişir (#30) | ✅ |
| J6 | Demo riskleri | Yedek yollar: telefonu USB tethering ile bağlamak, dizüstü ekranından göstermek, önceden kaydedilmiş video. Android'in internetsiz ağdan düşmesine karşı telefonda "Wi-Fi'da kal" ayarı | #30 | ✅ |

---

## K. Bağımsız denetim bulgularının kapanışı (2 Aralık 2026)

| Bulgu | Sonuç | Nerede kapandı |
|---|---|---|
| #1 Durum kapısı Kova 2'yi atıyor | Kabul | D10, D11 |
| #2 Yük dilimi P/P_anma hatası | Kabul | B4, B2 |
| #3 Sensör arızası alarmı yok | Kabul | C9, D1 |
| #4 Arızalı motor "sağlam" öğreniliyor | Kabul | D9, G1 (CORAL kaynağı simülasyon + açık veri) |
| #5 Eğim şartı ve yavaş uyarlama | Kabul | D2, B8 |
| #6 Dilime koşullu model Kova 2'yi göremez | Kabul; sınır açıkça söylenir | D11 |
| #7 I2_excess büyüklükle | Kabul | C6; gevşek bağlantı için "Kova 1 (motor tarafı bağlantı) / Kova 3 ayırt edilemedi" çıktısı ARCHITECTURE §5'e eklendi |
| #8 Kayma döngüsel | Kabul | C7 |
| #9 Kablolama testinde 60° belirsizliği | **Doğrulandı** (%30 yükte φ 54° → −6°) ve kabul | A7; `align_voltage_to_current` düzeltiliyor |
| #10 Hava boşluğu iddiası | Kabul | E3 |
| #11 Uyarı teslimi | Kabul | D12 |
| #12 Kaçırılan arıza kaydı | Kabul | D4, F4, F5 |
| #13 Filo ölçeğinde alarm bütçesi | Kabul | D3, D7, A9 |
| #14 Besleme ve yolverme rejimleri | Kabul | B2, B9, B10 |
| #15 Kompresörler | Kabul | B1, B5 |
| #16 Bakım sonrası kör dönem | Kabul | B7, A5 |
| #17 Lisans çelişkisi | Kabul | H1 |
| #18 Zaman damgası | Kabul | A8, A4 |
| #19 Kalan süre ekstrapolasyonu | Kabul | D6; diyagram 06 güncellendi |
| #20 Simülatör doğrulaması döngüsel | Kabul; formül doğrulanamadı → AMPİRİK tablo | J4, D7 |
| #21 Belgeler arası çelişkiler | Kabul; tek düzeltme turu | ARCHITECTURE, diyagram 04/06 |
| #22 RS-485 ile A2 uyumsuzluğu | Kabul (Ethernet varsayılan) | A2, A3, F2 |
| #23 1 düğüm = 1 motor pahalı | Kabul | A1 |
| #24 CT seçimi ve kalibrasyon | Kabul | I1, I2, I3, B2 |
| #25 Sanal tork girdileri | Kabul | B3, C8 |
| #26 env_hf zayıf; Nyquist | Kabul | C10, C2 |
| #27 Mahalanobis sağlamlığı | Kabul | G5 |
| #28 Uzaktan destek ve sunucu dayanıklılığı | Kabul | E2, E5, E8, F3 |
| #29 Filo kaynaklı CORAL, sertifika, kurulum yetkisi | Kabul | G1, I7, I8 |
| #30 Eşik yetkisi, erteleme, erişilebilirlik, demo | Kabul | D4, D13, E9, J5, J6 |

---

## Z. Kullanıcı onayları

| # | Konu | Durum |
|---|---|---|
| Z1 | Lisans süresi dolunca | **Onaylandı (2 Aralık)** → H1. İzleme + kritik alarm sürer; teşhis, trend/RUL, geçmiş analiz ve model güncellemeleri kilitlenir |
| Z2 | Bağlantı | **Onaylandı (2 Aralık)** → A3. Ethernet varsayılan; OT ağına yalnız salt okunur Modbus TCP/OPC-UA; ikincil izole RS-485 (salt okunur Modbus RTU) |
| Z3 | VFD | **Onaylandı (2 Aralık)** → B6. "Deneysel / Faz-2 Ar-Ge Hedefi" |

Açık kullanıcı onayı bekleyen madde yoktur.
