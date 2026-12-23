"""Statoris M3 — gerçek açık veride değerlendirme (Kaggle'da koşar).

E1  SRP: sanal tork ↔ ölçülmüş tork geri beslemesi (regresyon + kayıp ayrıştırması + 1F tork hatası)
E2  Anomali AUROC: yük/koşul başına Mahalanobis (Ledoit–Wolf), BİRİM bazında sızıntısız katlar
E3  CORAL soğuk başlangıç: KAIST (yükler), Paderborn (koşullar), MIT (besleme frekansları)
E4  Mod farkı: 3F / 1F / yalnız akım (Wang, SRP)

Girdi: M1 çekirdeklerinin çıktıları (kernel_sources). Çıktı: /kaggle/working/m3_results.json, m3_report.md,
features.parquet. Tüm sayılar bu betikle üretilir (DECISIONS J3). Sızıntı denetimi her katta assert edilir.
"""
from __future__ import annotations

import glob
import json
import os
import time
import traceback
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from dsp_ml.dataset_configs import config_for
from dsp_ml.features import FEATURE_NAMES, extract
from dsp_ml.schema import UnifiedMotorSample

OUT = Path("/kaggle/working") if os.path.isdir("/kaggle/working") else Path("/tmp/statoris_m3")
OUT.mkdir(parents=True, exist_ok=True)
LOG = open(OUT / "m3_log.txt", "a")
RNG = np.random.default_rng(20261202)
ANOM_FEATS = ["I2_I1", "THD_I", "H5_I", "H7_I", "BRB_lsb_db", "BRB_usb_db", "ECC_db", "BRG_o_db", "BRG_i_db",
              "LF_ripple", "env_hf", "Te_ripple", "PF", "VUF", "I2_res", "THD_V"]
DQ_BLOCK = 1 | 32 | 8          # düz kanal, geçersiz örnek, P<0 → skorlanmaz (ürün davranışı)


def log(*a):
    s = " ".join(map(str, a)); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


# ======================================================================= veri bulma
def find_windows() -> pd.DataFrame:
    rows = []
    for p in glob.glob("/kaggle/input/**/processed/*/*.npz", recursive=True):
        src = "fix2" if "unify-fix2" in p else ("fix" if "unify-fix" in p else "base")
        ds = Path(p).parent.name
        rows.append({"path": p, "dataset": ds, "src": src})
    df = pd.DataFrame(rows)
    keep = {"wang_brb": "fix", "liman_c": "fix", "srp_pump": "fix2"}
    df = df[df.apply(lambda r: r.src == keep.get(r.dataset, "base"), axis=1)].reset_index(drop=True)
    log("pencere sayısı:", df.groupby("dataset").size().to_dict())
    return df


def featurize(path: str) -> list[dict]:
    """Bir pencere için öznitelikler; Wang ve SRP'de 3F / 1F / yalnız akım modlarının üçü."""
    warnings.simplefilter("ignore")
    try:
        u = UnifiedMotorSample.load(path)
        cfg = config_for(u.dataset, u.f_line_nominal, u.load_label)
        modes = [("native", u.v)]
        if u.v is not None and u.dataset in ("wang_brb", "srp_pump"):
            modes = [("3F", u.v), ("1F", u.v[:1]), ("I_only", None)]
        out = []
        for mode, v in modes:
            f = extract(u.i, v, u.fs, cfg)
            rec = {"dataset": u.dataset, "mode": mode, "recording_id": u.recording_id, "split_group": u.split_group,
                   "fault": u.fault, "bucket": u.bucket, "severity": u.severity, "severity_label": u.severity_label,
                   "load_frac": u.load_frac, "load_label": u.load_label, "f_line_nominal": u.f_line_nominal,
                   "t0_s": u.t0_s, "duration_s": u.duration_s, **f}
            for k, a in u.aux.items():
                if k in ("CSF_torque_feedback", "CSF_Torque_ref", "torque_4k", "speed_4k"):
                    rec["aux_" + k] = float(np.mean(a))
            out.append(rec)
        return out
    except Exception as e:  # noqa: BLE001
        return [{"path": path, "error": repr(e)}]


# ======================================================================= yardımcılar
def auroc(y, s) -> float:
    from sklearn.metrics import roc_auc_score
    y, s = np.asarray(y), np.asarray(s)
    return float(roc_auc_score(y, s)) if len(set(y)) == 2 else np.nan


def boot_ci(df: pd.DataFrame, unit_col: str, n=500) -> tuple[float, float]:
    """Birim (unit) düzeyinde yeniden örnekleme ile AUROC %95 aralığı."""
    g = [(u.y.to_numpy(), u.score.to_numpy()) for _, u in df.groupby(unit_col)]
    vals = []
    for _ in range(n):
        k = RNG.integers(len(g), size=len(g))
        vals.append(auroc(np.concatenate([g[q][0] for q in k]), np.concatenate([g[q][1] for q in k])))
    vals = [v for v in vals if np.isfinite(v)]
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (np.nan, np.nan)


class MahaModel:
    def __init__(self, feats):
        self.feats = feats

    def fit(self, X: pd.DataFrame):
        from sklearn.covariance import LedoitWolf
        A = X[self.feats].to_numpy(float)
        self.med = np.nanmedian(A, axis=0)
        A = np.where(np.isfinite(A), A, self.med)
        self.mu = A.mean(axis=0)
        self.sd = np.maximum(A.std(axis=0), 1e-6 * (np.abs(self.mu) + 1e-9) + 1e-12)
        Z = (A - self.mu) / self.sd
        self.lw = LedoitWolf().fit(Z)
        return self

    def score(self, X: pd.DataFrame) -> np.ndarray:
        A = X[self.feats].to_numpy(float)
        A = np.where(np.isfinite(A), A, self.med)
        Z = (A - self.mu) / self.sd
        return self.lw.mahalanobis(Z)


def usable_feats(H: pd.DataFrame) -> list[str]:
    return [f for f in ANOM_FEATS if f in H and H[f].notna().mean() > 0.9 and H[f].std() > 0]


# ======================================================================= E1
def e1_srp_torque(F: pd.DataFrame) -> dict:
    s = F[(F.dataset == "srp_pump") & (F["mode"] == "3F")].copy()
    s = s[(s.dq_flags.astype(int) & 1) == 0]                     # duran makine hariç
    s = s[np.isfinite(s.Te) & np.isfinite(s.aux_CSF_torque_feedback)]
    x, y = s.aux_CSF_torque_feedback.to_numpy(), s.Te.to_numpy()
    A = np.vstack([x, np.ones_like(x)]).T
    (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
    r = float(np.corrcoef(x, y)[0, 1])
    # fark = c0 + c1·I² → bakır kaybı (Rs) ile sabit kayıp ayrıştırması
    I2 = (s[["I_rms_a", "I_rms_b", "I_rms_c"]] ** 2).mean(axis=1).to_numpy()
    d = y - x
    (c1, c0), *_ = np.linalg.lstsq(np.vstack([I2, np.ones_like(I2)]).T, d, rcond=None)
    p, w_e = 3, 2 * np.pi * 50.0
    Rs_est = float(c1 * w_e / (3 * p))                           # ΔT = 3·I²·Rs·p/ω_e
    # 1F modunun tork hatası (aynı pencereler)
    f1 = F[(F.dataset == "srp_pump") & (F["mode"] == "1F")].set_index("recording_id").Te
    t3 = s.set_index("recording_id").Te
    common = t3.index.intersection(f1.index)
    rel1 = ((f1.loc[common] - t3.loc[common]) / t3.loc[common]).to_numpy()
    by_cls = s.groupby("fault").apply(lambda g: pd.Series({"n": len(g), "Te": g.Te.median(),
                                                             "T_fb": g.aux_CSF_torque_feedback.median(),
                                                             "fark": (g.Te - g.aux_CSF_torque_feedback).median()}))
    return {"n": int(len(s)), "egim": float(a), "kesisim_Nm": float(b), "pearson_r": r,
            "fark_medyan_Nm": float(np.median(d)), "fark_std_Nm": float(np.std(d)),
            "kayip_ayristirma": {"c0_sabit_Nm": float(c0), "c1_Nm_per_A2": float(c1), "Rs_kestirim_ohm": Rs_est},
            "1F_tork_hatasi": {"n": int(len(rel1)), "medyan_bagil": float(np.median(rel1)),
                               "p95_mutlak_bagil": float(np.percentile(np.abs(rel1), 95))},
            "sinif": by_cls.round(3).reset_index().to_dict("records"),
            "yorum_kurali": "eğim ≈ 1 → ölçek hatası (kutup çifti, √3, birim) yok; fark sabit/I²'ye bağlı → kayıplar"}


# ======================================================================= E2
PROTO = {
    # dataset: (koşul sütunu üreteci, birim sütunu, sağlam tanımı, protokol adı)
    "paderborn": (lambda d: d.load_label, "split_group", "motor içi (aynı test düzeneği, rulman bazında ayrık)"),
    "mit_itsc": (lambda d: d.split_group.str.extract(r"(B\d+_C\d+)")[0], "recording_id", "motor içi (aynı motor, kayıt bazında ayrık)"),
    "garcia_perez": (lambda d: d.load_frac.astype(str), "recording_id", "motor içi (aynı motor, kalkış kaydı bazında ayrık)"),
    "srp_pump": (lambda d: pd.Series("tek", index=d.index), "recording_id", "motor içi (aynı düzenek, dosya bazında ayrık)"),
    "liman_c": (lambda d: d.load_frac.astype(str), "recording_id", "MOTOR GRUBU KARIŞIK (OOD): sağlam ve arızalı farklı motorlar"),
}


def e2_dataset(F: pd.DataFrame, ds: str, mode: str = "native", k=5) -> dict:
    d = F[(F.dataset == ds) & (F["mode"] == mode)].copy()
    blocked = d[(d.dq_flags.astype(int) & DQ_BLOCK) != 0]
    d = d[(d.dq_flags.astype(int) & DQ_BLOCK) == 0]
    condf, unit, proto = PROTO[ds]
    d["cond"] = condf(d).values
    d["y"] = (d.bucket != 0).astype(int)
    scored = []
    for c, g in d.groupby("cond"):
        H, Fa = g[g.y == 0], g[g.y == 1]
        hu, fu = np.array(H[unit].unique()), np.array(Fa[unit].unique())
        if len(hu) < 3 or len(fu) < 1:
            continue
        RNG.shuffle(hu); RNG.shuffle(fu)
        kk = min(k, len(hu))
        for fold in range(kk):
            te_h = set(hu[fold::kk]); te_f = set(fu[fold::kk])
            tr = H[~H[unit].isin(te_h)]
            te = pd.concat([H[H[unit].isin(te_h)], Fa[Fa[unit].isin(te_f)]])
            assert not (set(tr[unit]) & set(te[unit])), "SIZINTI: aynı birim eğitim ve testte"
            # eşik, modele girmeyen ayrılmış sağlam birimlerden (DECISIONS G5)
            tu = np.array(tr[unit].unique()); RNG.shuffle(tu); ho = set(tu[:max(1, len(tu) // 5)])
            fit, hold = tr[~tr[unit].isin(ho)], tr[tr[unit].isin(ho)]
            feats = usable_feats(fit)
            m = MahaModel(feats).fit(fit)
            thr = np.percentile(m.score(hold), 99)
            te = te.assign(score=m.score(te), thr=thr, cond=c, n_feats=len(feats))
            scored.append(te)
    if not scored:
        return {"protokol": proto, "not": "yeterli birim yok"}
    S = pd.concat(scored)
    res = {"protokol": proto, "mod": mode, "n_saglam": int((S.y == 0).sum()), "n_ariza": int((S.y == 1).sum()),
           "n_kosul": int(S.cond.nunique()), "skorlanmayan_dq": int(len(blocked)),
           "AUROC": auroc(S.y, S.score), "AUROC_CI95": boot_ci(S, unit),
           "FPR_esikte": float(((S.score > S.thr) & (S.y == 0)).sum() / max(1, (S.y == 0).sum())),
           "TPR_esikte": float(((S.score > S.thr) & (S.y == 1)).sum() / max(1, (S.y == 1).sum())),
           "oznitelik_sayisi_medyan": int(S.n_feats.median())}
    per = {}
    for fault, g in S[S.y == 1].groupby("fault"):
        sub = pd.concat([S[S.y == 0], g])
        per[fault] = {"n": int(len(g)), "AUROC": auroc(sub.y, sub.score)}
    res["ariza_turune_gore"] = per
    return res


def e2_kaist_temporal(F: pd.DataFrame) -> dict:
    """KAIST'te her yükte TEK sağlam kayıt var → ürün senaryosu: aynı motorun ilk pencereleriyle öğren,
    sonrakileri ve arıza kayıtlarını skorla (zamansal bölme; sızıntı değil, kurulum sonrası öğrenmenin aynısı)."""
    d = F[(F.dataset == "kaist") & (F["mode"] == "native")].copy()
    d["y"] = (d.bucket != 0).astype(int)
    out = []
    for load, g in d.groupby("load_label"):
        H = g[g.y == 0].sort_values("t0_s")
        ntr = int(np.ceil(0.6 * len(H)))
        tr, te_h = H.iloc[:ntr], H.iloc[ntr:]
        Fa = g[g.y == 1]
        feats = usable_feats(tr)
        if len(tr) < 3 or not feats:
            continue
        m = MahaModel(feats).fit(tr)
        te = pd.concat([te_h, Fa]).assign(score=lambda x: m.score(x), cond=load)
        out.append(te)
    if not out:
        return {"not": "yeterli sağlam pencere yok"}
    S = pd.concat(out)
    per = {f: {"n": int((S.fault == f).sum()), "AUROC": auroc(pd.concat([S[S.y == 0], g]).y, pd.concat([S[S.y == 0], g]).score)}
           for f, g in S[S.y == 1].groupby("fault")}
    return {"protokol": "motor içi ZAMANSAL (yük başına tek sağlam kayıt; ilk %60 öğrenme)", "n_saglam_test": int((S.y == 0).sum()),
            "n_ariza": int((S.y == 1).sum()), "AUROC": auroc(S.y, S.score), "ariza_turune_gore": per,
            "uyari": "sağlam test penceresi çok az (yük başına ~3); güven aralığı geniş, sonuç göstergedir"}


# ======================================================================= E3 CORAL
def coral_transform(Zt_align: np.ndarray, Zs: np.ndarray) -> tuple:
    """Hedef → kaynak: x' = (x − μt) · Ct^{-1/2} · Cs^{1/2} + μs. Az örnekte Ledoit–Wolf büzüştürme."""
    from scipy.linalg import sqrtm
    from sklearn.covariance import LedoitWolf
    Cs = LedoitWolf().fit(Zs).covariance_ + 1e-6 * np.eye(Zs.shape[1])
    Ct = LedoitWolf().fit(Zt_align).covariance_ + 1e-6 * np.eye(Zs.shape[1])
    W = np.real(np.linalg.inv(sqrtm(Ct)) @ sqrtm(Cs))
    return Zt_align.mean(axis=0), W, Zs.mean(axis=0)


def e3_coral(F: pd.DataFrame, ds: str, dom_col, unit: str, n_align_units: int) -> list[dict]:
    d = F[(F.dataset == ds) & (F["mode"] == "native")].copy()
    d = d[(d.dq_flags.astype(int) & DQ_BLOCK) == 0]
    d["dom"] = dom_col(d).values
    d["y"] = (d.bucket != 0).astype(int)
    res = []
    doms = sorted(d.dom.dropna().unique())
    for tgt in doms:
        S = d[(d.dom != tgt) & (d.y == 0)]
        T = d[d.dom == tgt]
        TH = T[T.y == 0]
        hu = np.array(TH[unit].unique()); RNG.shuffle(hu)
        if ds == "kaist":                                  # tek sağlam kayıt → zamansal hizalama/test
            TH = TH.sort_values("t0_s")
            A, testH = TH.iloc[:3], TH.iloc[3:]
        else:
            if len(hu) < n_align_units + 1:
                continue
            A = TH[TH[unit].isin(hu[:n_align_units])]; testH = TH[~TH[unit].isin(hu[:n_align_units])]
        test = pd.concat([testH, T[T.y == 1]])
        if ds != "kaist":
            assert not (set(A[unit]) & set(test[unit])), "SIZINTI: hizalama birimi testte"
        if len(test.y.unique()) < 2 or len(A) < 2:
            continue
        feats = [f for f in usable_feats(S) if A[f].notna().all()]
        src = MahaModel(feats).fit(S)
        Zs = (np.where(np.isfinite(S[feats].to_numpy(float)), S[feats].to_numpy(float), src.med) - src.mu) / src.sd

        def z(X):
            a = X[feats].to_numpy(float); a = np.where(np.isfinite(a), a, src.med); return (a - src.mu) / src.sd
        Za, Zte = z(A), z(test)
        s_none = src.lw.mahalanobis(Zte)
        s_mean = src.lw.mahalanobis(Zte - Za.mean(axis=0) + Zs.mean(axis=0))
        mt, W, ms = coral_transform(Za, Zs)
        s_coral = src.lw.mahalanobis((Zte - mt) @ W + ms)
        own = MahaModel(feats).fit(A) if len(A) > len(feats) else None
        s_own = own.score(test) if own is not None else None
        res.append({"hedef": str(tgt), "n_hizalama": int(len(A)), "n_test_saglam": int((test.y == 0).sum()),
                    "n_test_ariza": int((test.y == 1).sum()), "oznitelik": len(feats),
                    "AUROC_uyarlamasiz": auroc(test.y, s_none), "AUROC_ortalama_kaydirma": auroc(test.y, s_mean),
                    "AUROC_CORAL": auroc(test.y, s_coral),
                    "AUROC_hedefte_sifirdan": auroc(test.y, s_own) if s_own is not None else None})
    return res


# ======================================================================= E4
def e4_modes(F: pd.DataFrame) -> dict:
    out = {}
    w = F[F.dataset == "wang_brb"]
    for mode, g in w.groupby("mode"):
        h, b = g[g.bucket == 0], g[g.bucket == 3]
        out[f"wang_{mode}"] = {"BRB_lsb_db_saglam_medyan": float(h.BRB_lsb_db.median()),
                               "BRB_lsb_db_kirik_medyan": float(b.BRB_lsb_db.median()),
                               "AUROC_BRB_lsb_db": auroc(np.r_[np.zeros(len(h)), np.ones(len(b))], np.r_[h.BRB_lsb_db, b.BRB_lsb_db]),
                               "kayma_bagimsiz_oran": float((g.slip_src == 0).mean()),
                               "Te_var": bool(g.Te.notna().any()), "n": int(len(g))}
    for mode in ("3F", "1F", "I_only"):
        out[f"srp_{mode}"] = e2_dataset(F, "srp_pump", mode=mode)
    return out


def main():
    t0 = time.time()
    log("M3 başladı", time.strftime("%Y-%m-%d %H:%M:%S"))
    W = find_windows()
    with Pool(os.cpu_count() or 2) as pool:
        recs = [r for lst in pool.imap_unordered(featurize, W.path.tolist(), chunksize=8) for r in lst]
    errs = [r for r in recs if "error" in r]
    F = pd.DataFrame([r for r in recs if "error" not in r])
    F.to_parquet(OUT / "features.parquet")
    log(f"öznitelik: {len(F)} satır, {len(errs)} hata, {time.time() - t0:.0f} s"); [log(" ", e) for e in errs[:5]]
    R = {"olusturma": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "hata_sayisi": len(errs)}
    for name, fn in [("E1_srp_sanal_tork", lambda: e1_srp_torque(F)),
                     ("E2_anomali", lambda: {ds: e2_dataset(F, ds) for ds in PROTO if ds != "srp_pump"} | {"kaist": e2_kaist_temporal(F)}),
                     ("E3_coral", lambda: {
                         "kaist_yukler": e3_coral(F, "kaist", lambda d: d.load_label, "recording_id", 0),
                         "paderborn_kosullar": e3_coral(F, "paderborn", lambda d: d.load_label, "split_group", 2),
                         "mit_frekanslar": e3_coral(F, "mit_itsc", lambda d: d.split_group.str.extract(r"(B\d+)")[0], "recording_id", 5)}),
                     ("E4_modlar", lambda: e4_modes(F))]:
        try:
            R[name] = fn()
        except Exception:  # noqa: BLE001
            R[name] = {"hata": traceback.format_exc()[-1500:]}
        log(name, json.dumps(R[name], ensure_ascii=False, default=str)[:1500])
        (OUT / "m3_results.json").write_text(json.dumps(R, indent=1, ensure_ascii=False, default=str))
    log(f"BİTTİ {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
