"""Python ↔ saf C öznitelik motoru köprüsü (eşdeğerlik testi ve demodaki "Uç Cihaz" sekmesi için)."""
from __future__ import annotations

import os
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from dsp_ml.features import FEATURE_NAMES, MotorConfig

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "firmware" / "build" / "stat_cli"
OBJ = ROOT / "firmware" / "build" / "stat_features.o"


def build(force: bool = False) -> None:
    if force or not CLI.exists():
        subprocess.run(["make", "-C", str(ROOT / "firmware"), "-s"], check=True)


def _cfg_vec(c: MotorConfig) -> list[float]:
    z = lambda x: 0.0 if x is None else float(x)  # noqa: E731  (None → 0 = bilinmiyor)
    return [c.f_nom, c.pole_pairs, z(c.P_rated), z(c.V_rated), z(c.I_rated), c.eta, z(c.rpm_rated), z(c.Rs),
            c.k_start, c.pf_locked, z(c.n_balls), z(c.ball_d), z(c.pitch_d), c.contact_deg, float(c.dol_supply)]


def run_c(i: np.ndarray, v: np.ndarray | None, fs: float, cfg: MotorConfig, f_track: float = 0.0,
          repeat: int = 1) -> tuple[dict, dict]:
    """C motorunu çalıştır. Döner: (öznitelikler, {'sure_us', 'workspace_bytes'})."""
    build()
    i32 = np.ascontiguousarray(i, np.float32)
    v32 = None if v is None else np.ascontiguousarray(v, np.float32)
    n_i, n = i32.shape
    n_v = 0 if v32 is None else v32.shape[0]
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as fh:
        fh.write(struct.pack("<4i", 0x54415453, n_i, n_v, n))
        fh.write(struct.pack("<2f", fs, f_track))
        fh.write(struct.pack("<15f", *_cfg_vec(cfg)))
        fh.write(i32.tobytes())
        if v32 is not None:
            fh.write(v32.tobytes())
        path = fh.name
    try:
        r = subprocess.run([str(CLI), path, str(repeat)], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        raise RuntimeError(f"stat_cli hata: {r.stderr.strip()}")
    feats = {}
    for line in r.stdout.splitlines():
        k, val = line.split()
        feats[k] = float(val)
    meta = {}
    for line in r.stderr.splitlines():
        k, val = line.split()
        meta[k] = float(val)
    assert list(feats) == FEATURE_NAMES, "C ve Python öznitelik sırası farklı (gen_feature_header.py çalıştırın)"
    return feats, meta


def footprint() -> dict:
    """`size` ile kod/veri boyutu + çalışma alanı (bss eşdeğeri) — bayt."""
    build()
    out = subprocess.run(["size", str(OBJ)], capture_output=True, text=True, check=True).stdout.splitlines()[1].split()
    return {"text": int(out[0]), "data": int(out[1]), "bss": int(out[2])}


# --------------------------------------------------------------------- tolerans (DECISIONS J5)
EXACT = {"slip_src", "contact_events", "dq_flags"}
DB = {"BRB_lsb_db", "BRB_usb_db", "ECC_db", "BRG_o_db", "BRG_i_db"}
HZ = {"f0", "df0", "df_slow", "BRB_f"}
ANG = {"I2_res_ang"}


def compare(py: dict, c: dict) -> list[str]:
    """Tolerans dışı öznitelikleri döndür (boş liste = eşdeğer)."""
    bad = []
    for k in FEATURE_NAMES:
        a, b = py[k], c[k]
        if np.isnan(a) or np.isnan(b):
            if not (np.isnan(a) and np.isnan(b)):
                bad.append(f"{k}: py={a} c={b} (yalnız biri NaN)")
            continue
        if k in EXACT:
            ok = a == b
        elif k in DB:
            ok = abs(a - b) <= (0.05 if a > -70 else 0.5)    # gürültü tabanında gevşek
        elif k in HZ:
            ok = abs(a - b) <= 2e-4
        elif k in ANG:
            ok = abs(np.angle(np.exp(1j * (a - b)))) <= 2e-3
        elif k == "slip":
            ok = abs(a - b) <= 1e-6
        else:
            ok = abs(a - b) <= 2e-4 * max(abs(a), abs(b)) + 1e-9
        if not ok:
            bad.append(f"{k}: py={a:.9g} c={b:.9g}")
    return bad


# --------------------------------------------------------------------- TinyML
def build_ae(q, mu, sd, feats) -> dict:
    """Modeli C'ye aktar, ae_cli'yi derle, ayak izini ölç ve firmware/build/ae_footprint.json'a yaz."""
    import json
    from dsp_ml.tinyml import export_c
    gen = ROOT / "firmware" / "build" / "gen"
    gen.mkdir(parents=True, exist_ok=True)
    export_c(q, mu, sd, feats, gen)
    fw = ROOT / "firmware"
    flags = ["-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic", "-Isrc", f"-I{gen}"]
    for src, obj in (("src/stat_tinyml.c", "build/stat_tinyml.o"), (str(gen / "tinyml_model.c"), "build/tinyml_model.o")):
        subprocess.run(["gcc", *flags, "-c", src, "-o", obj], cwd=fw, check=True)
    subprocess.run(["gcc", *flags, "tests/ae_cli.c", "build/stat_tinyml.o", "build/tinyml_model.o", "-o", "build/ae_cli", "-lm"],
                   cwd=fw, check=True)
    sz = {}
    for o in ("stat_tinyml.o", "tinyml_model.o"):
        t = subprocess.run(["size", str(fw / "build" / o)], capture_output=True, text=True, check=True).stdout.splitlines()[1].split()
        sz[o] = {"text": int(t[0]), "data": int(t[1]), "bss": int(t[2])}
    arena = 2 * 32 + 4 * 32   # stat_ae_arena_t: int8 a[32], b[32], float z[32]
    total = sum(v["text"] + v["data"] + v["bss"] for v in sz.values()) + arena
    fp = {"objects": sz, "arena_bytes": arena, "model_weights_bytes": q.nbytes_weights, "total_bytes": total,
          "features": feats, "d": q.d}
    (fw / "build" / "ae_footprint.json").write_text(json.dumps(fp, indent=1, ensure_ascii=False))
    return fp


def run_ae_c(X: np.ndarray) -> np.ndarray:
    X32 = np.ascontiguousarray(X, np.float32)
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as fh:
        fh.write(struct.pack("<2i", *X32.shape)); fh.write(X32.tobytes()); path = fh.name
    try:
        r = subprocess.run([str(ROOT / "firmware" / "build" / "ae_cli"), path], capture_output=True, text=True, check=True)
    finally:
        os.unlink(path)
    return np.array([float(x) for x in r.stdout.split()], np.float32)
