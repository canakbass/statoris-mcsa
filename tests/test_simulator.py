"""[FİZİKSEL SİMÜLASYON] simülatörünün fiziksel tutarlılık testleri (hızlı, yerelde koşar)."""
import numpy as np
import pytest

from sim_hil.induction_motor import FAULT_BUCKET, MotorParams, Scenario, simulate

A = np.exp(2j * np.pi / 3)


def _seq_ratio(x, fs, f=50.0):
    n = np.arange(x.shape[1]); w = np.hanning(x.shape[1])
    P = [np.sum(w * xx * np.exp(-2j * np.pi * f * n / fs)) for xx in x.astype(float)]
    return abs((P[0] + A * A * P[1] + A * P[2]) / (P[0] + A * P[1] + A * A * P[2]))


def _virtual_torque(r):
    """Clarke + frekans bölgesinde (DC'siz) akı integrali + Te = 3/2·p·(ψα iβ − ψβ iα)."""
    i, v, fs, m = r["i_abc"].astype(float), r["v_abc"].astype(float), r["fs"], r["meta"]
    T = np.array([[1, -.5, -.5], [0, np.sqrt(3) / 2, -np.sqrt(3) / 2]]) * 2 / 3
    ia, ib = T @ i; va, vb = T @ v

    def integ(x):
        X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / fs); X[0] = 0
        X[1:] /= 2j * np.pi * f[1:]; return np.fft.irfft(X, len(x))
    pa, pb = integ(va - m["Rs_ohm"] * ia), integ(vb - m["Rs_ohm"] * ib)
    return 1.5 * MotorParams().pole_pairs * np.mean(pa * ib - pb * ia)


def test_rated_operating_point_is_realistic():
    r = simulate(Scenario(load_frac=1.0))
    m = r["meta"]
    i = r["i_abc"].astype(float); v = r["v_abc"].astype(float)
    P = np.mean(np.sum(v * i, 0)); S = 3 * np.sqrt(np.mean(v ** 2)) * np.sqrt(np.mean(i ** 2))
    assert 1440 < m["speed_rpm"] < 1465
    assert 12 < np.sqrt(np.mean(i ** 2)) < 16
    assert 0.83 < P / S < 0.90
    assert 0.85 < 7500 / P < 0.93  # verim


@pytest.mark.parametrize("load", [0.2, 0.5, 0.8, 1.0])
def test_virtual_torque_matches_model_up_to_core_loss(load):
    r = simulate(Scenario(load_frac=load))
    from sim_hil.induction_motor import z_input
    p = MotorParams()
    m = r["meta"]
    V1 = p.V_line_rms / np.sqrt(3)
    I1 = V1 / z_input(p, m["slip_mean"], m["Rs_ohm"])
    E = V1 - (m["Rs_ohm"] + 1j * p.Xls) * I1          # hava aralığı gerilimi
    core_loss_nm = 3 * abs(E) ** 2 / p.Rfe / p.w_sync  # bilinen sapma: tahminci demir kaybını da torka sayar
    err = _virtual_torque(r) - r["meta"]["torque_em_true_nm"]
    assert abs(err - core_loss_nm) < 0.1


def test_broken_bar_sideband_at_expected_frequency_and_level():
    fs = 8000
    r = simulate(Scenario(fault="broken_bar", severity=0.5, duration_s=8, fs=fs))
    i = r["i_abc"][0].astype(float)
    X = np.abs(np.fft.rfft(i * np.hanning(len(i)))); f = np.fft.rfftfreq(len(i), 1 / fs)
    k = np.argmin(abs(f - r["meta"]["f_lsb_hz"]))
    lvl = 20 * np.log10(X[k - 2:k + 3].max() / X.max())
    assert abs(lvl - r["meta"]["sideband_ratio_db"]) < 1.5
    h = simulate(Scenario(fault="healthy", duration_s=8, fs=fs))["i_abc"][0].astype(float)
    Xh = np.abs(np.fft.rfft(h * np.hanning(len(h))))
    assert 20 * np.log10(Xh[k - 2:k + 3].max() / Xh.max()) < lvl - 20


def test_unbalance_vs_interturn_separable_only_with_voltage():
    ub = simulate(Scenario(fault="voltage_unbalance", severity=0.5))
    it = simulate(Scenario(fault="interturn", severity=0.5))
    # ikisi de akımda negatif sıra üretir
    assert _seq_ratio(ub["i_abc"], ub["fs"]) > 0.05 and _seq_ratio(it["i_abc"], it["fs"]) > 0.03
    # ama yalnız şebeke dengesizliğinde gerilim dengesiz → 3F modda ayrılabilir
    assert _seq_ratio(ub["v_abc"], ub["fs"]) > 0.03
    assert _seq_ratio(it["v_abc"], it["fs"]) < 0.01


def test_negative_sequence_amplification_physics():
    r = simulate(Scenario(fault="voltage_unbalance", severity=0.5, load_frac=0.75))
    vuf = _seq_ratio(r["v_abc"], r["fs"]); cuf = _seq_ratio(r["i_abc"], r["fs"])
    assert 4 < cuf / vuf < 9   # Z(s)/Z(2−s) mertebesi


def test_process_faults_move_load_not_spectrum_signature():
    base = simulate(Scenario(load_frac=0.75))["meta"]
    assert simulate(Scenario(fault="dry_run", severity=0.7))["meta"]["torque_em_true_nm"] < 0.6 * base["torque_em_true_nm"]
    assert simulate(Scenario(fault="clogging", severity=0.7))["meta"]["torque_em_true_nm"] < 0.85 * base["torque_em_true_nm"]


def test_all_faults_run_and_are_labelled():
    for fault, bucket in FAULT_BUCKET.items():
        r = simulate(Scenario(fault=fault, severity=0.6, duration_s=0.5, pwm=True))
        assert r["meta"]["bucket"] == bucket
        assert r["label_tag"] == "[FİZİKSEL SİMÜLASYON]"
        assert np.all(np.isfinite(r["i_abc"])) and r["i_abc"].shape == (3, 8000)


@pytest.mark.parametrize("fault", list(FAULT_BUCKET))
def test_physical_laws_hold_for_every_fault(fault):
    """Nötrsüz motor: faz akımları toplamı 0. Enerji: giriş = mil gücü + kayıp (verim makul, kayıp pozitif)."""
    r = simulate(Scenario(fault=fault, severity=0.8, load_frac=0.7, duration_s=4, noise_rel=0, ct_gain_err=(0, 0, 0)))
    i, v, m = r["i_abc"].astype(float), r["v_abc"].astype(float), r["meta"]
    assert np.sqrt(np.mean(i.sum(0) ** 2)) < 1e-3 * np.sqrt(np.mean(i ** 2))
    eff = m["torque_em_true_nm"] * m["speed_rpm"] * 2 * np.pi / 60 / np.mean(np.sum(v * i, 0))
    assert 0.85 < eff < 0.915


def test_loose_contact_lowers_that_phase_and_raises_unbalance():
    h, c = (simulate(Scenario(fault=f, severity=1.0, noise_rel=0, ct_gain_err=(0, 0, 0))) for f in ("healthy", "loose_contact"))
    rms = lambda r: np.sqrt(np.mean(r["i_abc"].astype(float) ** 2, axis=1))  # noqa: E731
    assert rms(c)[0] < rms(h)[0] and _seq_ratio(c["i_abc"], c["fs"]) > 2 * _seq_ratio(h["i_abc"], h["fs"])
