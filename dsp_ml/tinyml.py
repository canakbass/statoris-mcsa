"""TinyML otomatik kodlayıcı: eğitim (NumPy), INT8 nicemleme, bit-eşdeğer Python çıkarımı ve C dışa aktarımı.

Mimari: d → 12 → 6 → 12 → d (gizli katmanlar ReLU, çıkış doğrusal). Girdi: standartlaştırılmış öznitelikler.
Skor: yeniden kurma hatası (MSE). Nicemleme TFLite tarzı: int8 ağırlık/aktivasyon, int32 sapma,
yeniden ölçekleme sabit noktalı (M0 · 2^-shift) → Python ve C sonucu BİT DÜZEYİNDE aynı.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

HIDDEN = (12, 6, 12)


# ---------------------------------------------------------------- eğitim (float)
def train_ae(Z: np.ndarray, epochs: int = 3000, lr: float = 3e-3, l2: float = 1e-4, seed: int = 0) -> list[tuple]:
    rng = np.random.default_rng(seed)
    dims = [Z.shape[1], *HIDDEN, Z.shape[1]]
    P = [(rng.normal(0, np.sqrt(2.0 / a), (b, a)), np.zeros(b)) for a, b in zip(dims[:-1], dims[1:])]
    m = [(np.zeros_like(W), np.zeros_like(b)) for W, b in P]
    v = [(np.zeros_like(W), np.zeros_like(b)) for W, b in P]
    for t in range(1, epochs + 1):
        acts = [Z]
        for li, (W, b) in enumerate(P):
            h = acts[-1] @ W.T + b
            acts.append(np.maximum(h, 0) if li < len(P) - 1 else h)
        g = 2 * (acts[-1] - Z) / Z.size
        for li in range(len(P) - 1, -1, -1):
            W, b = P[li]
            gW = g.T @ acts[li] + l2 * W; gb = g.sum(axis=0)
            if li > 0:
                g = (g @ W) * (acts[li] > 0)
            for k, gr in ((0, gW), (1, gb)):
                mm = 0.9 * m[li][k] + 0.1 * gr; vv = 0.999 * v[li][k] + 0.001 * gr * gr
                m[li] = (mm, m[li][1]) if k == 0 else (m[li][0], mm)
                v[li] = (vv, v[li][1]) if k == 0 else (v[li][0], vv)
                step = lr * (mm / (1 - 0.9 ** t)) / (np.sqrt(vv / (1 - 0.999 ** t)) + 1e-8)
                P[li] = (P[li][0] - step, P[li][1]) if k == 0 else (P[li][0], P[li][1] - step)
    return P


def float_score(P, Z: np.ndarray) -> np.ndarray:
    h = Z
    for li, (W, b) in enumerate(P):
        h = h @ W.T + b
        if li < len(P) - 1:
            h = np.maximum(h, 0)
    return np.mean((h - Z) ** 2, axis=1)


# ---------------------------------------------------------------- INT8 nicemleme
def quant_multiplier(real: float) -> tuple[int, int]:
    """real ≈ M0 · 2^-shift, M0 ∈ [2^30, 2^31)."""
    if real <= 0:
        return 0, 0
    shift = 0
    while real < 0.5:
        real *= 2; shift += 1
    while real >= 1.0:
        real /= 2; shift -= 1
    M0 = int(round(real * (1 << 31)))
    if M0 == 1 << 31:
        M0 //= 2; shift -= 1
    return M0, shift + 31


def rshift_round(x: np.ndarray, sh: int) -> np.ndarray:
    """Sıfırdan uzağa yuvarlamalı sağa kaydırma (C'deki stat_rshift_round ile aynı)."""
    x = np.asarray(x, np.int64)
    half = np.int64(1) << np.int64(sh - 1)
    return np.where(x >= 0, (x + half) >> sh, -((-x + half) >> sh))


@dataclass
class QModel:
    d: int
    s_in: float
    layers: list            # [(W_q int8 (out,in), b_q int32, M0, shift, s_out, relu)]
    s_out_last: float

    @property
    def nbytes_weights(self) -> int:
        return sum(W.size + b.size * 4 + 8 for W, b, *_ in self.layers) + 8


def quantize(P, Zcal: np.ndarray) -> QModel:
    s_in = float(np.max(np.abs(Zcal))) / 127.0
    acts = [Zcal]
    for li, (W, b) in enumerate(P):
        h = acts[-1] @ W.T + b
        acts.append(np.maximum(h, 0) if li < len(P) - 1 else h)
    layers, s_prev = [], s_in
    for li, (W, b) in enumerate(P):
        s_w = float(np.max(np.abs(W))) / 127.0
        Wq = np.clip(np.round(W / s_w), -127, 127).astype(np.int8)
        bq = np.round(b / (s_prev * s_w)).astype(np.int32)
        s_out = max(float(np.max(np.abs(acts[li + 1]))), 1e-12) / 127.0
        M0, sh = quant_multiplier(s_prev * s_w / s_out)
        layers.append((Wq, bq, M0, sh, s_out, li < len(P) - 1))
        s_prev = s_out
    return QModel(d=Zcal.shape[1], s_in=s_in, layers=layers, s_out_last=s_prev)


def int8_score(q: QModel, X: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """C (stat_ae_score) ile bit-eşdeğer çıkarım. X: HAM öznitelikler; standartlaştırma float32'de, C ile aynı sırada."""
    X32 = np.asarray(X, np.float32)
    Z32 = np.where(np.isfinite(X32), (X32 - np.asarray(mu, np.float32)) / np.asarray(sd, np.float32), np.float32(0))
    Z32 = Z32.astype(np.float32)
    x = np.clip(np.floor(Z32 / np.float32(q.s_in) + np.float32(0.5)), -127, 127).astype(np.int64)
    for Wq, bq, M0, sh, _, relu in q.layers:
        acc = x @ Wq.astype(np.int64).T + bq.astype(np.int64)
        y = rshift_round(acc * np.int64(M0), sh)
        x = np.clip(y, 0 if relu else -127, 127)
    rec = x.astype(np.float32) * np.float32(q.s_out_last)
    e = (rec - Z32).astype(np.float64)
    err = np.zeros(len(e))
    for i in range(q.d):                       # C ile aynı SIRALI toplama (np.sum çiftli toplar → 1 ULP fark)
        err += e[:, i] * e[:, i]
    return (err / q.d).astype(np.float32)


# ---------------------------------------------------------------- C dışa aktarımı
def export_c(q: QModel, mu: np.ndarray, sd: np.ndarray, feats: list[str], out_dir: Path, name: str = "tinyml_model") -> None:
    out_dir = Path(out_dir)
    L = [f"/* OTOMATİK ÜRETİLDİ: dsp_ml/tinyml.py — elle düzenlemeyin. Öznitelikler: {', '.join(feats)} */",
         f'#include "{name}.h"', ""]
    for li, (Wq, bq, M0, sh, s_out, relu) in enumerate(q.layers):
        L.append(f"static const int8_t W{li}[{Wq.size}] = {{{', '.join(map(str, Wq.ravel().tolist()))}}};")
        L.append(f"static const int32_t B{li}[{bq.size}] = {{{', '.join(map(str, bq.tolist()))}}};")
    f32 = lambda x: f"{float(np.float32(x)):.9g}f"   # noqa: E731  önce float32'ye yuvarla (çift yuvarlama → 1 ULP fark)
    L.append(f"static const float MU[{q.d}] = {{{', '.join(f32(x) for x in mu)}}};")
    L.append(f"static const float SD[{q.d}] = {{{', '.join(f32(x) for x in sd)}}};")
    L.append(f"const stat_ae_layer_t {name.upper()}_LAYERS[{len(q.layers)}] = {{")
    for li, (Wq, bq, M0, sh, s_out, relu) in enumerate(q.layers):
        L.append(f"    {{W{li}, B{li}, {Wq.shape[1]}, {Wq.shape[0]}, {M0}, {sh}, {1 if relu else 0}}},")
    L.append("};")
    L.append(f"const stat_ae_model_t {name.upper()} = {{{q.d}, {len(q.layers)}, {f32(q.s_in)}, {f32(q.s_out_last)}, "
             f"MU, SD, {name.upper()}_LAYERS}};")
    (out_dir / f"{name}.c").write_text("\n".join(L) + "\n")
    (out_dir / f"{name}.h").write_text(f'#ifndef {name.upper()}_H\n#define {name.upper()}_H\n#include "stat_tinyml.h"\n'
                                       f"extern const stat_ae_model_t {name.upper()};\n#endif\n")


def qmodel_to_dict(q: QModel) -> dict:
    return {"d": q.d, "s_in": q.s_in, "s_out_last": q.s_out_last,
            "layers": [[W.tolist(), b.tolist(), M0, sh, s, bool(r)] for W, b, M0, sh, s, r in q.layers]}


def qmodel_from_dict(a: dict) -> QModel:
    return QModel(a["d"], a["s_in"], [(np.array(W, np.int8), np.array(b, np.int32), M0, sh, s, r) for W, b, M0, sh, s, r in a["layers"]], a["s_out_last"])
