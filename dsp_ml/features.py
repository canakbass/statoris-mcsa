"""Statoris öznitelik motoru — Python REFERANS uygulaması (FEATURE_SCHEMA_VERSION = 1).

Saf C sürümü (firmware/src/stat_features.c) bu dosyayı ADIM ADIM izler; eşdeğerlik testi
(tests/test_parity.py) ikisini aynı girdilerle karşılaştırır. Bu yüzden burada "numpy'nin
hazır fonksiyonu daha kısa" olsa bile C'de aynen yazılabilecek algoritmalar kullanılır:
  - süzgeçler: RBJ biquad katsayıları elle hesaplanır, doğrudan form II transpoze (DF2T)
  - FFT: büyüklükleri karşılaştırılır (algoritmadan bağımsız)
  - fazörler: tek bin Hann pencereli DFT (Python'da toplu matris çarpımı, C'de döner fazör)

Akış (ARCHITECTURE §2):
  1. Yavaş yol: akım fazı a ve yük vekili (p(t) ya da Σi²) alçak geçiren + seyreltme → ~1 kHz,
     son 2^m örnek (≤ 16384) Hann + FFT → f0, kayma, BRB/ECC/BRG yan bantları, LF dalgalanma.
  2. Hızlı yol: 0,2 s örtüşmesiz çerçeveler; f_track (= yavaş yolun f0'ı; MCU'da bir önceki pencereninki)
     frekansında fazörler → simetrik bileşenler, güç, tork, harmonikler; ayrıca HP biquad zarfı ve
     çerçeve RMS'inden kontak olayları.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

FEATURE_SCHEMA_VERSION = 1
A3 = np.exp(2j * np.pi / 3)

FEATURE_NAMES = [
    "f0", "df0", "I_rms_a", "I_rms_b", "I_rms_c", "V_rms_a", "V_rms_b", "V_rms_c",
    "P", "Q", "S", "PF", "lam",
    "I2_I1", "VUF", "I2_res", "I2_res_ang",
    "THD_I", "THD_V", "H5_I", "H7_I",
    "Te", "Te_ripple", "contact_events", "env_hf",
    "slip", "slip_src", "BRB_lsb_db", "BRB_usb_db", "BRB_f", "ECC_db", "BRG_o_db", "BRG_i_db",
    "LF_ripple", "df_slow", "dq_flags",
]
# dq_flags bitleri
DQ_FLAT, DQ_CLIP, DQ_IMBAL, DQ_PNEG, DQ_FRANGE, DQ_NAN, DQ_SUPPLY, DQ_SHORT = (1 << k for k in range(8))
DQ_NAMES = {DQ_FLAT: "kanal düz/sıfır", DQ_CLIP: "kırpılma", DQ_IMBAL: "faz RMS oranı > 2 (gerilimle açıklanamıyor)",
            DQ_PNEG: "P < 0", DQ_FRANGE: "f aralık dışı", DQ_NAN: "geçersiz örnek",
            DQ_SUPPLY: "kararsız besleme", DQ_SHORT: "kayıt kısa (BRB çözünürlüğü yetersiz)"}


@dataclass
class MotorConfig:
    """Etiket bilgisi (DECISIONS B2/B3). Açık verilerde bilinmeyenler None bırakılır."""
    f_nom: float = 50.0
    pole_pairs: int = 2
    P_rated: float | None = None      # W, mekanik
    V_rated: float | None = None      # V hat-hat rms
    I_rated: float | None = None      # A rms
    eta: float = 0.88
    rpm_rated: float | None = None
    Rs: float | None = None           # Ω faz; None → 0 kabul edilir ve "varsayımlı"
    k_start: float = 6.5              # kalkış akımı / anma (kilitli rotor admitansı için)
    pf_locked: float = 0.30           # kilitli rotor güç faktörü
    n_balls: int | None = None
    ball_d: float | None = None
    pitch_d: float | None = None
    contact_deg: float = 0.0
    dol_supply: bool = True           # şebekeden doğrudan → f sapması kararsız besleme bayrağı

    @property
    def s_rated(self) -> float:
        if self.rpm_rated is None:
            return 0.03
        return max(1e-3, 1.0 - self.rpm_rated * self.pole_pairs / (60.0 * self.f_nom))


# ------------------------------------------------------------------ yapı taşları (C ile birebir)
def biquad_lowpass(fc: float, fs: float, q: float) -> tuple[np.ndarray, np.ndarray]:
    w = 2 * np.pi * fc / fs; c, s = np.cos(w), np.sin(w); al = s / (2 * q)
    b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2]); a = np.array([1 + al, -2 * c, 1 - al])
    return b / a[0], a / a[0]


def biquad_highpass(fc: float, fs: float, q: float) -> tuple[np.ndarray, np.ndarray]:
    w = 2 * np.pi * fc / fs; c, s = np.cos(w), np.sin(w); al = s / (2 * q)
    b = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2]); a = np.array([1 + al, -2 * c, 1 - al])
    return b / a[0], a / a[0]


def df2t(x: np.ndarray, b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Doğrudan form II transpoze; C'deki stat_biquad_run ile aynı."""
    from scipy.signal import lfilter
    return lfilter(b, a, x)


BUTTER4_Q = (0.54119610014619701, 1.3065629648763766)   # 4. derece Butterworth = 2 biquad


def decimate(x: np.ndarray, fs: float) -> tuple[np.ndarray, float, int]:
    D = max(1, rnd(fs / 1000.0))
    if D == 1:
        return x.astype(np.float64), fs, 1
    fs_s = fs / D
    y = x.astype(np.float64)
    for q in BUTTER4_Q:
        b, a = biquad_lowpass(0.4 * fs_s, fs, q)
        y = df2t(y, b, a)
    return y[D - 1::D], fs_s, D


def hann(n: int) -> np.ndarray:
    k = np.arange(n)
    return 0.5 - 0.5 * np.cos(2 * np.pi * k / n)    # periyodik Hann (C ile aynı tanım)


def spectrum(x: np.ndarray) -> np.ndarray:
    n = len(x)
    return np.abs(np.fft.rfft((x - x.mean()) * hann(n)))


def interp_peak(X: np.ndarray, k: int) -> float:
    if 0 < k < len(X) - 1 and X[k - 1] > 0 and X[k + 1] > 0 and X[k] > 0:
        a, b, c = np.log(X[k - 1]), np.log(X[k]), np.log(X[k + 1])
        den = a - 2 * b + c
        return k + (0.5 * (a - c) / den if den != 0 else 0.0)
    return float(k)


def band_peak(X: np.ndarray, df: float, fa: float, fb: float, f0: float) -> tuple[float, float]:
    """[fa, fb] içinde, ana loba (|f − f0| < 3Δf) düşmeyen en büyük bin: (genlik, frekans)."""
    ka, kb = int(np.ceil(fa / df)), int(np.floor(fb / df))
    best, bk = -1.0, -1
    for k in range(max(ka, 1), min(kb, len(X) - 1) + 1):
        if abs(k * df - f0) < 3 * df:
            continue
        if X[k] > best:
            best, bk = X[k], k
    return (best, bk * df) if bk >= 0 else (np.nan, np.nan)


def rnd(x: float) -> int:
    """C'deki (int)floor(x + 0.5) ile aynı (Python round() banker yuvarlaması yapar)."""
    return int(np.floor(x + 0.5))


def db(a: float, ref: float) -> float:
    return 20 * np.log10(a / ref) if (a > 0 and ref > 0 and np.isfinite(a)) else np.nan


# ------------------------------------------------------------------ ana fonksiyon
def extract(i: np.ndarray, v: np.ndarray | None, fs: float, cfg: MotorConfig,
            f_track: float | None = None) -> dict:
    """i: (k,N) k=1..3, v: (3,N) faz-nötr | (1,N) tek faz (1F) | None. Döner: FEATURE_NAMES sözlüğü."""
    i = np.asarray(i, np.float64); n_i, N = i.shape
    nv = 0 if v is None else v.shape[0]
    v = None if v is None else np.asarray(v, np.float64)
    out = {k: np.nan for k in FEATURE_NAMES}
    dq = 0
    if not np.all(np.isfinite(i)) or (v is not None and not np.all(np.isfinite(v))):
        dq |= DQ_NAN
        i = np.nan_to_num(i)
        v = None if v is None else np.nan_to_num(v)

    # ---------- yavaş yol
    xa, fs_s, D = decimate(i[0], fs)
    if nv == 3:
        proxy = np.sum(v * i[:3] if n_i == 3 else v[:n_i] * i, axis=0)
    else:
        proxy = np.sum(i * i, axis=0)
    pr, _, _ = decimate(proxy, fs)
    nfft = 1 << int(np.floor(np.log2(len(xa))))
    nfft = min(nfft, 16384)
    Xa = spectrum(xa[-nfft:]); Xp = spectrum(pr[-nfft:])
    dfs = fs_s / nfft
    lo, hi = max(5.0, 0.5 * cfg.f_nom), min(1.5 * cfg.f_nom, 0.5 * fs_s - 2 * dfs)
    ka, kb = int(np.ceil(lo / dfs)), int(np.floor(hi / dfs))
    k0 = ka + int(np.argmax(Xa[ka:kb + 1]))
    f0 = interp_peak(Xa, k0) * dfs
    A0 = max(Xa[k0 - 1:k0 + 2])
    out["f0"] = f0
    # pencere içi frekans kayması: iki yarının f0'ı
    half = nfft // 2
    df_thr = max(0.05, 0.25 * fs_s / half)      # kısa kayıtta yarı-pencere çözünürlüğü kaba → eşik ölçeklenir
    fh = []
    for seg in (xa[-nfft:-half], xa[-half:]):
        Xh = spectrum(seg); dh = fs_s / half
        a_, b_ = int(np.ceil(lo / dh)), int(np.floor(hi / dh))
        kk = a_ + int(np.argmax(Xh[a_:b_ + 1])); fh.append(interp_peak(Xh, kk) * dh)
    out["df_slow"] = fh[1] - fh[0]

    # ---------- hızlı yol (0,2 s çerçeveler)
    ft = f0 if (f_track is None or not f_track > 0) else f_track
    L = rnd(0.2 * fs); nfr = N // L
    w = hann(L)
    hmax = int(min(13, np.floor(0.5 * fs / ft - 1e-9)))
    bh, ah = biquad_highpass(1000.0, fs, 0.70710678118654752) if fs > 2600 else (None, None)
    hp_sumsq = 0.0
    if bh is not None:
        hp_sumsq = float(np.sum(df2t(i[0][:nfr * L], bh, ah) ** 2))
    if nfr == 0:
        out["dq_flags"] = float(dq | DQ_SHORT)
        return out
    out["df0"] = f0 - ft
    p, Rs = cfg.pole_pairs, cfg.Rs or 0.0
    # tüm çerçeveler × tüm binler tek matris çarpımı; satır h: Hann · e^{−j2π·h·ft·n/fs} (tepe genlik fazörü)
    bank = w * np.exp(-2j * np.pi * ft / fs * np.outer(np.arange(1, hmax + 1), np.arange(L))) * 2 / w.sum()
    Fi = i[:, :nfr * L].reshape(n_i, nfr, L)

    def thd(H):
        return float(np.mean(np.where(H[:, 0] > 0, np.sqrt(np.sum(H[:, 1:] ** 2, axis=1)) / np.maximum(H[:, 0], 1e-300), 0.0)))

    def seq(P):
        return (P[0] + A3 * P[1] + A3 * A3 * P[2]) / 3, (P[0] + A3 * A3 * P[1] + A3 * P[2]) / 3

    def ratio(a, b):
        return float(np.mean(np.where(np.abs(b) > 0, np.abs(a) / np.maximum(np.abs(b), 1e-300), 0.0)))
    R = np.sqrt(np.mean(Fi * Fi, axis=2)).T                      # çerçeve × faz RMS
    rms_i = np.sqrt(np.mean(R * R, axis=0))
    Ip, Hi = Fi @ bank[0], np.abs(Fi[0] @ bank.T)
    for k, nm in enumerate("abc"[:n_i]):
        out[f"I_rms_{nm}"] = rms_i[k]
    out["THD_I"] = thd(Hi)
    for h in (5, 7):
        if hmax >= h:
            out[f"H{h}_I"] = float(np.mean(Hi[:, h - 1] / np.maximum(Hi[:, 0], 1e-300)))
    if n_i == 3:
        I1, I2 = seq(Ip); out["I2_I1"] = ratio(I2, I1)
    if nv > 0:
        Fv = v[:, :nfr * L].reshape(nv, nfr, L)
        rms_v, Vp = np.sqrt(np.mean(Fv * Fv, axis=(1, 2))), Fv @ bank[0]
        for k, nm in enumerate("abc"[:nv]):
            out[f"V_rms_{nm}"] = rms_v[k]
        out["THD_V"] = thd(np.abs(Fv[0] @ bank.T))
        if nv == 1:                                              # 1F: dengeli 3 faz varsayımı
            Vp = np.array([Vp[0], Vp[0] * A3 * A3, Vp[0] * A3])
        if n_i == 3:
            S_c = 0.5 * np.sum(Vp * np.conj(Ip), axis=0)         # tepe fazörler → 0,5·Re = ortalama güç
            te = 0.5 * np.sum(((Vp - Rs * Ip) * np.conj(Ip)).real, axis=0) * p / (2 * np.pi * ft)
            out["P"], out["Q"] = float(np.mean(S_c.real)), float(np.mean(S_c.imag))
            out["S"] = float(np.sum((rms_v if nv == 3 else np.repeat(rms_v[0], 3)) * rms_i))
            out["PF"] = out["P"] / out["S"] if out["S"] > 0 else np.nan
            out["Te"] = float(np.mean(te))
            out["Te_ripple"] = float(np.std(te) / abs(np.mean(te))) if abs(np.mean(te)) > 0 else np.nan
            if nv == 3:
                V1, V2 = seq(Vp); out["VUF"] = ratio(V2, V1)
                if cfg.V_rated and cfg.I_rated:
                    Yn = cfg.k_start * cfg.I_rated / (cfg.V_rated / np.sqrt(3)) * np.exp(-1j * np.arccos(cfg.pf_locked))
                    r = (I2 - Yn * V2)[np.abs(I1) > 0] / I1[np.abs(I1) > 0]
                    out["I2_res"], out["I2_res_ang"] = float(np.sum(np.abs(r)) / nfr), float(np.angle(np.sum(r)))
    # yük oranı λ
    if np.isfinite(out["P"]) and cfg.P_rated:
        out["lam"] = out["P"] / (cfg.P_rated / cfg.eta)
    elif cfg.I_rated:
        out["lam"] = float(np.mean(rms_i)) / cfg.I_rated
    # kontak olayları: TEK bir fazın diğerlerine göre çerçeveden çerçeveye > %5 sıçraması.
    # Yük değişimi (kavitasyon vb.) bütün fazları birlikte oynatır → sayılmaz.
    if len(R) > 1 and n_i > 1:
        Rn = R / np.maximum(np.mean(R, axis=1, keepdims=True), 1e-12)
        out["contact_events"] = float(np.sum(np.any(np.abs(np.diff(Rn, axis=0)) > 0.05, axis=1)))
    else:
        out["contact_events"] = 0.0
    out["env_hf"] = float(np.sqrt(hp_sumsq / (nfr * L)) / rms_i[0]) if (bh is not None and rms_i[0] > 0) else np.nan

    # ---------- kayma (yavaş yol spektrumu üstünde)
    s_fb_load = out["Te"] if np.isfinite(out["Te"]) else np.nan
    T_rated = (cfg.P_rated / (2 * np.pi * cfg.f_nom / p * (1 - cfg.s_rated))) if cfg.P_rated else None
    lam_t = (s_fb_load / T_rated) if (T_rated and np.isfinite(s_fb_load)) else (out["lam"] if np.isfinite(out["lam"]) else 0.75)
    slip_fb = float(np.clip(cfg.s_rated * lam_t, 1e-3, 0.1))
    best = (-1.0, np.nan)
    for sk in np.arange(0.002, 0.0801, 0.0005):
        fr = f0 * (1 - sk) / p
        k1, k2 = rnd((f0 - fr) / dfs), rnd((f0 + fr) / dfs)
        if k1 < 1 or k2 >= len(Xa):
            continue
        sc = Xa[k1] + Xa[k2]
        if sc > best[0]:
            best = (sc, sk)
    slip, src = slip_fb, 1.0
    if np.isfinite(best[1]):
        fr = f0 * (1 - best[1]) / p
        w5 = rnd(5.0 / dfs)
        ok_sides = True
        for fq in (f0 - fr, f0 + fr):             # İKİ yan bant da yerel tabanın ~12 dB üstünde olmalı
            kq = rnd(fq / dfs)
            neigh = Xa[max(1, kq - w5):kq + w5 + 1]
            ok_sides &= bool(Xa[kq] > 4.0 * np.median(neigh))
        plausible = 0.3 * slip_fb <= best[1] <= 2.0 * slip_fb   # katlanmış rulman çizgisi gibi tuzaklara karşı
        if ok_sides and plausible:
            slip, src = float(best[1]), 0.0
    out["slip"], out["slip_src"] = slip, src
    fr = f0 * (1 - slip) / p
    d = 2 * slip * f0
    if d * 0.7 < 3 * dfs:
        dq |= DQ_SHORT
    al, alf = band_peak(Xa, dfs, f0 - 1.3 * d, f0 - 0.7 * d, f0)
    au, _ = band_peak(Xa, dfs, f0 + 0.7 * d, f0 + 1.3 * d, f0)
    out["BRB_lsb_db"], out["BRB_usb_db"], out["BRB_f"] = db(al, A0), db(au, A0), alf
    tol = max(0.02 * fr, 2 * dfs)
    e1, _ = band_peak(Xa, dfs, f0 - fr - tol, f0 - fr + tol, f0)
    e2, _ = band_peak(Xa, dfs, f0 + fr - tol, f0 + fr + tol, f0)
    out["ECC_db"] = db(np.nanmax([e1, e2]), A0) if np.isfinite([e1, e2]).any() else np.nan
    if cfg.n_balls and cfg.ball_d and cfg.pitch_d:
        rr = cfg.ball_d / cfg.pitch_d * np.cos(np.radians(cfg.contact_deg))
        for key, fc in (("BRG_o_db", cfg.n_balls / 2 * fr * (1 - rr)), ("BRG_i_db", cfg.n_balls / 2 * fr * (1 + rr))):
            vals = []
            for sgn in (-1, 1):
                fc_ = abs(f0 + sgn * fc)                 # f − fc < 0 ise |f − fc|'ye katlanır
                if 3 * dfs < fc_ < 0.5 * fs_s - 2 * dfs:
                    a_, _ = band_peak(Xa, dfs, fc_ - 0.02 * fc, fc_ + 0.02 * fc, f0); vals.append(a_)
            out[key] = db(np.nanmax(vals), A0) if vals and np.isfinite(vals).any() else np.nan
    # LF dalgalanma (yük vekili, 0,5–40 Hz)
    k1, k2 = int(np.ceil(0.5 / dfs)), int(np.floor(40.0 / dfs))
    dc = abs(np.sum(pr[-nfft:]) * np.sum(hann(nfft)) / nfft)
    out["LF_ripple"] = float(np.sqrt(np.sum(Xp[k1:k2 + 1] ** 2)) / dc) if dc > 0 else np.nan

    # ---------- veri kalitesi
    # düz/sıfır: mutlak sıfır, ya da anma değerlerine göre "besleme yok / sensör ölü" (M2: SRP'de duran makine kayıtları)
    if nv > 0 and cfg.V_rated and np.mean(rms_v) < 0.1 * cfg.V_rated / np.sqrt(3):
        dq |= DQ_FLAT
    if cfg.I_rated and np.max(rms_i) < 0.005 * cfg.I_rated:
        dq |= DQ_FLAT
    for k in range(n_i):
        x = i[k]
        if rms_i[k] < 1e-9 or np.ptp(x) == 0:
            dq |= DQ_FLAT
        m = np.max(np.abs(x))
        if m > 0 and np.mean(np.abs(x) >= 0.999 * m) > 0.01:
            dq |= DQ_CLIP
    # Faz RMS oranı > 2 ve gerilim dengesizliğiyle AÇIKLANAMIYORSA sensör şüphesi
    # (gerçek şebeke dengesizliği akımda ~6 kat büyür; onu ölçüm sorunu sanmamak için).
    if n_i == 3 and np.min(rms_i) > 0 and np.max(rms_i) / np.min(rms_i) > 2.0:
        if not (np.isfinite(out["VUF"]) and out["VUF"] > 0.02):
            dq |= DQ_IMBAL
    if np.isfinite(out["P"]) and out["P"] < 0:
        dq |= DQ_PNEG
    if not (0.5 * cfg.f_nom <= f0 <= 1.5 * cfg.f_nom):
        dq |= DQ_FRANGE
    # Kararlı ama nominalden farklı frekans (ör. 49,8 Hz'de duran şebeke/jeneratör) analiz için sorun değildir;
    # sorun pencere İÇİNDEKİ değişimdir. Mutlak sapma yalnız > 1 Hz ise bayraklanır (DECISIONS B9).
    if cfg.dol_supply and (abs(f0 - cfg.f_nom) > 1.0 or abs(out["df_slow"]) > df_thr):
        dq |= DQ_SUPPLY
    out["dq_flags"] = float(dq)
    return out


def dq_describe(flags: float) -> list[str]:
    f = int(flags)
    return [txt for bit, txt in DQ_NAMES.items() if f & bit]
