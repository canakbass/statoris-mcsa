"""Python referansı ↔ saf C öznitelik motoru eşdeğerliği (DECISIONS J5, öznitelik başına tolerans).

C motoru `make -C firmware` ile gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic derlenir.
Girdi her iki tarafa da float32 olarak verilir (ADC benzeri); Python içeride float64 hesaplar.
"""
import glob
import shutil
import warnings

import numpy as np
import pytest

from dsp_ml.c_bridge import compare, footprint, run_c
from dsp_ml.features import FEATURE_NAMES, MotorConfig, extract
from sim_hil.induction_motor import Scenario, simulate

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None and shutil.which("cc") is None, reason="C derleyici yok")

CFG = MotorConfig(f_nom=50, pole_pairs=2, P_rated=7500, V_rated=400, I_rated=14.2, eta=0.88, rpm_rated=1455,
                  Rs=0.9, n_balls=8, ball_d=15.08, pitch_d=65.0)


def _both(i, v, fs, cfg):
    i32 = np.asarray(i, np.float32)
    v32 = None if v is None else np.asarray(v, np.float32)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        py = extract(i32.astype(np.float64), None if v32 is None else v32.astype(np.float64), fs, cfg)
    c, meta = run_c(i32, v32, fs, cfg)
    return py, c, meta


SCENARIOS = [
    dict(), dict(fault="broken_bar", severity=0.5), dict(fault="bearing_outer", severity=0.8),
    dict(fault="loose_contact", severity=0.7), dict(fault="voltage_unbalance", severity=0.5),
    dict(fault="cavitation", severity=0.8), dict(fault="harmonics", severity=0.7, pwm=True),
    dict(load_frac=0.2), dict(f_offset_hz=0.4),
]


@pytest.mark.parametrize("kw", SCENARIOS, ids=lambda k: k.get("fault", "healthy") + ("_pwm" if k.get("pwm") else ""))
@pytest.mark.parametrize("mode", ["3F", "1F", "I_only"])
def test_parity_simulator(kw, mode):
    kw = dict(kw); kw.setdefault("load_frac", 0.75)
    r = simulate(Scenario(duration_s=16.5, **kw))
    v = {"3F": r["v_abc"], "1F": r["v_abc"][:1], "I_only": None}[mode]
    py, c, _ = _both(r["i_abc"], v, r["fs"], CFG)
    assert compare(py, c) == []


def test_parity_short_record_and_low_fs():
    """1 kHz ve 4 s gibi açık veri kenar durumları."""
    r = simulate(Scenario(duration_s=4.0, fs=4096.0, load_frac=0.6))
    py, c, _ = _both(r["i_abc"], None, r["fs"], CFG)
    assert compare(py, c) == []
    r = simulate(Scenario(duration_s=9.0, fs=1000.0, load_frac=0.6))
    py, c, _ = _both(r["i_abc"], r["v_abc"], r["fs"], CFG)
    assert compare(py, c) == []


def test_parity_open_data_demo_slices():
    """Yerelde demo dilimleri varsa (data/processed/demo) her setten en fazla 3 pencere."""
    from dsp_ml.dataset_configs import config_for
    from dsp_ml.schema import UnifiedMotorSample
    paths = []
    for d in sorted(glob.glob("data/processed/demo/*")):
        paths += sorted(glob.glob(d + "/*.npz"))[:3]
    if not paths:
        pytest.skip("demo dilimleri yok")
    for p in paths:
        u = UnifiedMotorSample.load(p)
        py, c, _ = _both(u.i, u.v, u.fs, config_for(u.dataset, u.f_line_nominal, u.load_label))
        assert compare(py, c) == [], p


def test_footprint_and_order():
    fp = footprint()
    assert fp["data"] == 0                      # başlatılmış global veri yok
    assert fp["text"] < 64 * 1024               # kod < 64 KB
    r = simulate(Scenario(duration_s=16.5))
    _, c, meta = _both(r["i_abc"], r["v_abc"], r["fs"], CFG)
    assert list(c) == FEATURE_NAMES
    assert meta["workspace_bytes"] < 400 * 1024
