"""Demo temel çizgisi + simülatör karışıklık tablosu [FİZİKSEL SİMÜLASYON]. Kaggle'da koşar.
Değerlendirme tohumları eğitim tohumlarından ayrıdır; sonuç boru hattı gösterimidir."""
import json, os, sys, warnings
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from dsp_ml.features import extract  # noqa: E402
from edge_server.diagnosis import BINS, CFG, FEATS, FS, WIN_S, bin_of, diagnose, fit_bin  # noqa: E402
from dsp_ml.tinyml import int8_score, qmodel_to_dict, quantize, train_ae  # noqa: E402
from sim_hil.induction_motor import FAULT_BUCKET, Scenario, simulate  # noqa: E402

warnings.simplefilter("ignore")


def window(a):
    seed, load, fault, sev = a
    r = np.random.default_rng(seed)
    s = simulate(Scenario(fault=fault, severity=sev, load_frac=load, fs=FS, duration_s=WIN_S, seed=seed, f_offset_hz=r.uniform(-.1, .1),
                          v_level=r.uniform(.95, 1.05), supply_unbalance_pct=r.uniform(.1, .6), thd_background_pct=r.uniform(1, 2)))
    return a, {"3F": extract(s["i_abc"], s["v_abc"], FS, CFG), "1F": extract(s["i_abc"], s["v_abc"][:1], FS, CFG)}


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "edge_server"); r = np.random.default_rng(1)
    train = [(10_000 + k, float(r.uniform(.2, 1.12)), "healthy", 0.0) for k in range(800)]
    # değerlendirme: normal yükü 0,70 olan motor, öğrenilmiş aralık 0,60–0,82
    test = [(4_000_000 + 1000 * i + 10 * j + n, .7, f, s) for i, f in enumerate(FAULT_BUCKET) for j, s in enumerate((.3, .6, .9)) for n in range(12)]
    with Pool(os.cpu_count()) as p:
        T, E = p.map(window, train, 4), p.map(window, test, 4)
    base = {}
    for m, names in FEATS.items():
        by = [[] for _ in BINS]
        for _, f in T:
            k = bin_of(f[m]["lam"])
            if k is not None and all(np.isfinite(f[m][n]) for n in names):
                by[k].append([f[m][n] for n in names])
        print(m, "pencere/dilim", [len(b) for b in by]); base[m] = [fit_bin(np.array(b)) for b in by]
    (out / "baseline.json").write_text(json.dumps(base))
    # TinyML: aynı sağlam pencerelerle eğitilen INT8 otomatik kodlayıcı (yük λ girdiye dahil)
    feats = FEATS["3F"] + ["lam"]; X = np.array([[f["3F"][n] for n in feats] for _, f in T]); X = X[np.isfinite(X).all(1)]; n = int(.8 * len(X))
    mu, sd = X[:n].mean(0), np.maximum(X[:n].std(0), 1e-6); q = quantize(train_ae((X[:n] - mu) / sd), (X[:n] - mu) / sd)
    thr = float(1.5 * int8_score(q, X[n:], mu, sd).max())
    (out / "ae_model.json").write_text(json.dumps({"feats": feats, "mu": mu.tolist(), "sd": sd.tolist(), "thr": thr, "q": qmodel_to_dict(q)}))
    hit = {}
    for (_, _, fault, sev), f in E:
        s = int8_score(q, np.array([[f["3F"][k] for k in feats]]), mu, sd)[0]; hit.setdefault(f"{fault}|{sev}", []).append(bool(s > thr))
    print("TinyML eşik üstü oranı:", {k: round(float(np.mean(v)), 2) for k, v in hit.items()})
    rep = {}
    for m in FEATS:
        rep[m] = {}
        for (_, _, fault, sev), f in E:
            d = diagnose(f[m], base, m, (.60, .82))
            rep[m].setdefault(f"{fault}|{sev}", Counter())["+".join(map(str, d["kovalar"])) or d["durum"]] += 1
    (out / "sim_eval.json").write_text(json.dumps(rep, indent=1))
    for m, t in rep.items():
        print("==", m)
        for k, c in t.items():
            print(f"  beklenen {FAULT_BUCKET[k.split('|')[0]]}  {k:24s}", dict(c))
