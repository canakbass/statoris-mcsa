"""Sanal filo [FİZİKSEL SİMÜLASYON — BORU HATTI GÖSTERİMİ]: 6 motor, uçtan uca aynı öznitelik ve karar kodu."""
from __future__ import annotations

import json
import threading
import time
import warnings
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from dsp_ml.features import decimate, extract, hann
from edge_server.diagnosis import CFG, FS, WIN_S, diagnose
from sim_hil.induction_motor import FAULT_BUCKET, Scenario, simulate

HERE = Path(__file__).parent
KEYS = ["f0", "slip", "lam", "Te", "PF", "VUF", "I2_res", "BRB_lsb_db", "ECC_db", "LF_ripple"]


@dataclass
class Motor:
    id: str
    name: str
    bus: str
    load0: float
    vfd: bool = False
    fault: str = "healthy"
    severity: float = 0.0
    mode: str = "3F"
    load: float = 0.0
    day: float | None = None                 # 30 günlük senaryo oynuyorsa gün
    plan: str = ""
    streak: int = 0
    level: str = "bekliyor"
    last: dict = field(default_factory=dict)
    raw: tuple = ()
    hist: deque = field(default_factory=lambda: deque(maxlen=90))
    duty: tuple = ()                         # öğrenilmiş normal yük aralığı (λ)
    lams: list = field(default_factory=list)  # öğrenme günlerinde görülen yükler
    prev: float = 0.0
    jump: float = 0.0                        # normalden ayrılırken tek pencerede görülen en büyük artış
    ramp: float = 0.0
    gen: int = 0                             # ayar değişince artar; eski ayarla hesaplanan pencere atılır

    def __post_init__(self):
        self.load, self.duty = self.load0, (self.load0 - .10, self.load0 + .12)

    def rise(self, lam: float) -> str | None:
        """Yük artışı ani mi (proses) yavaş mı (sürtünme)? Yük normale dönünce sıfırlanır."""
        mid, up = sum(self.duty) / 2, lam - (self.prev or lam)
        self.prev = lam
        self.jump = 0.0 if lam < mid + .05 else max(self.jump, up)
        return None if lam < mid + .05 else "ani" if self.jump > .5 * (lam - mid) else "yavas"


def assets() -> list[Motor]:
    return [Motor("P-101", "Besleme pompası", "A", .70), Motor("P-102", "Sirkülasyon pompası", "A", .60), Motor("P-103", "Yedek pompa", "A", .80),
            Motor("F-201", "Egzoz fanı", "B", .55), Motor("F-202", "Taze hava fanı", "B", .70), Motor("F-203", "Soğutma fanı (VFD)", "B", .65, vfd=True)]


class Fleet:
    def __init__(self, store, baseline: Path = HERE / "baseline.json"):
        self.store, self.base = store, json.loads(baseline.read_text())
        self.motors = {m.id: m for m in assets()}
        self.tick, self.last_poll, self.lock = 0, 0.0, threading.RLock()

    def step(self, m: Motor) -> None:
        """Bir pencere üret → öznitelik → karar → olay."""
        with self.lock:
            self.tick += 1
            if m.day is not None:
                m.day += 1
                x = max(0.0, (m.day - 17) / 13)
                m.severity, m.fault = float(min(1, (np.exp(3 * x) - 1) / (np.exp(3) - 1))), m.plan if m.day > 17 else "healthy"
            sc = Scenario(fault=m.fault, severity=m.severity, load_frac=m.load, fs=FS, duration_s=WIN_S, seed=self.tick, pwm=m.vfd)
            mode, day, gen = m.mode, m.day, m.gen
        r = np.random.default_rng(self.tick)
        if day is not None:
            sc.load_frac += r.uniform(-.02, .02)              # günlük doğal yük değişimi
        elif m.fault == "friction_creep":                     # sürtünme birden gelmez: ~8 pencerede büyür
            m.ramp = min(1.0, m.ramp + .125); sc.severity *= m.ramp
        sc.f_offset_hz, sc.v_level = r.uniform(-.05, .05), r.uniform(.97, 1.03)
        s = simulate(sc); v = s["v_abc"] if mode == "3F" else s["v_abc"][:1]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore"); f = extract(s["i_abc"], v, FS, CFG)
        with self.lock:
            if gen != m.gen:                                  # hesap sürerken ayar değişti
                return
            d = diagnose(f, self.base, mode, (.2, 1.2) if day is not None and day <= 14 else m.duty, m.vfd, m.rise(f["lam"]))
            m.streak = m.streak + 1 if d["durum"] == "uyari" else 0
            crit = f["BRB_lsb_db"] > -35 or f["ECC_db"] > -35 or (mode == "3F" and (f["VUF"] > .05 or f["I2_res"] > .08))
            m.level = {"olcum_sorunu": "olcum_sorunu", "deneysel": "deneysel"}.get(d["durum"]) or (
                ("kritik" if crit else "erken_uyari") if m.streak >= 2 else "izle" if d["durum"] != "normal" else "normal")
            if day is not None and day <= 14 and m.level == "normal":
                m.level = "ogreniyor"; m.lams.append(f["lam"])
                if day == 14:
                    m.duty = (min(m.lams) - .07, max(m.lams) + .07)
            m.hist.append({"t": day if day is not None else len(m.hist) and m.hist[-1]["t"] + 1 or 0, "skor": d["skor"], "level": m.level})
            m.last, m.raw = {"d": d, "f": f, "true": s["meta"]}, (s["i_abc"], v, mode)
            if m.level in ("erken_uyari", "kritik"):
                self.store.upsert(m.id, d, m.level)
            if m.day is not None and m.day >= 30:
                m.day = None                                  # senaryo bitti; arıza son hâliyle kalır

    def control(self, mid: str, c: dict) -> None:
        with self.lock:
            m = self.motors[mid]; m.gen += 1
            if "timeline" in c:
                m.day, m.plan, m.fault, m.severity, m.streak = 0.0, c["timeline"], "healthy", 0.0, 0; m.hist.clear(); m.lams.clear()
                return
            for k in ("fault", "severity", "load", "mode"):
                if k in c:
                    setattr(m, k, c[k]); m.day = None
            m.streak, m.ramp = 0, 0.0

    def repair(self, mid: str) -> None:
        with self.lock:
            m = self.motors[mid]; m.gen += 1; m.fault, m.severity, m.day, m.streak, m.load = "healthy", 0.0, None, 0, m.load0

    def summary(self) -> list[dict]:
        with self.lock:
            return [{"id": m.id, "name": m.name, "bus": m.bus, "vfd": m.vfd, "level": m.level, "mode": m.mode, "day": m.day,
                     "lam": num(m.last["f"]["lam"]) if m.last else None, "skor": num(m.last["d"]["skor"]) if m.last else None} for m in self.motors.values()]

    def detail(self, mid: str) -> dict:
        with self.lock:
            m = self.motors[mid]
            if not m.last:
                return {"id": mid, "bekliyor": True}
            i, f = m.raw[0], m.last["f"]
            out = {"id": mid, "name": m.name, "fault": m.fault, "severity": m.severity, "load": m.load, "load0": m.load0, "duty": [round(x, 2) for x in m.duty], "mode": m.mode, "vfd": m.vfd,
                   "day": m.day, "level": m.level, "d": {k: (num(v) if isinstance(v, float) else v) for k, v in m.last["d"].items()},
                   "f": {k: num(f[k]) for k in KEYS}, "torque_true": num(m.last["true"]["torque_em_true_nm"]), "hist": list(m.hist)}
        out["wave"] = [[round(k / FS * 1000, 3), *(round(float(x), 2) for x in i[:, k])] for k in range(0, 640, 3)]
        xa, fs, _ = decimate(i[0], FS); xa = xa[-8192:]
        X = np.abs(np.fft.rfft((xa - xa.mean()) * hann(8192))); df = fs / 8192; ref = X[int(40 / df):int(60 / df)].max()
        out["spec"] = [[round(k * df, 2), round(float(20 * np.log10(max(X[k], 1e-9) / ref)), 1)] for k in range(int(20 / df), int(80 / df))]
        f0, sl, fr = f["f0"], f["slip"], f["f0"] * (1 - f["slip"]) / CFG.pole_pairs
        out["marks"] = [[round(f0 * (1 - 2 * sl), 2), "f(1−2s)"], [round(f0 * (1 + 2 * sl), 2), "f(1+2s)"], [round(f0 - fr, 2), "f−fr"], [round(f0 + fr, 2), "f+fr"]]
        return out

    def run(self, stop: threading.Event) -> None:
        """Yalnız bir ekran açıkken hesap yapar (boşta işlemci kullanmaz)."""
        while not stop.is_set():
            for m in list(self.motors.values()):
                if stop.is_set() or time.time() - self.last_poll > 10:
                    break
                self.step(m)
            stop.wait(1.0)


def num(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 5)


FAULTS = list(FAULT_BUCKET)
