"""[FİZİKSEL SİMÜLASYON] 3 faz sincap kafesli asenkron motor + arıza enjeksiyonu.

Model sınıfı (dürüst sınırlar):
  * Eşdeğer devre (T-devresi) tabanlı YARI-DURAĞAN fazör modeli. Kayma s(t), mekanik
    denklem J dω/dt = Te(s) − T_yük(ω, t) ile 2 kHz'de çözülür; her örnekte akım fazörü
    o anki kaymadaki empedanstan hesaplanır. Elektriksel geçici rejim (kalkış, ani
    gerilim çökmesi dinamikleri) modellenmez.
  * Simetrik bileşenler: pozitif sıra Z(s), negatif sıra Z(2−s), harmonikler kilitli
    rotor yaklaşığıyla h·f'de. Gerilim dengesizliğinin akımda ~(Z(s)/Z(2−s)) kat
    büyümesi bu sayede kendiliğinden ortaya çıkar.
  * Arıza imzaları literatürdeki karakteristik frekanslarda eklenir; genlikler
    şiddet parametresiyle ölçeklenen AMPİRİK değerlerdir (kodda işaretli).
    Kırık çubuk genliği için önceden kullanılan kapalı formül birincil kaynakla
    doğrulanamadığı için kaldırıldı; yerine açık bir AMPİRİK dB tablosu var.
  * DÜRÜSTLÜK NOTU (DECISIONS J4): İmzalar dedektörün aradığı frekanslara enjekte
    edildiği için simülatörle yapılan doğrulama DÖNGÜSELDİR. Simülatör sonuçları
    "boru hattı gösterimi"dir; başarım iddiası yalnız açık veriden gelir.

Kova eşlemesi (Statoris):
  1 Şebeke/Pano    : voltage_unbalance, harmonics, loose_contact
  2 Proses/Yük     : cavitation, clogging, dry_run
  3 Motor İçi      : broken_bar, interturn
  4 Mekanik        : bearing_outer, bearing_inner, misalignment, friction_creep
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import numpy as np

A = np.exp(2j * np.pi / 3)
FAULT_BUCKET = {
    "healthy": 0,
    "voltage_unbalance": 1, "harmonics": 1, "loose_contact": 1,
    "cavitation": 2, "clogging": 2, "dry_run": 2,
    "broken_bar": 3, "interturn": 3,
    "bearing_outer": 4, "bearing_inner": 4, "misalignment": 4, "friction_creep": 4,
}
LABEL_TAG = "[FİZİKSEL SİMÜLASYON]"
# AMPİRİK kırık çubuk alt yan bant seviyeleri (dB, temel bileşene göre), kırık çubuk sayısına göre
BRB_LSB_DB = {1: -45.0, 2: -39.0, 3: -35.0, 4: -32.0}


@dataclass
class MotorParams:
    """Tipik 7,5 kW, 400 V (yıldız), 50 Hz, 4 kutup pompa motoru — ders kitabı mertebesinde
    değerler (tek bir üreticinin katalog verisi DEĞİL)."""
    P_rated_w: float = 7500.0
    V_line_rms: float = 400.0
    f_hz: float = 50.0
    pole_pairs: int = 2
    Rs_20c: float = 0.72        # Ω, 20 °C
    Rr: float = 0.55            # Ω (statora indirgenmiş)
    Xls: float = 1.35           # Ω @ 50 Hz
    Xlr: float = 1.95           # Ω @ 50 Hz
    Xm: float = 42.0            # Ω @ 50 Hz
    Rfe: float = 900.0          # Ω, demir kaybı (paralel)
    J: float = 0.08             # kg·m² (motor + pompa çarkı)
    B_fric: float = 0.004       # N·m·s, viskoz sürtünme
    rotor_bars: int = 28
    # 6308 rulman yaklaşık geometrisi
    n_balls: int = 8
    ball_d_mm: float = 15.08
    pitch_d_mm: float = 65.0
    contact_deg: float = 0.0

    @property
    def w_sync(self) -> float:  # mekanik senkron hız rad/s
        return 2 * np.pi * self.f_hz / self.pole_pairs


def rs_at(p: MotorParams, temp_c: float) -> float:
    return p.Rs_20c * (1 + 0.00393 * (temp_c - 20.0))


def z_input(p: MotorParams, s, rs: float, h: float = 1.0):
    """h'inci harmonikte, kayma s'de faz başına giriş empedansı (vektörel)."""
    s = np.asarray(s, float)
    s = np.where(np.abs(s) < 1e-6, 1e-6, s)
    zm = 1.0 / (1.0 / p.Rfe + 1.0 / (1j * h * p.Xm))
    zr = p.Rr / s + 1j * h * p.Xlr
    return rs + 1j * h * p.Xls + zm * zr / (zm + zr)


def rotor_current_ratio(p: MotorParams, s, h: float = 1.0):
    """I_r / I_s (akım bölücü)."""
    s = np.asarray(s, float)
    s = np.where(np.abs(s) < 1e-6, 1e-6, s)
    zm = 1.0 / (1.0 / p.Rfe + 1.0 / (1j * h * p.Xm))
    zr = p.Rr / s + 1j * h * p.Xlr
    return zm / (zm + zr)


def torque_em(p: MotorParams, s, v_phase: float, rs: float):
    """Pozitif sıra elektromanyetik tork Te = 3 |Ir|² Rr/s / ω_senk."""
    s = np.asarray(s, float)
    i_s = v_phase / z_input(p, s, rs)
    i_r = i_s * rotor_current_ratio(p, s)
    s_ = np.where(np.abs(s) < 1e-6, 1e-6, s)
    return 3 * np.abs(i_r) ** 2 * p.Rr / s_ / p.w_sync


def bearing_freqs(p: MotorParams, fr: float) -> dict:
    r = p.ball_d_mm / p.pitch_d_mm * np.cos(np.radians(p.contact_deg))
    return {"BPFO": p.n_balls / 2 * fr * (1 - r), "BPFI": p.n_balls / 2 * fr * (1 + r),
            "FTF": fr / 2 * (1 - r), "BSF": p.pitch_d_mm / (2 * p.ball_d_mm) * fr * (1 - r * r)}


@dataclass
class Scenario:
    load_frac: float = 0.75           # nominal torka oranla pompa yükü (0.2–1.0)
    fault: str = "healthy"
    severity: float = 0.0             # 0 (yok) … 1 (kritik)
    fs: float = 16000.0
    duration_s: float = 2.0
    pwm: bool = False                 # VFD/PWM gürültüsü (taşıyıcı harmonikleri)
    pwm_carrier_hz: float = 4000.0
    supply_unbalance_pct: float = 0.3  # sağlıklı şebekede bile küçük doğal dengesizlik
    thd_background_pct: float = 1.5    # arka plan 5./7. harmonik
    ambient_c: float = 30.0
    noise_rel: float = 0.002           # ölçüm gürültüsü (tam ölçeğe oranla)
    ct_gain_err: tuple = (0.004, -0.003, 0.002)   # kalibrasyon sonrası artık CT kazanç hatası
    adc_bits: int = 24
    seed: int = 0
    # gerçekçilik (denetim #20): şebeke frekans sapması ve gerilim seviyesi
    f_offset_hz: float = 0.0           # ör. ±0,1 Hz şebeke; jeneratörde ±0,5–2 Hz
    v_level: float = 1.0               # anma gerilimine oran (ör. 0,95–1,05)
    supply_seed: int | None = None     # aynı baradaki motorlar aynı besleme tohumunu paylaşır (bara düğümü, A1)


def _phase_sig(t, f, mag, ang, seq):
    """seq=+1 pozitif, −1 negatif sıra; mag tepe değer."""
    out = []
    for k in range(3):
        shift = -seq * 2 * np.pi * k / 3
        out.append(mag * np.cos(2 * np.pi * f * t + ang + shift))
    return np.array(out)


def simulate(sc: Scenario, p: MotorParams | None = None) -> dict:
    """Bir pencere 3 faz akım/gerilim üretir. Dönüş: dict(i_abc, v_abc, fs, meta)."""
    p = p or MotorParams()
    rng = np.random.default_rng(sc.seed)
    fs, n = sc.fs, int(round(sc.fs * sc.duration_s))
    t = np.arange(n) / fs
    f = p.f_hz + sc.f_offset_hz
    sev = float(np.clip(sc.severity, 0, 1))
    fault = sc.fault
    V1 = p.V_line_rms / np.sqrt(3) * sc.v_level    # faz rms
    rng_sup = np.random.default_rng(sc.supply_seed) if sc.supply_seed is not None else rng
    temp = sc.ambient_c + 70 * sc.load_frac ** 2    # kararlı sargı sıcaklığı (yaklaşık)
    rs = rs_at(p, temp)
    T_rated = p.P_rated_w / (p.w_sync * (1 - 0.03))

    # ---------------- yük torku zaman serisi (2 kHz mekanik ızgara)
    fm = 2000.0
    nm = int(np.ceil(sc.duration_s * fm)) + 1
    tm = np.arange(nm) / fm
    load = np.full(nm, sc.load_frac)
    if fault == "cavitation":
        # AMPİRİK: kavitasyon → geniş bantlı tork dalgalanması + ortalama yükte düşüş
        w = rng.standard_normal(nm)
        b = np.exp(-2 * np.pi * 40 / fm)            # ~40 Hz alçak geçiren
        from scipy.signal import lfilter
        w = lfilter([1 - b], [1, -b], w) * np.sqrt(2 * fm / 40)
        load = load * (1 - 0.12 * sev) * (1 + 0.10 * sev * w)
    elif fault == "clogging":
        load = load * (1 - 0.45 * sev)              # santrifüj pompa / radyal fan: tıkanma debiyi, dolayısıyla gücü DÜŞÜRÜR
    elif fault == "dry_run":
        load = load * (1 - 0.75 * sev)              # kuru çalışma → yük düşer
    elif fault == "friction_creep":
        load = load + 0.20 * sev                    # mekanik sürtünme (yükten bağımsız ek tork)
    load = np.clip(load, 0.02, 1.6)

    # ---------------- mekanik çözüm: Te(s) tablosu + Euler
    s_tab = np.linspace(1e-4, 0.25, 4000)
    te_tab = torque_em(p, s_tab, V1, rs)
    w_sync = p.w_sync
    s = float(np.interp(load[0] * T_rated, te_tab, s_tab))
    wr = w_sync * (1 - s)
    s_traj = np.empty(nm)
    for k in range(nm):
        s_traj[k] = s
        TL = load[k] * T_rated * (wr / (w_sync * 0.97)) ** 2 + p.B_fric * wr
        Te = np.interp(s, s_tab, te_tab)
        wr += (Te - TL) / p.J / fm
        s = 1 - wr / w_sync
    s_t = np.interp(t, tm, s_traj)
    s_mean = float(s_traj.mean())
    fr = f * (1 - s_mean) / p.pole_pairs            # mekanik dönme frekansı (Hz)

    # ---------------- besleme gerilimi (simetrik bileşenler + harmonikler)
    vu = sc.supply_unbalance_pct / 100
    if fault == "voltage_unbalance":
        vu = 0.02 + 0.06 * sev                      # %2–8
    thd = sc.thd_background_pct / 100
    if fault == "harmonics":
        thd = 0.03 + 0.09 * sev                     # 5./7. harmonik toplamı %3–12
    ang2 = rng_sup.uniform(0, 2 * np.pi)
    sq2 = np.sqrt(2)
    v = _phase_sig(t, f, sq2 * V1, 0.0, +1) + _phase_sig(t, f, sq2 * V1 * vu, ang2, -1)
    v5, v7 = 0.8 * thd, 0.6 * thd
    v += _phase_sig(t, 5 * f, sq2 * V1 * v5, 0.3, -1) + _phase_sig(t, 7 * f, sq2 * V1 * v7, 1.1, +1)

    # ---------------- akım: pozitif sıra (kayma zamanla değişir → doğal AM/PM)
    I1 = V1 / z_input(p, s_t, rs)                  # karmaşık fazör (rms), her örnek
    theta = 2 * np.pi * f * t
    i = np.empty((3, n))
    for k in range(3):
        i[k] = np.real(sq2 * I1 * np.exp(1j * (theta - 2 * np.pi * k / 3)))
    # negatif sıra: Z(2−s)
    I2 = V1 * vu * np.exp(1j * ang2) / z_input(p, 2 - s_mean, rs)
    i += _phase_sig(t, f, sq2 * abs(I2), np.angle(I2), -1)
    # harmonikler (kilitli rotor yaklaşığı)
    for h, vh, seq, ph in ((5, v5, -1, 0.3), (7, v7, +1, 1.1)):
        Ih = V1 * vh / z_input(p, 1.0, rs, h=h)
        i += _phase_sig(t, h * f, sq2 * abs(Ih), ph + np.angle(Ih), seq)
    I1m = float(np.mean(np.abs(I1)))

    meta_extra = {}
    # ---------------- arıza imzaları
    if fault == "broken_bar" and sev > 0:
        nb = max(1, int(round(sev * 4)))            # 1–4 kırık çubuk
        # AMPİRİK: alt yan bant / temel (dB). Saha kural-başparmağı mertebesinde; birincil kaynakla doğrulanmadı.
        ratio = 10 ** (BRB_LSB_DB[nb] / 20)
        for kk, sgn, amp in ((1, -1, 1.0), (1, +1, 0.7), (2, -1, 0.25), (2, +1, 0.15)):
            fsb = f * (1 + sgn * 2 * kk * s_mean)
            i += _phase_sig(t, fsb, sq2 * I1m * ratio * amp, rng.uniform(0, 2 * np.pi), +1)
        meta_extra = {"broken_bars": nb, "sideband_ratio_db": round(20 * np.log10(ratio), 1),
                      "f_lsb_hz": round(f * (1 - 2 * s_mean), 3), "f_usb_hz": round(f * (1 + 2 * s_mean), 3)}
    if fault == "interturn" and sev > 0:
        # Sarım arası kısa devre → stator asimetrisi → dengeli gerilimde bile negatif sıra akım
        # + kısa devre halkasında ısınma. AMPİRİK genlik: I2/I1 ≈ %0.5 … %8
        k2 = 0.005 + 0.075 * sev
        i += _phase_sig(t, f, sq2 * I1m * k2, rng.uniform(0, 2 * np.pi), -1)
        i += _phase_sig(t, 3 * f, sq2 * I1m * 0.01 * sev, 0.0, +1)
        meta_extra = {"i2_over_i1_injected": round(k2, 4)}
    if fault in ("bearing_outer", "bearing_inner") and sev > 0:
        bf = bearing_freqs(p, fr)
        fc = bf["BPFO"] if fault == "bearing_outer" else bf["BPFI"]
        # AMPİRİK (Blödt vd. 2008): yük torku salınımı → f ± k·fc yan bantları, ~ −60…−35 dB
        lvl = 10 ** ((-62 + 27 * sev) / 20)
        for kk in (1, 2):
            for sgn in (-1, +1):
                i += _phase_sig(t, f + sgn * kk * fc, sq2 * I1m * lvl / kk, rng.uniform(0, 2 * np.pi), +1)
        if fault == "bearing_inner":                # iç bilezik: fr ile genlik modülasyonu da var
            i *= 1 + 0.3 * lvl * np.cos(2 * np.pi * fr * t)
        meta_extra = {"fault_freq_hz": round(fc, 2), "fr_hz": round(fr, 3), "sideband_db": round(-62 + 27 * sev, 1)}
    if fault == "misalignment" and sev > 0:
        lvl = 10 ** ((-55 + 25 * sev) / 20)         # AMPİRİK: f ± fr yan bantları (dinamik eksantriklik)
        for sgn in (-1, +1):
            i += _phase_sig(t, f + sgn * fr, sq2 * I1m * lvl, rng.uniform(0, 2 * np.pi), +1)
        meta_extra = {"fr_hz": round(fr, 3), "sideband_db": round(-55 + 25 * sev, 1)}
    v_meas = v.copy()
    if fault == "loose_contact" and sev > 0:
        # Ölçüm noktasının (pano) MOTOR TARAFINDA gevşek klemens: a fazına aralıklı seri direnç.
        # Pano gerilimi dengeli kalır; a fazı akımı aralıklı düşer ve gürültülü kıvılcım patlamaları olur.
        dR = 0.3 + 2.5 * sev
        state = np.zeros(n, bool)
        pos = 0
        while pos < n:                                # rastgele telgraf süreci
            on = int(rng.exponential(0.15 * fs) * (0.3 + sev))
            off = int(rng.exponential(0.4 * fs) * (1.3 - sev))
            pos += off
            state[pos:pos + on] = True
            pos += on
        # Nötrsüz motorda a fazına seri dR: V1 = (Z1+k)I1 + k·I2, V2 = k·I1 + (Z2+k)I2, k = dR/3 (I0 = 0).
        k, z1, z2, V2 = dR / 3, z_input(p, s_mean, rs), z_input(p, 2 - s_mean, rs), V1 * vu * np.exp(1j * ang2)
        a1, a2 = np.linalg.solve(np.array([[z1 + k, k], [k, z2 + k]]), np.array([V1, V2]))
        for d, seq in ((a1 - V1 / z1, +1), (a2 - V2 / z2, -1)):
            i += state * _phase_sig(t, f, sq2 * abs(d), np.angle(d), seq)
        i += rng.standard_normal(n) * state * 0.02 * sev * I1m * sq2 * np.array([[1], [-.5], [-.5]])
        meta_extra = {"dR_ohm": round(dR, 2), "fraction_time_bad": round(float(state.mean()), 3)}

    # ---------------- PWM / VFD gürültüsü
    if sc.pwm:
        for m in (1, 2):
            fcar = m * sc.pwm_carrier_hz
            if fcar < fs / 2:
                for sgn in (-2, +2):
                    i += _phase_sig(t, fcar + sgn * f, sq2 * I1m * 0.03 / m, rng.uniform(0, 6.28), +1)
                    v += _phase_sig(t, fcar + sgn * f, sq2 * V1 * 0.15 / m, rng.uniform(0, 6.28), +1)
        v_meas = v.copy() if fault != "loose_contact" else v_meas + (v - v_meas)

    # ---------------- ölçüm zinciri: CT kazanç hatası, gürültü, ADC nicemleme
    i_fs, v_fs = sq2 * I1m * 3.0, sq2 * V1 * 1.5   # tam ölçek
    for k in range(3):
        i[k] *= 1 + sc.ct_gain_err[k]
    i += rng.standard_normal(i.shape) * sc.noise_rel * i_fs
    v_meas = (v if fault != "loose_contact" else v_meas) + rng.standard_normal(v.shape) * sc.noise_rel * v_fs
    q_i, q_v = 2 * i_fs / 2 ** sc.adc_bits, 2 * v_fs / 2 ** sc.adc_bits
    i = np.round(i / q_i) * q_i
    v_meas = np.round(v_meas / q_v) * q_v

    Te_true = float(np.mean(np.interp(s_traj, s_tab, te_tab)))
    return {
        "label_tag": LABEL_TAG,
        "fs": fs,
        "i_abc": i.astype(np.float32),
        "v_abc": v_meas.astype(np.float32),
        "meta": {
            "scenario": asdict(sc), "fault": fault, "bucket": FAULT_BUCKET[fault], "severity": sev,
            "slip_mean": round(s_mean, 5), "speed_rpm": round(fr * 60, 2), "fr_hz": round(fr, 4),
            "torque_em_true_nm": round(Te_true, 3), "T_rated_nm": round(T_rated, 2),
            "load_frac_effective": round(float(load.mean()), 4), "Rs_ohm": round(rs, 4), "winding_c": round(temp, 1),
            "I1_rms_a": round(I1m, 3), "bearing_freqs_hz": {k: round(v_, 2) for k, v_ in bearing_freqs(p, fr).items()},
            **meta_extra,
        },
    }
