# El ile indirme / onay bekleyen veri setleri

Bu dosyadaki setler otomatik akışa **dahil değildir**. Nedeni giriş gerektirmeleri, 3 GB bütçeyi aşmaları ya da lisanslarının belirsiz olması.
Veri stratejisi (2 Aralık 2026 kararı): ham veri ve eğitim **Kaggle'da**. Yerele yalnızca demo ve C eşdeğerlik testi için küçük işlenmiş dilimler iner.

## 1. 4TU — Santrifüj pompa motor akımı ve titreşimi (öncelikliydi, indirilmedi)

- **Başlık:** Motor Current and Vibration Monitoring Dataset for various Faults in an E-motor-driven Centrifugal Pump
- **URL:** https://data.4tu.nl/datasets/2b61183e-c14f-4131-829b-cc4822c369d0/2
- **Makale:** Data in Brief (Şubat 2024), PMC10751838
- **Neden değerli:** Statoris'in hedef senaryosu olan *asenkron motor + santrifüj pompa* için **3 faz akım + 3 faz gerilim** içeren tek açık set. **Kavitasyon** (Kova 2) var; ayrıca kırık rotor çubuğu ve stator sargı kısa devresi (Kova 3), rulman, eksen kaçıklığı, kaplin ve gevşek ayak (Kova 4) da var.
- **Sorun:** Tek parça **20,8 GB** `.7z` (md5 `e8507480782a8b948e4c8d78bf9d1ab2`). Sunucu HTTP Range destekliyor, ancak arşivin içini uzaktan listeleme denemesi 4TU'nun hız sınırına takıldı (HTTP 429).
- **Önerilen yol:** Bir Kaggle çekirdeğinde indirip açmak (çekirdek diski ~20 GB üstüne yetmeyebilir, önce `df` ölçülmeli) ve yalnız seçili sınıfları Kaggle veri setine dönüştürmek. 3 GB sınırını aştığı için yapılmadı.

## 2. IEEE DataPort — USP üç fazlı asenkron motor kırık rotor çubuğu

- **URL:** https://ieee-dataport.org/open-access/experimental-database-detecting-and-diagnosing-rotor-broken-bar-three-phase-induction
- **İçerik (sayfadan):** 1 hp, 4 kutuplu, 60 Hz, 34 çubuklu sincap kafesli motor; kırık çubuk kademeleri.
- **Sorun:** "Open access" olsa da indirmek için IEEE hesabıyla giriş gerekiyor. Kanal listesi (gerilim, akım, titreşim) indirmeden doğrulanamadı.
- **Adım:** IEEE hesabıyla giriş yapıp arşivi indirmek, ardından Kaggle'a özel veri seti olarak yüklemek.

## 3. Kaggle'da duran ama henüz denetlenmeyenler

| Kaggle | Boyut | Not |
|---|---|---|
| `sabermalek/imfds` (Induction Motor Fault Dataset) | 4 × 4,2 GB `.np` + `lable.csv` | Belgesi zayıf, kaynağı belirsiz; denetim sırası sonra |
| `enesbugrakayatx/wide-range-power-induction-motor-ml-dataset` | 2,3 GB CSV | 4–150 kW, sağlam/rulman/kırık çubuk; büyük olasılıkla **simülasyon**. Doğrulanmadan `[GERÇEK AÇIK VERİ SETİ]` etiketi verilemez |

## 4. Elenenler (kayıt için)

| Set | Neden |
|---|---|
| CWRU rulman | Yalnız titreşim, motor akımı yok |
| Wrocław SCIM (Zenodo 8203070) | Yalnız termal görüntü; CC BY-NC-ND |
| BBIM2023 (Mendeley f5ksvkrp73) | Simülasyon, 2 kHz |
| KAIST PMSM stator (Mendeley rgn5brrgrn) | PMSM, asenkron değil |
| Zenodo 18907022 | Yalnız makale PDF'i, veri yok |
| Zenodo 17048028 kalkış akımları | 1150 Hz ve yalnız kalkış; Garcia-Perez seti aynı işi daha iyi görüyor |
