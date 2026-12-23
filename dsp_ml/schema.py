"""Statoris birleşik veri şeması (UnifiedMotorSample) ve ortak sinyal yardımcıları.

Her açık veri seti ve simülatör bu şemaya dönüştürülür; DSP motoru (Python ve C)
yalnız bu şemayı görür. Kaggle çekirdeklerine scripts/kaggle_bundle ile gömülür,
bu yüzden yalnız numpy/scipy'ye bağımlıdır.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from itertools import permutations
from pathlib import Path

import numpy as np

A3 = np.exp(2j * np.pi / 3)
TARGET_FS = 16000.0  # ürün ADC hızı; daha yüksek fs'li setler buna indirgenir

LABEL_REAL = "[GERÇEK AÇIK VERİ SETİ]"
LABEL_SIM = "[FİZİKSEL SİMÜLASYON]"


@dataclass
class UnifiedMotorSample:
    dataset: str                     # "kaist", "wang_brb", ...
    label_tag: str                   # LABEL_REAL / LABEL_SIM
    recording_id: str                # kaynak kaydın benzersiz kimliği
    split_group: str                 # sızıntısız bölme birimi (rulman kodu, motor grubu, kayıt)
    fs: float
    i: np.ndarray                    # (k, N) float32 akım; k = 1..3
    i_names: list[str]
    i_measured: list[bool]           # False → türetilmiş (ör. ic = −ia − ib)
    v: np.ndarray | None = None      # (3, N) faz-nötr eşdeğer gerilim ya da None
    v_names: list[str] | None = None
    v_source: str | None = None      # "phase", "line→phase (3 telli)", None
    f_line_nominal: float | None = None
    fs_is_estimated: bool = False
    current_unit: str = "A"          # "A" ya da "bilinmiyor"
    voltage_unit: str | None = None
    fault: str = "healthy"
    bucket: int = 0                  # 0 sağlam, 1..4 Statoris kovaları
    severity: float | None = None    # 0..1 (biliniyorsa)
    severity_label: str = ""
    load_frac: float | None = None   # anma yüküne oran (biliniyorsa)
    load_label: str = ""
    t0_s: float = 0.0                # pencerenin kayıt içindeki başlangıcı
    aux: dict = field(default_factory=dict)       # ör. {"flux": (N,), "torque_ref": ...}
    notes: list[str] = field(default_factory=list)

    # ----------------------------------------------------------------- G/Ç
    def save(self, path: str | Path, int16: bool = False) -> None:
        """npz'ye yazar. int16=True → kanal başına ölçek + int16 (demo dilimleri için ~yarı boyut)."""
        meta = {k: v for k, v in asdict(self).items() if k not in ("i", "v", "aux")}
        arrays = {}
        for name, arr in (("i", self.i), ("v", self.v)):
            if arr is None:
                continue
            arr = np.asarray(arr, np.float32)
            if int16:
                sc = np.nanmax(np.abs(arr), axis=1, keepdims=True) / 32000.0
                sc[sc == 0] = 1.0
                arrays[name] = np.round(np.nan_to_num(arr) / sc).astype(np.int16)
                arrays[name + "_scale"] = sc.astype(np.float32)
            else:
                arrays[name] = arr
        for k, a in self.aux.items():
            arrays["aux_" + k] = np.asarray(a, np.float32)
        np.savez_compressed(path, meta=json.dumps(meta, ensure_ascii=False), **arrays)

    @classmethod
    def load(cls, path: str | Path) -> "UnifiedMotorSample":
        z = np.load(path, allow_pickle=False)
        meta = json.loads(str(z["meta"]))

        def arr(n):
            if n not in z:
                return None
            a = z[n]
            return (a.astype(np.float32) * z[n + "_scale"]) if n + "_scale" in z else a
        aux = {k[4:]: z[k] for k in z.files if k.startswith("aux_")}
        return cls(i=arr("i"), v=arr("v"), aux=aux, **meta)

    @property
    def duration_s(self) -> float:
        return self.i.shape[1] / self.fs


# --------------------------------------------------------------------- yardımcılar
def resample_to(x: np.ndarray, fs_in: float, fs_out: float = TARGET_FS) -> tuple[np.ndarray, float]:
    """Çok fazlı (polyphase) FIR ile yeniden örnekleme; fs_in ≤ fs_out ise dokunmaz."""
    from fractions import Fraction
    from scipy.signal import resample_poly
    if fs_in <= fs_out * 1.0001:
        return np.asarray(x, np.float32), fs_in
    fr = Fraction(fs_out / fs_in).limit_denominator(1000)
    y = resample_poly(np.asarray(x, np.float64), fr.numerator, fr.denominator, axis=-1)
    return y.astype(np.float32), fs_in * fr.numerator / fr.denominator


def fundamental_hz(x: np.ndarray, fs: float, fmin: float = 5.0, fmax: float = 400.0) -> float:
    x = np.asarray(x, float)
    x = np.nan_to_num(x - np.nanmean(x))
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / fs)
    band = np.flatnonzero((f >= fmin) & (f <= fmax))
    k = band[np.argmax(X[band])]
    d = 0.0
    if 0 < k < len(X) - 1:
        a, b, c = np.log(X[k - 1:k + 2] + 1e-30)
        d = 0.5 * (a - c) / (a - 2 * b + c)
    return float((k + d) * fs / len(x))


def phasors(x: np.ndarray, fs: float, f0: float) -> np.ndarray:
    """(k, N) → (k,) temel frekans fazörleri (Hann pencereli DFT)."""
    x = np.nan_to_num(np.asarray(x, float) - np.nanmean(x, axis=-1, keepdims=True))
    n = np.arange(x.shape[-1]); w = np.hanning(x.shape[-1])
    return 2 * (x * w) @ np.exp(-2j * np.pi * f0 * n / fs) / w.sum()


def seq_components(P: np.ndarray) -> tuple[complex, complex]:
    a, b, c = P
    return (a + A3 * b + A3 * A3 * c) / 3, (a + A3 * A3 * b + A3 * c) / 3


def fix_polarity_3ph(i: np.ndarray, fs: float) -> tuple[np.ndarray, tuple[int, int, int]]:
    """Ters bağlanmış akım sensörünü düzelt: dengeli 3 faza en yakın işaret kombinasyonu.
    Etiketten bağımsızdır (yalnız açı dengesine bakar)."""
    f0 = fundamental_hz(i[0], fs)
    P = phasors(i, fs, f0)
    best = None
    for sb in (1, -1):
        for sc in (1, -1):
            s = np.array([1, sb, sc])
            u = s * P / np.abs(P)
            pos, neg = seq_components(u)
            score = min(abs(neg) / abs(pos), abs(pos) / abs(neg))
            if best is None or score < best[0]:
                best = (score, (1, sb, sc))
    s = np.array(best[1])[:, None]
    return (i * s).astype(np.float32), best[1]


def align_voltage_to_current(v: np.ndarray, i: np.ndarray, fs: float,
                             expected_pf: float | None = None) -> tuple[np.ndarray, tuple, dict]:
    """Gerilim kanallarının akım fazlarıyla eşleşmesini bul (etiketten bağımsız).

    Arama uzayı: gerilim permütasyonu × akımın TOPLU işareti (üç CT birden ters takılmış olabilir).
    Fizik kısıtları: her fazın V–I açısı φ_k aynı (yayılım ≈ 0), P > 0 (motor) ve Q > 0 (endüktif yük:
    akım gerilimin gerisinde, 0 < φ < 90°).
    Bu kısıtlar sağlansa bile 60°'lik bir belirsizlik kalabilir: φ ile φ ± 60° aynı anda geçerli olabilir
    (denetim #9, simülatörde doğrulandı). expected_pf (etiketteki cosφ'den ve o anki I/I_anma'dan beklenen
    değer) verilirse ona en yakın aday seçilir; verilmezse en büyük cosφ seçilir ve belirsizlik raporlanır.

    Döner: (düzeltilmiş v, (perm, akım_işareti), bilgi). Akım işaretini çağıran uygular: i_fixed = sign · i.
    """
    f0 = fundamental_hz(i[0], fs)
    Pi, Pv = phasors(i, fs, f0), phasors(v, fs, f0)
    cands = []
    for sign in (1, -1):
        for perm in permutations(range(3)):
            phi = np.angle(Pv[list(perm)] / (sign * Pi))
            spread = 1 - abs(np.mean(np.exp(1j * phi)))
            phi_m = float(np.angle(np.mean(np.exp(1j * phi))))
            cands.append({"perm": perm, "sign": sign, "spread": float(spread), "phi_deg": float(np.degrees(phi_m)),
                          "pf": float(np.cos(phi_m)), "q_pos": bool(np.sin(phi_m) > 0)})
    ok = [c for c in cands if c["spread"] < 0.05 and c["pf"] > 0 and c["q_pos"]]
    pool = ok or sorted(cands, key=lambda c: c["spread"])[:1]
    if expected_pf is not None:
        best = min(pool, key=lambda c: abs(c["pf"] - expected_pf))
    else:
        best = max(pool, key=lambda c: c["pf"])
    others = [c for c in ok if c is not best]
    gap = min((abs(c["pf"] - best["pf"]) for c in others), default=1.0)
    info = {"phi_spread": round(best["spread"], 4), "pf_est": round(best["pf"], 3), "phi_deg": round(best["phi_deg"], 1),
            "current_sign": best["sign"], "n_valid_candidates": len(ok),
            "ambiguous": bool(len(ok) > 1 and expected_pf is None),
            "pf_gap_to_next": round(gap, 3),
            "advice": ("CT yönünü kontrol et" if len(ok) > 1 and (expected_pf is None or gap < 0.15) else "")}
    return v[list(best["perm"])], (best["perm"], best["sign"]), info


def line_to_phase(v12: np.ndarray, v23: np.ndarray) -> np.ndarray:
    """3 telli ölçüm: hat gerilimlerinden sıfır bileşensiz faz-nötr eşdeğeri."""
    va = (2 * v12 + v23) / 3
    vb = (-v12 + v23) / 3
    vc = -(v12 + 2 * v23) / 3
    return np.vstack([va, vb, vc]).astype(np.float32)


def standardize_sequence(i: np.ndarray, v: np.ndarray | None, fs: float) -> tuple[np.ndarray, np.ndarray | None, bool]:
    """Akım faz sırası acb ise b ve c kanallarını (akım ve gerilimde birlikte) değiştir → abc.
    Döner: (i, v, değiştirildi_mi). Yalnız 3 kanallı akımda uygulanır."""
    if i.shape[0] != 3:
        return i, v, False
    pos, neg = seq_components(phasors(i, fs, fundamental_hz(i[0], fs)))
    if abs(neg) <= abs(pos):
        return i, v, False
    i = i[[0, 2, 1]]
    if v is not None and v.shape[0] == 3:
        v = v[[0, 2, 1]]
    return i, v, True
