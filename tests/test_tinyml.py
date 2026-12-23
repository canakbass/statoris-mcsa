"""TinyML otomatik kodlayıcı: INT8 Python çıkarımı ↔ C çıkarımı BİT DÜZEYİNDE aynı; ayak izi < 100 KB."""
import numpy as np

from dsp_ml.c_bridge import build_ae, run_ae_c
from dsp_ml.tinyml import float_score, int8_score, quantize, train_ae


def _data(n=400, d=14, seed=1):
    """Aynı 'motor' (sabit karışım matrisi ve ofset), farklı örnekler (seed)."""
    g = np.random.default_rng(0)
    A, off = g.normal(size=(d, 4)), g.normal(size=d) * 3
    rng = np.random.default_rng(seed)
    return rng.normal(size=(n, 4)) @ A.T + 0.05 * rng.normal(size=(n, d)) + off


def test_int8_matches_c_bitexact_and_detects_anomaly():
    X = _data()
    mu, sd = X.mean(0), X.std(0)
    Z = (X - mu) / sd
    P = train_ae(Z, epochs=800)
    q = quantize(P, Z)
    fp = build_ae(q, mu, sd, [f"f{k}" for k in range(X.shape[1])])
    Xt = np.vstack([_data(50, seed=2), _data(50, seed=2) + np.r_[np.zeros(13), 4.0]])   # 2. yarı: tek öznitelikte sapma
    Xt[3, 5] = np.nan
    s_py = int8_score(q, Xt, mu, sd)
    s_c = run_ae_c(Xt)
    assert np.array_equal(s_py, s_c), np.max(np.abs(s_py - s_c))
    assert np.median(s_py[50:]) > 3 * np.median(s_py[:50])        # sapma yakalanıyor
    zf = float_score(P, (Xt[:50] - mu) / sd)
    assert abs(np.median(s_py[:50]) - np.median(zf[np.isfinite(zf)])) < 0.5 * np.median(zf[np.isfinite(zf)]) + 0.05
    assert fp["total_bytes"] < 100 * 1024
