# Statoris — Veri Seti Kataloğu (Milestone 0)

_Otomatik üretildi: `scripts/build_catalog.py` ← Kaggle denetimi `2026-12-02T13:42:48Z + 2026-12-02T13:52:51Z + 2026-12-02T16:04:41Z`. Sayıların tamamı `scripts/inspect_datasets.py` ölçümlerinden gelir; 'Yorum' kısımları elle yazılmıştır._

**Veri stratejisi:** Ham veri ve eğitim Kaggle'da (`canakbasss/statoris-m0-dataset-inspect`). Yerele yalnızca demo ve C eşdeğerlik testi için küçük işlenmiş dilimler iner. Bütçe dışı ya da giriş gerektiren setler: [MANUAL_DOWNLOADS.md](MANUAL_DOWNLOADS.md).

## Özet

| Set | Etiket | Motor | Biçim | Dosya | Boyut | Durum |
|---|---|---|---|---|---|---|
| [Paderborn University KAt Bearing DataCenter](#paderborn) | [GERÇEK AÇIK VERİ SETİ] | Inverterle sürülen sabit mıknatıslı senkron motor (PMSM), 42 | .mat (MATLAB 5) | 2560 | 22 367.8 MB | ✅ denetlendi |
| [KAIST rotating machine — vibration, acoustic, temperature, m](#kaist) | [GERÇEK AÇIK VERİ SETİ] | 3 faz asenkron motor, 3010 rpm (README) | .tdms (NI) | 45 | 4 390.6 MB | ✅ denetlendi |
| [Inter-turn short-circuit in induction motor: flux and curren](#mit_itsc) | [GERÇEK AÇIK VERİ SETİ] | Asenkron (başlıktan; 'MIT' = Motor de Indução Trifásico olab | Tektronix MSO4034B osiloskop CSV (4 kanal) | 2617 | 8 674.0 MB | ✅ denetlendi |
| [Motor Current for Broken Rotor Bar Detection (Wang Tianyi)](#wang_brb) | [GERÇEK AÇIK VERİ SETİ] | Belgelenmemiş (kırık rotor çubuğu → asenkron motor olduğu çı | CSV (zip içinde) | 20 | 322.0 MB | ✅ denetlendi |
| [LIMAN-C: Three-Phase Induction-Motor Current Measurements un](#liman_c) | [GERÇEK AÇIK VERİ SETİ] | 3 faz asenkron (4 ayrı fiziksel motor grubu) | CSV (kanal başına bir dosya, zip içinde) | 1440 | 255.0 MB | ✅ denetlendi |
| [Direct-on-line start-up currents of a 1 hp induction motor w](#garcia_perez_drilled_bar) | [GERÇEK AÇIK VERİ SETİ] | WEG 00136APE48T, 3 faz sincap kafesli asenkron, 1 hp, 220 V, | .mat (MATLAB 5, zip içinde) | 1650 | 143.3 MB | ✅ denetlendi |
| [Experimental Multi-Channel Electrical and Torque Dataset for](#srp_pump_drive) | [GERÇEK AÇIK VERİ SETİ] | Şebekeye bağlı asenkron makine (3 çift kutup) + ABB ACS800 D | ['.csv'] | 900 | 298.9 MB | ✅ denetlendi |

## Kova kapsamı

| Kova | Gerçek açık veri | Simülasyon |
|---|---|---|
| 1 Şebeke/Pano | Wang (VUF ölçülebilir, ama arıza sınıfı yok) | ✅ dengesizlik, harmonik, gevşek kontak |
| 2 Proses/Yük | SRP (emüle pompa) | ✅ kavitasyon, tıkanma, kuru çalışma |
| 3 Motor İçi | Wang, LIMAN-C, Garcia-Perez, MIT | ✅ kırık çubuk, sargı kısa devresi |
| 4 Mekanik | KAIST, LIMAN-C, Paderborn (PMSM) | ✅ rulman, eksen kaçıklığı, sürtünme |

**Boşluk:** Kova 1 için gerçek arıza verisi yok; yalnız simülasyon. Kavitasyonlu gerçek santrifüj pompa verisi (4TU, 20,8 GB) onay bekliyor.

## Paderborn University KAt Bearing DataCenter
<a id="paderborn"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://mb.uni-paderborn.de/en/kat/research/bearing-datacenter/data-sets-and-download
- **Erişim:** Kaggle mirror dippatel03/paderborn-db (resmî sunucu: groups.uni-paderborn.de/kat/BearingDataCenter/)
- **Lisans:** Resmî sayfada açık lisans metni yok; atıf isteniyor (Lessmeier vd. 2016). Zenodo yansısı CC BY 4.0 yazıyor ama yükleyen yazar değil. Ticari kullanım öncesi KAt ile teyit edilmeli.
- **Atıf:** C. Lessmeier, J. K. Kimotho, D. Zimmer, W. Sextro, 'Condition Monitoring of Bearing Damage in Electromechanical Drive Systems by Using Motor Current Signals of Electric Motors: A Benchmark Data Set for Data-Driven Classification', PHM Society European Conf., 2016.
- **Motor:** Inverterle sürülen sabit mıknatıslı senkron motor (PMSM), 425 W — ASENKRON DEĞİL (Lessmeier vd. 2016)
- **Biçim / dosya / boyut:** .mat (MATLAB 5) / 2560 / 22 367.8 MB
- **Denetim süresi:** 7.4 s

### Kanallar

```json
{
 "force": {
  "n_samples": 16008,
  "raster": "Mech_4kHz",
  "fs_hz_from_4s": 4002.0
 },
 "phase_current_1": {
  "n_samples": 256823,
  "raster": "HostService",
  "fs_hz_from_4s": 64205.8
 },
 "phase_current_2": {
  "n_samples": 256823,
  "raster": "HostService",
  "fs_hz_from_4s": 64205.8
 },
 "speed": {
  "n_samples": 16008,
  "raster": "Mech_4kHz",
  "fs_hz_from_4s": 4002.0
 },
 "temp_2_bearing_module": {
  "n_samples": 5,
  "raster": "Temp_1Hz",
  "fs_hz_from_4s": 1.2
 },
 "torque": {
  "n_samples": 16008,
  "raster": "Mech_4kHz",
  "fs_hz_from_4s": 4002.0
 },
 "vibration_1": {
  "n_samples": 256823,
  "raster": "HostService",
  "fs_hz_from_4s": 64205.8
 }
}
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| K001 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| K002 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| K003 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| K004 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| K005 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| K006 | Sağlam | {"kind": "sağlam", "location": "—", "n_files": 80} |
| KA01 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA03 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA04 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış bilezik", "n_files": 80} |
| KA05 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA06 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA07 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA08 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA09 | 4 Mekanik | {"kind": "yapay hasar", "location": "dış bilezik", "n_files": 80} |
| KA15 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış bilezik", "n_files": 80} |
| KA16 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış bilezik", "n_files": 80} |
| KA22 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış bilezik", "n_files": 80} |
| KA30 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış bilezik", "n_files": 80} |
| KB23 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış+iç bilezik", "n_files": 80} |
| KB24 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış+iç bilezik", "n_files": 80} |
| KB27 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "dış+iç bilezik", "n_files": 80} |
| KI01 | 4 Mekanik | {"kind": "yapay hasar", "location": "iç bilezik", "n_files": 80} |
| KI03 | 4 Mekanik | {"kind": "yapay hasar", "location": "iç bilezik", "n_files": 80} |
| KI04 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |
| KI05 | 4 Mekanik | {"kind": "yapay hasar", "location": "iç bilezik", "n_files": 80} |
| KI07 | 4 Mekanik | {"kind": "yapay hasar", "location": "iç bilezik", "n_files": 80} |
| KI08 | 4 Mekanik | {"kind": "yapay hasar", "location": "iç bilezik", "n_files": 80} |
| KI14 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |
| KI16 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |
| KI17 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |
| KI18 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |
| KI21 | 4 Mekanik | {"kind": "gerçek hasar (hızlandırılmış ömür)", "location": "iç bilezik", "n_files": 80} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 6 örnek)</summary>

```json
{"file": "N09_M07_F10_K001_1.mat", "f0_hz": 60.17, "angle_deg": -119.6, "rms": {"phase_current_1": 1.6566, "phase_current_2": 1.6664}, "speed_mean": 899.7, "torque_mean": 1.2}
{"file": "N15_M01_F10_K001_1.mat", "f0_hz": 100.0, "angle_deg": -120.0, "rms": {"phase_current_1": 0.9212, "phase_current_2": 0.927}, "speed_mean": 1499.6, "torque_mean": 0.638}
{"file": "N15_M07_F04_K001_1.mat", "f0_hz": 101.01, "angle_deg": -119.7, "rms": {"phase_current_1": 1.7589, "phase_current_2": 1.7535}, "speed_mean": 1499.6, "torque_mean": 1.257}
{"file": "N15_M07_F10_K001_1.mat", "f0_hz": 99.97, "angle_deg": -120.0, "rms": {"phase_current_1": 1.7669, "phase_current_2": 1.7658}, "speed_mean": 1499.6, "torque_mean": 1.262}
{"file": "N09_M07_F10_KA04_1.mat", "f0_hz": 60.0, "angle_deg": -119.7, "rms": {"phase_current_1": 1.6416, "phase_current_2": 1.6545}, "speed_mean": 899.6, "torque_mean": 1.184}
{"file": "N15_M01_F10_KA04_1.mat", "f0_hz": 100.08, "angle_deg": -120.0, "rms": {"phase_current_1": 0.7695, "phase_current_2": 0.7822}, "speed_mean": 1499.7, "torque_mean": 0.524}
```
</details>

### Uyarılar (denetimden)

- Motor PMSM ve inverter beslemeli: temel frekans şebeke 50 Hz değil; asenkron motor bulguları (kayma, BRB yan bantları) bu setle doğrulanamaz.
- Yalnız 2 faz akım var; gerilim kanalı yok → Clarke dönüşümü için ia+ib+ic=0 varsayımı gerekir.
- Kaggle yansısında lisans alanı boş.

### Yorum

- **Rol:** Kova 4 (rulman) — 'rulman hasarı stator akımında görünür mü' kanıtı; çalışma koşulları arası CORAL deneyi.
- **Karar:** KULLANILACAK, ama asenkron motor iddialarının kanıtı olarak DEĞİL. Motor PMSM: ölçülen temel frekans 1500 rpm'de ~100 Hz, 900 rpm'de ~60 Hz → 4 kutup çifti, inverter beslemeli.

## KAIST rotating machine — vibration, acoustic, temperature, motor current (varying load)
<a id="kaist"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://data.mendeley.com/datasets/ztmf3m7h5x/3
- **Erişim:** Kaggle birebir yansı antonionicassio3/kaist-rotating-machine-varying-load
- **Lisans:** CC BY 4.0
- **Atıf:** W. Jung, S.-H. Yun, J. Bae, D. Lim, S.-H. Kim, Y.-H. Park, 'Vibration, acoustic, temperature, and motor current dataset of rotating machine under varying operating conditions for fault diagnosis', Data in Brief 48 (2023) 109049, doi:10.1016/j.dib.2023.109049
- **Motor:** 3 faz asenkron motor, 3010 rpm (README)
- **Biçim / dosya / boyut:** .tdms (NI) / 45 / 4 390.6 MB
- **Denetim süresi:** 41.8 s

### Kanallar

```json
{
 "Log/cDAQ9185-1F486B5Mod1/ai0": {
  "n_samples": 1536492,
  "wf_increment": 3.905e-05,
  "fs_hz": 25608.195,
  "unit": "°C"
 },
 "Log/cDAQ9185-1F486B5Mod1/ai1": {
  "n_samples": 1536492,
  "wf_increment": 3.905e-05,
  "fs_hz": 25608.195,
  "unit": "°C"
 },
 "Log/cDAQ9185-1F486B5Mod2/ai0": {
  "n_samples": 1536492,
  "wf_increment": 3.905e-05,
  "fs_hz": 25608.195,
  "unit": "A"
 },
 "Log/cDAQ9185-1F486B5Mod2/ai2": {
  "n_samples": 1536492,
  "wf_increment": 3.905e-05,
  "fs_hz": 25608.195,
  "unit": "A"
 },
 "Log/cDAQ9185-1F486B5Mod2/ai3": {
  "n_samples": 1536492,
  "wf_increment": 3.905e-05,
  "fs_hz": 25608.195,
  "unit": "A"
 }
}
```

**files_with_missing_current:**
```json
[
 "0Nm_BPFO_03",
 "0Nm_BPFO_10",
 "0Nm_BPFO_30",
 "2Nm_BPFO_03",
 "2Nm_BPFO_10",
 "2Nm_BPFO_30",
 "4Nm_BPFO_03",
 "4Nm_BPFO_10",
 "4Nm_BPFO_30"
]
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| BPFI | 4 Mekanik | {"loads_Nm": ["0", "2", "4"], "severities": ["03", "10", "30"], "n_files": 9} |
| BPFO | 4 Mekanik | {"loads_Nm": ["0", "2", "4"], "severities": ["03", "10", "30"], "n_files": 9} |
| Misalign | 4 Mekanik | {"loads_Nm": ["0", "2", "4"], "severities": ["01", "03", "05"], "n_files": 9} |
| Normal | Sağlam | {"loads_Nm": ["0", "2", "4"], "severities": [], "n_files": 3} |
| Unbalance | 4 Mekanik | {"loads_Nm": ["0", "2", "4"], "severities": ["0583mg", "1169mg", "1751mg", "2239mg", "3318mg"], "n_files": 15} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 6 örnek)</summary>

```json
{"file": "0Nm_BPFI_03", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 256081, "Log/cDAQ9185-1F486B5Mod2/ai3": 256081}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0.0}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.3151, "Log/cDAQ9185-1F486B5Mod2/ai2": 2.3144, "Log/cDAQ9185-1F486B5Mod2/ai3": 1.8081}, "top_peaks_first": [[48.5002, 1.0], [24.3001, 0.015], [72.8003, 0.014], [242.701, 0.01], [145.601, 0.008], [5.50002, 0.008]], "f0_hz": 48.548, "amp": {"Log/cDAQ9185-1F486B5Mod2/ai0": 3.2607, "Log/cDAQ9185-1F486B5Mod2/ai2": 3.2602, "Log/cDAQ9185-1F486B5Mod2/ai3": 2.546}, "angle_deg_rel_first": {"Log/cDAQ9185-1F486B5Mod2/ai0": -0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 119.4, "Log/cDAQ9185-1F486B5Mod2/ai3": -119.3}, "seq_ratio_neg_over_pos": 13.1661, "sequence": "acb", "unbalance_pct": 7.595}
{"file": "0Nm_Normal", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 256081, "Log/cDAQ9185-1F486B5Mod2/ai3": 256081}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0.0}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.2004, "Log/cDAQ9185-1F486B5Mod2/ai2": 2.1741, "Log/cDAQ9185-1F486B5Mod2/ai3": 1.7214}, "top_peaks_first": [[48.5002, 1.0], [72.7003, 0.011], [24.3001, 0.01], [242.501, 0.009], [5.40002, 0.008], [145.501, 0.007]], "f0_hz": 48.497, "amp": {"Log/cDAQ9185-1F486B5Mod2/ai0": 3.1011, "Log/cDAQ9185-1F486B5Mod2/ai2": 3.0641, "Log/cDAQ9185-1F486B5Mod2/ai3": 2.4258}, "angle_deg_rel_first": {"Log/cDAQ9185-1F486B5Mod2/ai0": -0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 119.6, "Log/cDAQ9185-1F486B5Mod2/ai3": -119.2}, "seq_ratio_neg_over_pos": 13.4882, "sequence": "acb", "unbalance_pct": 7.414}
{"file": "2Nm_BPFO_30", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": "kanal boş", "Log/cDAQ9185-1F486B5Mod2/ai3": "kanal boş"}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.4287, "Log/cDAQ9185-1F486B5Mod2/ai2": NaN, "Log/cDAQ9185-1F486B5Mod2/ai3": NaN}, "top_peaks_first": [[48.6002, 1.0], [24.4001, 0.03], [72.9003, 0.029], [22.5001, 0.012], [243.201, 0.012], [311.501, 0.01]], "note": "boş/NaN akım kanalı var; 3 faz kontrolü atlandı"}
{"file": "2Nm_Misalign_05", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 256081, "Log/cDAQ9185-1F486B5Mod2/ai3": 256081}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0.0}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.4336, "Log/cDAQ9185-1F486B5Mod2/ai2": 2.4246, "Log/cDAQ9185-1F486B5Mod2/ai3": 1.8992}, "top_peaks_first": [[48.6002, 1.0], [24.4001, 0.022], [72.9003, 0.019], [243.201, 0.012], [145.901, 0.01], [311.401, 0.008]], "f0_hz": 48.639, "amp": {"Log/cDAQ9185-1F486B5Mod2/ai0": 3.4261, "Log/cDAQ9185-1F486B5Mod2/ai2": 3.4138, "Log/cDAQ9185-1F486B5Mod2/ai3": 2.6727}, "angle_deg_rel_first": {"Log/cDAQ9185-1F486B5Mod2/ai0": -0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 119.4, "Log/cDAQ9185-1F486B5Mod2/ai3": -119.5}, "seq_ratio_neg_over_pos": 13.3122, "sequence": "acb", "unbalance_pct": 7.512}
{"file": "2Nm_Normal", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 256081, "Log/cDAQ9185-1F486B5Mod2/ai3": 256081}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0.0}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.3509, "Log/cDAQ9185-1F486B5Mod2/ai2": 2.3393, "Log/cDAQ9185-1F486B5Mod2/ai3": 1.834}, "top_peaks_first": [[48.5002, 1.0], [24.3001, 0.021], [72.7003, 0.02], [242.501, 0.011], [145.501, 0.009], [5.40002, 0.008]], "f0_hz": 48.497, "amp": {"Log/cDAQ9185-1F486B5Mod2/ai0": 3.3105, "Log/cDAQ9185-1F486B5Mod2/ai2": 3.2947, "Log/cDAQ9185-1F486B5Mod2/ai3": 2.5817}, "angle_deg_rel_first": {"Log/cDAQ9185-1F486B5Mod2/ai0": -0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 119.4, "Log/cDAQ9185-1F486B5Mod2/ai3": -119.5}, "seq_ratio_neg_over_pos": 13.3202, "sequence": "acb", "unbalance_pct": 7.507}
{"file": "4Nm_BPFI_30", "fs_hz": 25608.195, "n_read": {"Log/cDAQ9185-1F486B5Mod2/ai0": 256081, "Log/cDAQ9185-1F486B5Mod2/ai2": 256081, "Log/cDAQ9185-1F486B5Mod2/ai3": 256081}, "nan_frac": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai3": 0.0}, "rms": {"Log/cDAQ9185-1F486B5Mod2/ai0": 2.7477, "Log/cDAQ9185-1F486B5Mod2/ai2": 2.7368, "Log/cDAQ9185-1F486B5Mod2/ai3": 2.1443}, "top_peaks_first": [[48.8002, 1.0], [24.6001, 0.019], [73.0003, 0.017], [244.001, 0.014], [311.301, 0.014], [629.602, 0.012]], "f0_hz": 48.797, "amp": {"Log/cDAQ9185-1F486B5Mod2/ai0": 3.8673, "Log/cDAQ9185-1F486B5Mod2/ai2": 3.8533, "Log/cDAQ9185-1F486B5Mod2/ai3": 3.0165}, "angle_deg_rel_first": {"Log/cDAQ9185-1F486B5Mod2/ai0": 0.0, "Log/cDAQ9185-1F486B5Mod2/ai2": 119.2, "Log/cDAQ9185-1F486B5Mod2/ai3": -119.6}, "seq_ratio_neg_over_pos": 13.4274, "sequence": "acb", "unbalance_pct": 7.447}
```
</details>

### Uyarılar (denetimden)

- Akım temel frekansı ~48.548 Hz: Kore şebekesi 60 Hz → motor muhtemelen VFD ile sürülüyor. README'deki 3010 rpm (fr=50.17 Hz) 2 kutuplu motor için bu beslemeyle tutarsız; Description_v1.pdf ile doğrulanmalı.
- Bazı dosyalarda akım kanalları NaN içeriyor (bkz. physics_checks.nan_frac).
- Gerilim kanalı yok (yalnız 3 faz akım + 2 termokupl).

### Yorum

- **Rol:** Kova 4 (iç/dış bilezik, eksen kaçıklığı, dengesizlik) — asenkron motor akımında; 0/2/4 N·m yük kaymasıyla CORAL deneyi.
- **Karar:** KULLANILACAK. Akımdaki f ± ~24,3 Hz yan bantları motor dönme frekansını (~1455 rpm, 4 kutup) gösteriyor; README'deki 3010 rpm muhtemelen aktarma sonrası test mili. BPFO dosyalarında iki akım kanalı eksik → dış bilezik sınıfı yalnız tek faz akımla kullanılır. Bir fazın genliği sürekli ~%22 düşük → kanal kazanç farkı (kalibrasyon katmanının gerekçesi).

## Inter-turn short-circuit in induction motor: flux and current signals (MIT)
<a id="mit_itsc"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://www.kaggle.com/datasets/rebecacunha/mit-short-circuit-flux-and-current-signals
- **Erişim:** Kaggle
- **Lisans:** Kaggle'da lisans alanı boş — belirsiz
- **Atıf:** Kaggle kullanıcısı rebecacunha (2021); ilişkili yayın Kaggle sayfasında belirtilmemiş
- **Motor:** Asenkron (başlıktan; 'MIT' = Motor de Indução Trifásico olabilir — doğrulanmadı)
- **Biçim / dosya / boyut:** Tektronix MSO4034B osiloskop CSV (4 kanal) / 2617 / 8 674.0 MB
- **Denetim süresi:** 4.7 s

### Kanallar

```json
{
 "CH1": {
  "fs_hz": 10000.0,
  "unit": "V",
  "n_samples": 100000
 },
 "CH2": {
  "fs_hz": 10000.0,
  "unit": "V",
  "n_samples": 100000
 },
 "CH3": {
  "fs_hz": 10000.0,
  "unit": "V",
  "n_samples": 100000
 },
 "CH4": {
  "fs_hz": 10000.0,
  "unit": "V",
  "n_samples": 100000
 }
}
```

**filename_fields:**
```json
{
 "pattern": "<A>_c<sayaç>c<B>c<C>.csv",
 "A_values": [
  "0",
  "1",
  "2",
  "3",
  "4",
  "5",
  "6"
 ],
 "B_values": [
  "30",
  "35",
  "40",
  "45",
  "50",
  "55",
  "60"
 ],
 "C_values": [
  "000",
  "050",
  "100"
 ],
 "counts": {
  "A=0,B=30,C=000": 16,
  "A=0,B=30,C=050": 16,
  "A=0,B=30,C=100": 18,
  "A=0,B=35,C=000": 15,
  "A=0,B=35,C=050": 16,
  "A=0,B=35,C=100": 17,
  "A=0,B=40,C=000": 17,
  "A=0,B=40,C=050": 16,
  "A=0,B=40,C=100": 22,
  "A=0,B=45,C=000": 16,
  "A=0,B=45,C=050": 17,
  "A=0,B=45,C=100": 17,
  "A=0,B=50,C=000": 17,
  "A=0,B=50,C=050": 17,
  "A=0,B=50,C=100": 17,
  "A=0,B=55,C=000": 17,
  "A=0,B=55,C=050": 16,
  "A=0,B=55,C=100": 18,
  "A=0,B=60,C=000": 17,
  "A=0,B=60,C=050": 15,
  "A=0,B=60,C=100": 16,
  "A=1,B=30,C=000": 21,
  "A=1,B=30,C=050": 17,
  "A=1,B=30,C=100": 17,
  "A=1,B=35,C=000": 16,
  "A=1,B=35,C=050": 19,
  "A=1,B=35,C=100": 18,
  "A=1,B=40,C=000": 23,
  "A=1,B=40,C=050": 17,
  "A=1,B=40,C=100": 17,
  "A=1,B=45,C=000": 16,
  "A=1,B=45,C=050": 16,
  "A=1,B=45,C=100": 17,
  "A=1,B=50,C=000": 16,
  "A=1,B=50,C=050": 17,
  "A=1,B=50,C=100": 16,
  "A=1,B=55,C=000": 19,
  "A=1,B=55,C=050": 16,
  "A=1,B=55,C=100": 31,
  "A=1,B=60,C=000": 20,
  "A=1,B=60,C=050": 17,
  "A=1,B=60,C=100": 16,
  "A=2,B=30,C=000": 17,
  "A=2,B=30,C=050": 19,
  "A=2,B=30,C=100": 17,
  "A=2,B=35,C=000": 17,
  "A=2,B=35,C=050": 28,
  "A=2,B=35,C=100": 19,
  "A=2,B=40,C=000": 20,
  "A=2,B=40,C=050": 19,
  "A=2,B=40,C=100": 16,
  "A=2,B=45,C=000": 18,
  "A=2,B=45
```

### Etiketler ve kova eşlemesi

_(etiket tablosu yok — bkz. dosya adı alanları)_

<details><summary>Fiziksel sağlama ölçümleri (ilk 3 örnek)</summary>

```json
{"file": "0_c2264c30c100.csv", "fs_hz": 10000.0, "n_samples": 100000, "per_channel": {"CH1": {"f0_hz": 90.0, "top_peaks": [[90.0, 1.0], [30.0, 0.427], [270.0, 0.214], [564.3, 0.209]]}, "CH2": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.027], [90.0, 0.02], [210.0, 0.014]]}, "CH3": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [90.0, 0.018], [150.0, 0.018], [210.0, 0.016]]}, "CH4": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.038], [210.0, 0.017], [16.5, 0.011]]}}, "dc": {"CH1": 1.6249, "CH2": 1.688, "CH3": 1.6823, "CH4": 1.6755}, "most_3phase_like_trio": {"channels": ["CH2", "CH3", "CH4"], "f0_hz": 30.0, "polarity": [1, -1, -1], "score_angle_plus_amp_cv": 0.0242, "angles_deg_after_polarity": {"CH2": -0.0, "CH3": -121.9, "CH4": 120.3}}}
{"file": "1_c0000c30c100.csv", "fs_hz": 10000.0, "n_samples": 100000, "per_channel": {"CH1": {"f0_hz": 90.0, "top_peaks": [[90.0, 1.0], [30.0, 0.319], [79.6, 0.235], [270.0, 0.186]]}, "CH2": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.036], [210.0, 0.017], [90.0, 0.015]]}, "CH3": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.023], [90.0, 0.016], [210.0, 0.014]]}, "CH4": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.024], [210.0, 0.014], [90.0, 0.014]]}}, "dc": {"CH1": 1.6188, "CH2": 1.6699, "CH3": 1.6638, "CH4": 1.6579}, "most_3phase_like_trio": {"channels": ["CH2", "CH3", "CH4"], "f0_hz": 30.0, "polarity": [1, 1, 1], "score_angle_plus_amp_cv": 0.01, "angles_deg_after_polarity": {"CH2": -0.0, "CH3": -121.0, "CH4": 120.1}}}
{"file": "1_c0001c30c100.csv", "fs_hz": 10000.0, "n_samples": 100000, "per_channel": {"CH1": {"f0_hz": 90.0, "top_peaks": [[90.0, 1.0], [30.0, 0.308], [79.6, 0.217], [270.0, 0.188]]}, "CH2": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.034], [210.0, 0.016], [89.9, 0.014]]}, "CH3": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.029], [89.9, 0.015], [210.0, 0.013]]}, "CH4": {"f0_hz": 30.0, "top_peaks": [[30.0, 1.0], [150.0, 0.019], [210.0, 0.016], [90.0, 0.016]]}}, "dc": {"CH1": 1.6196, "CH2": 1.6687, "CH3": 1.6624, "CH4": 1.6557}, "most_3phase_like_trio": {"channels": ["CH2", "CH3", "CH4"], "f0_hz": 30.0, "polarity": [1, 1, 1], "score_angle_plus_amp_cv": 0.0098, "angles_deg_after_polarity": {"CH2": -0.0, "CH3": -120.9, "CH4": 120.1}}}
```
</details>

### Uyarılar (denetimden)

- Dosya adı alanlarının anlamı (A: kısa devre seviyesi?, B: besleme frekansı?, C: yük %?) belgelenmemiş — kestirim, yayınla doğrulanmalı.
- CH1–CH4 hangi sensör (akım / akı) belgelenmemiş; 'most_3phase_like_trio' ve polarite faz açısı/genlik dengesinden yapılan KESTİRİMDİR, yayınla doğrulanmalı.

### Yorum

- **Rol:** Kova 3 (sargı kısa devresi), VFD beslemesi 30–60 Hz — temel frekans izlemenin sınanması.
- **Karar:** KANIT OLARAK KULLANILMAZ (M3 bulgusu). Dosya adı alanı B = besleme frekansı (ölçülen f0 ile doğrulandı); C muhtemelen yük. M0'da 'A = kısa devre şiddeti 0–6' diye yaptığım kestirim YANLIŞ çıktı: I₂/I₁ A ile tekdüze artmıyor (A=1 ve A=4'te sağlamdan düşük); A büyük olasılıkla (kısa devre fazı × seviye) kodu. Ayrıca sağlam kayıtların tümü ayrı ve son oturumda (kayıt sayacı 2264–2616) → oturum karışıklığı. CH1 akı sensörü gibi, CH2–CH4 polarite düzeltmesiyle dengeli 3 faz akım.

## Motor Current for Broken Rotor Bar Detection (Wang Tianyi)
<a id="wang_brb"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://zenodo.org/records/14744209
- **Erişim:** Zenodo doğrudan indirme
- **Lisans:** CC BY 4.0
- **Atıf:** Wang Tianyi, 'Motor Current for Broken Rotor Bar Detection', Zenodo, doi:10.5281/zenodo.14744209
- **Motor:** Belgelenmemiş (kırık rotor çubuğu → asenkron motor olduğu çıkarımı)
- **Biçim / dosya / boyut:** CSV (zip içinde) / 20 / 322.0 MB (açık: 1 215.9 MB)
- **Denetim süresi:** 290.1 s

### Kanallar

```json
[
 "Ia",
 "Ib",
 "Ic",
 "Va",
 "Vb",
 "Vc"
]
```

**fs_estimate:**
```json
{
 "fs_if_60Hz_median": 50004.1,
 "fs_if_50Hz_median": 41670.05,
 "n_rows": 1001000,
 "yorum": "60 Hz hipotezi her dosyada ~50 kHz (yuvarlak) veriyor; 1 001 000 satır = 20,02 s. KESTİRİM: fs = 50 kHz, şebeke 60 Hz."
}
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| Normal | Sağlam | {"broken_bars": 0, "dosya": 4} |
| r1b | 3 Motor İçi | {"broken_bars": 1, "dosya": 4} |
| r2b | 3 Motor İçi | {"broken_bars": 2, "dosya": 4} |
| r3b | 3 Motor İçi | {"broken_bars": 3, "dosya": 4} |
| r4b | 3 Motor İçi | {"broken_bars": 4, "dosya": 4} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 6 örnek)</summary>

```json
{"file": "motor current data/Normal/torque10_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 9.76, "f0_cycles_per_sample": 0.00119985, "fs_if_50Hz": 41672.0, "fs_if_60Hz": 50006.4, "dc_offset": {"Ia": 0.0031, "Ib": 0.0023, "Ic": 0.0003, "Va": 0.001, "Vb": 0.0221, "Vc": -0.0103}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 1.5199, "Ib": 1.5227, "Ic": 1.6035}, "angle_deg_rel_first": {"Ia": -0.0, "Ib": 123.2, "Ic": -114.3}, "seq_ratio_neg_over_pos": 39.4591, "sequence": "acb", "unbalance_pct": 2.534}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 179.0, "Vb": 178.41, "Vc": 177.29}, "angle_deg_rel_first": {"Va": 0.0, "Vb": -120.2, "Vc": 119.9}, "seq_ratio_neg_over_pos": 0.004, "sequence": "abc", "unbalance_pct": 0.401}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.108], [0.006, 0.043], [0.0083996, 0.038], [0.00179421, 0.023], [0.000605395, 0.021]], "current_rms": {"Ia": 1.0831, "Ib": 1.0863, "Ic": 1.1394}, "voltage_rms": {"Va": 126.6311, "Vb": 126.2227, "Vc": 125.4233}, "pf_as_labelled": 0.013, "seq_match_V_I": false}
{"file": "motor current data/Normal/torque20_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 8.69, "f0_cycles_per_sample": 0.00119991, "fs_if_50Hz": 41669.6, "fs_if_60Hz": 50003.6, "dc_offset": {"Ia": 0.0019, "Ib": 0.0023, "Ic": 0.0018, "Va": -0.0057, "Vb": 0.008, "Vc": -0.0037}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 1.7123, "Ib": 1.708, "Ic": 1.8121}, "angle_deg_rel_first": {"Ia": -0.0, "Ib": 121.2, "Ic": -116.9}, "seq_ratio_neg_over_pos": 50.7011, "sequence": "acb", "unbalance_pct": 1.972}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 179.0, "Vb": 178.33, "Vc": 177.76}, "angle_deg_rel_first": {"Va": 0.0, "Vb": -120.1, "Vc": 120.0}, "seq_ratio_neg_over_pos": 0.0024, "sequence": "abc", "unbalance_pct": 0.243}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.091], [0.0083996, 0.046], [0.006, 0.039], [0.00237962, 0.016], [0.0131988, 0.014]], "current_rms": {"Ia": 1.2182, "Ib": 1.2154, "Ic": 1.285}, "voltage_rms": {"Va": 126.6097, "Vb": 126.1623, "Vc": 125.7333}, "pf_as_labelled": 0.015, "seq_match_V_I": false}
{"file": "motor current data/Normal/torque30_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 7.5, "f0_cycles_per_sample": 0.00119998, "fs_if_50Hz": 41667.4, "fs_if_60Hz": 50000.9, "dc_offset": {"Ia": 0.0032, "Ib": 0.0019, "Ic": 0.0007, "Va": 0.0074, "Vb": 0.0033, "Vc": 0.0084}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 1.9583, "Ib": 1.9668, "Ic": 2.0544}, "angle_deg_rel_first": {"Ia": -0.0, "Ib": 120.9, "Ic": -117.8}, "seq_ratio_neg_over_pos": 62.7011, "sequence": "acb", "unbalance_pct": 1.595}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 177.63, "Vb": 177.07, "Vc": 176.41}, "angle_deg_rel_first": {"Va": 0.0, "Vb": -120.1, "Vc": 120.0}, "seq_ratio_neg_over_pos": 0.0024, "sequence": "abc", "unbalance_pct": 0.241}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.065], [0.0083996, 0.041], [0.006, 0.033], [0.00236763, 0.021], [0.000615385, 0.012]], "current_rms": {"Ia": 1.39, "Ib": 1.397, "Ic": 1.4561}, "voltage_rms": {"Va": 125.6255, "Vb": 125.2598, "Vc": 124.7694}, "pf_as_labelled": 0.011, "seq_match_V_I": false}
{"file": "motor current data/Normal/torque40_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 6.21, "f0_cycles_per_sample": 0.0012001, "fs_if_50Hz": 41663.2, "fs_if_60Hz": 49995.8, "dc_offset": {"Ia": 0.0035, "Ib": 0.0027, "Ic": -0.0004, "Va": 0.0409, "Vb": -0.0084, "Vc": -0.0154}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 2.3214, "Ib": 2.334, "Ic": 2.3834}, "angle_deg_rel_first": {"Ia": 0.0, "Ib": 121.4, "Ic": -118.3}, "seq_ratio_neg_over_pos": 130.1722, "sequence": "acb", "unbalance_pct": 0.768}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 175.47, "Vb": 175.31, "Vc": 174.36}, "angle_deg_rel_first": {"Va": -0.0, "Vb": -120.1, "Vc": 119.9}, "seq_ratio_neg_over_pos": 0.0024, "sequence": "abc", "unbalance_pct": 0.238}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.048], [0.0084016, 0.032], [0.006, 0.029], [0.00235365, 0.017], [0.000623377, 0.016]], "current_rms": {"Ia": 1.6463, "Ib": 1.6563, "Ic": 1.69}, "voltage_rms": {"Va": 124.1343, "Vb": 124.0138, "Vc": 123.3608}, "pf_as_labelled": -0.0, "seq_match_V_I": false}
{"file": "motor current data/r1b/torque10_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 9.5, "f0_cycles_per_sample": 0.00120035, "fs_if_50Hz": 41654.4, "fs_if_60Hz": 49985.3, "dc_offset": {"Ia": 0.0023, "Ib": 0.0018, "Ic": 0.002, "Va": -0.0225, "Vb": 0.0386, "Vc": -0.0124}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 1.5767, "Ib": 1.5722, "Ic": 1.681}, "angle_deg_rel_first": {"Ia": 0.0, "Ib": 121.4, "Ic": -115.2}, "seq_ratio_neg_over_pos": 35.7388, "sequence": "acb", "unbalance_pct": 2.798}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 179.64, "Vb": 180.37, "Vc": 178.84}, "angle_deg_rel_first": {"Va": 0.0, "Vb": 120.1, "Vc": -119.8}, "seq_ratio_neg_over_pos": 299.6327, "sequence": "acb", "unbalance_pct": 0.334}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.106], [0.000605395, 0.043], [0.006002, 0.042], [0.0017962, 0.035], [0.0084036, 0.03]], "current_rms": {"Ia": 1.1256, "Ib": 1.1231, "Ic": 1.1967}, "voltage_rms": {"Va": 127.0753, "Vb": 127.6139, "Vc": 126.5045}, "pf_as_labelled": 0.764, "seq_match_V_I": true}
{"file": "motor current data/r1b/torque20_0.csv", "n_rows": 1001000, "steady_rows": 500500, "startup_peak_over_steady_rms": 8.64, "f0_cycles_per_sample": 0.00119992, "fs_if_50Hz": 41669.5, "fs_if_60Hz": 50003.5, "dc_offset": {"Ia": 0.0028, "Ib": 0.0008, "Ic": 0.0021, "Va": 0.0043, "Vb": -0.0051, "Vc": 0.0015}, "nan_count": 0, "current_3ph": {"f0_hz": 0.001, "amp": {"Ia": 1.7663, "Ib": 1.7489, "Ic": 1.8233}, "angle_deg_rel_first": {"Ia": 0.0, "Ib": 122.3, "Ic": -117.1}, "seq_ratio_neg_over_pos": 131.3383, "sequence": "acb", "unbalance_pct": 0.761}, "voltage_3ph": {"f0_hz": 0.001, "amp": {"Va": 178.76, "Vb": 178.96, "Vc": 177.89}, "angle_deg_rel_first": {"Va": 0.0, "Vb": 120.1, "Vc": -120.0}, "seq_ratio_neg_over_pos": 480.4279, "sequence": "acb", "unbalance_pct": 0.208}, "top_peaks_Ia_cyc_per_sample": [[0.0012008, 1.0], [0.0036004, 0.095], [0.006, 0.044], [0.0083996, 0.044], [0.000611389, 0.029], [0.00179021, 0.024]], "current_rms": {"Ia": 1.2588, "Ib": 1.2482, "Ic": 1.296}, "voltage_rms": {"Va": 126.5921, "Vb": 126.7072, "Vc": 125.9426}, "pf_as_labelled": 0.891, "seq_match_V_I": true}
```
</details>

### Uyarılar (denetimden)

- 4 dosyada gerilim ve akım faz sırası farklı (ör. motor current data/Normal/torque10_0.csv): gerilim kanal ataması tutarsız; güç/tork hesabından önce düzeltilmeli. Etiketli haliyle güç faktörü: pf_as_labelled.
- Örnekleme hızı ve şebeke frekansı belgelenmemiş: yalnız oranları (devir/örnek) ölçülebilir; fs_if_50Hz / fs_if_60Hz iki hipotezdir.
- Akım/gerilim birimleri ve sensör kazançları belgelenmemiş (gerilim ~2.4 V DC ofset → ADC çıkışı olabilir).
- 'torque10..40' yük seviyesi birimi belgelenmemiş.
- Kayıtta açıklama/yayın yok; motor gücü, kutup sayısı, çubuk sayısı bilinmiyor.

### Yorum

- **Rol:** Kova 3 (0–4 kırık çubuk × 4 yük) — tek 3I+3V set: Tam Mod, VUF ve sanal tork.
- **Karar:** KULLANILACAK, iki düzeltmeyle: (1) fs = 50 kHz / şebeke 60 Hz KESTİRİMİ (60 Hz hipotezi her dosyada ~50 004 Hz veriyor); (2) 'Normal' klasöründe gerilim kanal sırası arıza klasörlerinden farklı (güç faktörü ~0) → yükleyicide permütasyon düzeltmesi zorunlu, yoksa model kablolama farkını 'arıza' diye öğrenir (sızıntı). M1'de ilk algoritmanın r3b/r4b torque10 dosyalarında döngüsel permütasyonlar arasında rastgele seçip cosφ ≈ 0,15 bulduğu görüldü (döngüsel permütasyonların açı yayılımı aynıdır); Q > 0 + P > 0 kısıtlı algoritmayla yeniden işlendi. Kalkış geçici rejimi kayıtların ilk yarısında; kararlı rejim son %50'den alınır. USP/IEEE DataPort setiyle aynı kaynaktan olabilir (kestirim).

## LIMAN-C: Three-Phase Induction-Motor Current Measurements under Multiple Fault and Load Conditions
<a id="liman_c"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://data.mendeley.com/datasets/kccmrf3864/1
- **Erişim:** Mendeley doğrudan indirme
- **Lisans:** CC BY 4.0
- **Atıf:** A. Khizhik, S. Ali, A. Ryzhikov, D. Derkach (HSE University), LIMAN LLC verisi, Mendeley Data v1, doi:10.17632/kccmrf3864.1
- **Motor:** 3 faz asenkron (4 ayrı fiziksel motor grubu)
- **Biçim / dosya / boyut:** CSV (kanal başına bir dosya, zip içinde) / 1440 / 255.0 MB
- **Denetim süresi:** 22.1 s

### Kanallar

```json
{
 "A": "src1",
 "B": "src3 (+1 örnek kaydırma)",
 "C": "src2",
 "fs_hz": 4096.0,
 "unit": "belgelenmemiş"
}
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| bearing defect | 4 Mekanik | {"n_recordings": 139} |
| inter-turn short circuits | 3 Motor İçi | {"n_recordings": 77} |
| normal | Sağlam | {"n_recordings": 128} |
| rotor bar defect | 3 Motor İçi | {"n_recordings": 136} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 6 örnek)</summary>

```json
{"state": "bearing defect", "load": 40, "recording": "LIMAN-C:experiment_1:1727863302", "fs_hz_from_time": 4096.0, "f0_hz": 49.791, "amp": {"A(src1)": 3.6745, "B(src3+1)": 3.5326, "C(src2)": 3.6701}, "angle_deg_rel_first": {"A(src1)": 0.0, "B(src3+1)": -119.2, "C(src2)": 122.8}, "seq_ratio_neg_over_pos": 0.0273, "sequence": "abc", "unbalance_pct": 2.727, "rms": {"A(src1)": 2.5997, "B(src3+1)": 2.4998, "C(src2)": 2.598}, "top_peaks_A": [[49.753, 1.0], [50.2531, 0.03], [29.7518, 0.013], [348.521, 0.013], [43.0026, 0.013], [36.2522, 0.011]], "nan_count": 0}
{"state": "bearing defect", "load": 80, "recording": "LIMAN-C:experiment_1:1727864522", "fs_hz_from_time": 4096.0, "f0_hz": 49.813, "amp": {"A(src1)": 3.6464, "B(src3+1)": 3.5646, "C(src2)": 3.6277}, "angle_deg_rel_first": {"A(src1)": 0.0, "B(src3+1)": -119.8, "C(src2)": 121.7}, "seq_ratio_neg_over_pos": 0.016, "sequence": "abc", "unbalance_pct": 1.602, "rms": {"A(src1)": 2.5805, "B(src3+1)": 2.5206, "C(src2)": 2.5675}, "top_peaks_A": [[49.753, 1.0], [50.2531, 0.056], [43.0026, 0.011], [149.509, 0.01], [29.7518, 0.009], [56.5034, 0.008]], "nan_count": 0}
{"state": "inter-turn short circuits", "load": 60, "recording": "LIMAN-C:experiment_1:1727936397", "fs_hz_from_time": 4096.0, "f0_hz": 49.836, "amp": {"A(src1)": 3.7577, "B(src3+1)": 3.6475, "C(src2)": 3.6739}, "angle_deg_rel_first": {"A(src1)": -0.0, "B(src3+1)": -120.9, "C(src2)": 121.5}, "seq_ratio_neg_over_pos": 0.0212, "sequence": "abc", "unbalance_pct": 2.117, "rms": {"A(src1)": 2.6588, "B(src3+1)": 2.583, "C(src2)": 2.5991}, "top_peaks_A": [[49.753, 1.0], [50.2531, 0.091], [249.265, 0.014], [149.509, 0.013], [29.5018, 0.01], [25.0015, 0.01]], "nan_count": 0}
{"state": "inter-turn short circuits", "load": 100, "recording": "LIMAN-C:experiment_1:1727937257", "fs_hz_from_time": 4096.0, "f0_hz": 49.824, "amp": {"A(src1)": 3.7244, "B(src3+1)": 3.6315, "C(src2)": 3.7132}, "angle_deg_rel_first": {"A(src1)": 0.0, "B(src3+1)": -119.6, "C(src2)": 121.9}, "seq_ratio_neg_over_pos": 0.018, "sequence": "abc", "unbalance_pct": 1.802, "rms": {"A(src1)": 2.6381, "B(src3+1)": 2.5681, "C(src2)": 2.6261}, "top_peaks_A": [[49.753, 1.0], [50.2531, 0.071], [249.015, 0.017], [101.256, 0.01], [149.509, 0.01], [348.771, 0.009]], "nan_count": 0}
{"state": "normal", "load": 20, "recording": "LIMAN-C:experiment_1:1727788930", "fs_hz_from_time": 4096.0, "f0_hz": 49.807, "amp": {"A(src1)": 3.6491, "B(src3+1)": 3.5426, "C(src2)": 3.5945}, "angle_deg_rel_first": {"A(src1)": 0.0, "B(src3+1)": -120.2, "C(src2)": 121.8}, "seq_ratio_neg_over_pos": 0.0196, "sequence": "abc", "unbalance_pct": 1.963, "rms": {"A(src1)": 2.5831, "B(src3+1)": 2.5074, "C(src2)": 2.5455}, "top_peaks_A": [[49.7561, 1.0], [50.2561, 0.05], [49.256, 0.028], [249.03, 0.018], [149.518, 0.01], [43.0052, 0.009]], "nan_count": 1}
{"state": "normal", "load": 60, "recording": "LIMAN-C:experiment_1:1727790130", "fs_hz_from_time": 4096.0, "f0_hz": 49.821, "amp": {"A(src1)": 3.6312, "B(src3+1)": 3.5558, "C(src2)": 3.5631}, "angle_deg_rel_first": {"A(src1)": 0.0, "B(src3+1)": -120.7, "C(src2)": 121.1}, "seq_ratio_neg_over_pos": 0.0161, "sequence": "abc", "unbalance_pct": 1.614, "rms": {"A(src1)": 2.5673, "B(src3+1)": 2.5159, "C(src2)": 2.5212}, "top_peaks_A": [[49.753, 1.0], [50.2531, 0.067], [249.015, 0.016], [149.509, 0.011], [348.771, 0.009], [49.003, 0.008]], "nan_count": 1}
```
</details>

### Uyarılar (denetimden)

- Her durum farklı bir fiziksel motor grubundan: sağlam↔arızalı farkı motor farkıyla karışık (yayıncı açıkça uyarıyor). Değerlendirme motor-grubu dışı (OOD) olarak raporlanmalı.
- Akım değerinin birimi/kalibrasyonu belgelenmemiş.
- Sarım kısa devresi grubu yalnız %60/80/100 yükte.

### Yorum

- **Rol:** Kova 3 (çubuk, sargı) + Kova 4 (rulman), 6 yük dilimi, 1,5 kW 380 V 50 Hz motor.
- **Karar:** KULLANILACAK, 'motor grubu dışı (OOD)' olarak raporlanır: her durum ayrı fiziksel motordan. Kırık çubuk grubunda f(1−2s) yan bandı görünüyor (fiziksel tutarlılık). Akım birimi belgesiz → yalnız oran/dB öznitelikleri.

## Direct-on-line start-up currents of a 1 hp induction motor with one rotor bar drilled in 1 mm steps
<a id="garcia_perez_drilled_bar"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://zenodo.org/records/24042759
- **Erişim:** Zenodo doğrudan indirme
- **Lisans:** CC BY 4.0
- **Atıf:** A. Garcia-Perez, J. J. Rangel-Magdaleno, Zenodo 2026, doi:10.5281/zenodo.24042759; kampanya: Garcia-Perez vd., IEEE SDEMPED 2011, doi:10.1109/DEMPED.2011.6063694
- **Motor:** WEG 00136APE48T, 3 faz sincap kafesli asenkron, 1 hp, 220 V, 60 Hz, 2 kutup, 28 çubuk
- **Biçim / dosya / boyut:** .mat (MATLAB 5, zip içinde) / 1650 / 143.3 MB
- **Denetim süresi:** 271.3 s

### Kanallar

```json
{
 "I": {
  "fs_hz": 3200.0,
  "unit": "V (Fluke i200s, 100 mV/A → A = V/0.1)",
  "phases": 1
 }
}
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| 0 mm | Sağlam | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 1 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 2 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 3 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 4 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 5 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 6 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 7 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 8 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 9 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |
| 10 mm | 3 Motor İçi | {"n_records": 150, "loads": ["0", "50", "75"]} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 6 örnek)</summary>

```json
{"file": "drilled_bar_startups/Arranque - 0 % de carga Buen estado/corriente/I1.mat", "n_samples": 16000, "duration_s": 5.0, "f0_last_1s_hz": 60.01, "rms_last_1s_A": 1.182, "peak_startup_A": 23.64}
{"file": "drilled_bar_startups/Arranque - 0% de carga 5 mm/corriente/I26.mat", "n_samples": 16000, "duration_s": 5.0, "f0_last_1s_hz": 60.0, "rms_last_1s_A": 1.213, "peak_startup_A": 23.8}
{"file": "drilled_bar_startups/Arranque - 50 % de carga Buen estado/current/I1.mat", "n_samples": 31999, "duration_s": 10.0, "f0_last_1s_hz": 59.97, "rms_last_1s_A": 2.265, "peak_startup_A": 44.3}
{"file": "drilled_bar_startups/Arranque - 50% de carga 5 mm/corriente/I26.mat", "n_samples": 16000, "duration_s": 5.0, "f0_last_1s_hz": 59.97, "rms_last_1s_A": 1.924, "peak_startup_A": 21.89}
{"file": "drilled_bar_startups/Arranque - 75 % de carga Buen estado/corriente/I1.mat", "n_samples": 31999, "duration_s": 10.0, "f0_last_1s_hz": 60.01, "rms_last_1s_A": 2.89, "peak_startup_A": 23.9}
{"file": "drilled_bar_startups/Arranque - 75% de carga 5 mm/corriente/I26.mat", "n_samples": 16000, "duration_s": 5.0, "f0_last_1s_hz": 60.03, "rms_last_1s_A": 2.505, "peak_startup_A": 20.0}
```
</details>

### Uyarılar (denetimden)

- Tek faz akım, yalnız kalkış (run-up) geçici rejimi; sürekli rejim MCSA'sı için kısa kuyruk var.
- README: 24 kayıtta geç kontaktör kapanması, iki seride kayıp blok, seri içi yük kayması, sağlam/1 mm/2 mm durumları arasında oturum karışıklığı; pens 40 Hz altı için belirtilmemiş.

### Yorum

- **Rol:** Kova 3 şiddet kademesi (0→10 mm delinmiş çubuk) — öznitelik monotonluğu testi.
- **Karar:** KULLANILACAK. Tek faz, kalkış rejimi; kararlı kuyruk kısa. README'deki kalite bayrakları (usable_until_sample vb.) yükleyicide uygulanır. Sağlam/1 mm/2 mm arasındaki oturum karışıklığı raporda belirtilir.

## Experimental Multi-Channel Electrical and Torque Dataset for Operational Regime Classification in Sucker-Rod Pumping Drives
<a id="srp_pump_drive"></a>

- **Etiket:** [GERÇEK AÇIK VERİ SETİ]
- **Kaynak:** https://zenodo.org/records/24649926
- **Erişim:** Zenodo doğrudan indirme (yalnız ham .rar)
- **Lisans:** CC BY 4.0
- **Atıf:** Zenodo 24649926 (2026-11-29); kayıttaki ilişkili makale
- **Motor:** Şebekeye bağlı asenkron makine (3 çift kutup) + ABB ACS800 DTC ile yük emülasyonu yapan ikinci makine
- **Biçim / dosya / boyut:** ['.csv'] / 900 / 298.9 MB (açık: 799.8 MB)
- **Denetim süresi:** 98.4 s

### Kanallar

```json
[
 "t_index",
 "CSF_Torque_ref",
 "CSF_torque_feedback",
 "Ia_GCIM",
 "Ib_GCIM",
 "Loading torque profile [x360 for scalling]",
 "Theta_GCIM 360[deg]",
 "Theta_Loading_Unit 360[deg]",
 "V12_GCIM",
 "V23_GCIM"
]
```

**fs_hz_from_header:**
```json
"SamplingPeriod 0.0001 s × Downsampling 10 → 1000 Hz (dosya başlığı)"
```

### Etiketler ve kova eşlemesi

| Etiket | Kova | Sayı / ayrıntı |
|---|---|---|
| A - Full Load production | Sağlam | {"train": 80, "validation": 20} |
| B - High performance | Sağlam | {"train": 80, "validation": 20} |
| C - Insufficient liquid supply | 2 Proses/Yük | {"train": 80, "validation": 20} |
| D - Gas influence | 2 Proses/Yük | {"train": 80, "validation": 20} |
| E - Sudden general gas interference | 2 Proses/Yük | {"train": 80, "validation": 20} |
| F - Sudden severe gas interference air lock | 2 Proses/Yük | {"train": 80, "validation": 20} |
| G - Sudden large fluctuations of liquid sup | 2 Proses/Yük | {"train": 80, "validation": 20} |
| H - Foreign metter in the pump | 2 Proses/Yük | {"train": 80, "validation": 20} |
| I - Plunger pull out from the work berrel | 2 Proses/Yük | {"train": 80, "validation": 20} |

<details><summary>Fiziksel sağlama ölçümleri (ilk 3 örnek)</summary>

```json
{"file": "Train dataset - brut/A - Full Load production/full_load_production001169.csv", "n_rows": 9001, "f0_Ia_hz": 50.01, "f0_V12_hz": 50.01, "rms": {"Ia_GCIM": 18.226, "Ib_GCIM": 19.752, "V12_GCIM": 405.344, "V23_GCIM": 409.199}, "torque_feedback_mean": 39.823, "Ia_Ib_angle_deg": -117.0}
{"file": "Train dataset - brut/D - Gas influence/Gas_influence001382.csv", "n_rows": 9001, "f0_Ia_hz": 50.0, "f0_V12_hz": 50.01, "rms": {"Ia_GCIM": 16.533, "Ib_GCIM": 17.945, "V12_GCIM": 403.287, "V23_GCIM": 403.789}, "torque_feedback_mean": 20.214, "Ia_Ib_angle_deg": -120.3}
{"file": "Train dataset - brut/H - Foreign metter in the pump/Foreign_matter_in_the_pump001312.csv", "n_rows": 9001, "f0_Ia_hz": 49.99, "f0_V12_hz": 49.99, "rms": {"Ia_GCIM": 18.37, "Ib_GCIM": 19.235, "V12_GCIM": 402.305, "V23_GCIM": 404.047}, "torque_feedback_mean": 39.34, "Ia_Ib_angle_deg": -118.6}
```
</details>

### Uyarılar (denetimden)

- Pompa gerçek değil: pistonlu pompa yük profili, VFD sürücülü ikinci makineyle laboratuvarda emüle edilmiş.
- 1 kHz örnekleme: rulman/kavitasyon geniş bant içeriği için yetersiz; yük rejimi (Kova 2) için uygun.
- Santrifüj pompa değil; kavitasyon sınıfı yok (gaz girişimi ve yetersiz sıvı en yakın karşılıklar).

### Yorum

- **Rol:** Kova 2 (yük rejimleri: yetersiz sıvı, gaz, yabancı madde) — sanal torkun proses ayrımı.
- **Karar:** KULLANILACAK, 'emüle pompa' etiketiyle. Ia, Ib, V12, V23 (3 telli ölçüm) + tork referans/geri beslemesi; 1 kHz. Eğitim/doğrulama bölmesi yayıncıda kayıt düzeyinde.

## Elenen adaylar

| Set | Neden |
|---|---|
| CWRU rulman | Yalnız titreşim, motor akımı yok |
| Wrocław SCIM (Zenodo 8203070) | Yalnız termal görüntü; CC BY-NC-ND |
| BBIM2023 (Mendeley f5ksvkrp73) | Simülasyon, 2 kHz |
| KAIST PMSM stator (Mendeley rgn5brrgrn) | PMSM |
| Zenodo 18907022 | Yalnız makale PDF'i |
| Zenodo 17048028 | 1150 Hz, yalnız kalkış; Garcia-Perez daha iyi |
