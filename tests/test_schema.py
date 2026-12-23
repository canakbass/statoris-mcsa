"""Birleşik şema ve kablolama düzeltme yardımcıları (açık veride bulunan gerçek hatalar için)."""
import numpy as np
import pytest

from dsp_ml.schema import (LABEL_SIM, UnifiedMotorSample, align_voltage_to_current, fix_polarity_3ph,
                           line_to_phase, resample_to, standardize_sequence)
from sim_hil.induction_motor import Scenario, simulate


@pytest.fixture(scope="module")
def sig():
    r = simulate(Scenario(load_frac=0.7))
    return r["i_abc"].astype(np.float64), r["v_abc"].astype(np.float64), r["fs"]


def test_sequence_acb_to_abc(sig):
    i, v, fs = sig
    i2, v2, swapped = standardize_sequence(i[[0, 2, 1]], v[[0, 2, 1]], fs)
    assert swapped and np.allclose(i2, i) and np.allclose(v2, v)
    _, _, swapped = standardize_sequence(i, v, fs)
    assert not swapped


@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 0, 1), (1, 2, 0), (0, 2, 1), (2, 1, 0), (1, 0, 2)])
@pytest.mark.parametrize("current_sign", [1, -1])
def test_wiring_recovered_without_labels(sig, perm, current_sign):
    """Wang 'Normal' klasöründeki gerilim sırası hatası + üç CT'nin birden ters takılması (denetim #9).
    Beklenen cosφ verildiğinde 60° belirsizliği çözülmeli."""
    i, v, fs = sig
    pf_expected = 0.80  # sahada: etiketteki cosφ ve I/I_anma'dan
    v_fixed, (_, sign), info = align_voltage_to_current(v[list(perm)], current_sign * i, fs, expected_pf=pf_expected)
    assert np.allclose(v_fixed, v)
    assert sign == current_sign
    assert info["phi_spread"] < 0.01 and info["pf_est"] > 0.5


def test_wiring_ambiguity_is_reported_not_hidden():
    """Tam yükte φ ≈ 30°: φ+60° adayı da fiziksel kısıtları sağlar → öncül yoksa 'belirsiz' denmeli."""
    r = simulate(Scenario(load_frac=1.0))
    i, v, fs = r["i_abc"].astype(np.float64), r["v_abc"].astype(np.float64), r["fs"]
    _, _, info = align_voltage_to_current(v, -i, fs)
    assert info["ambiguous"] and info["n_valid_candidates"] >= 2


@pytest.mark.parametrize("signs", [(1, -1, 1), (1, 1, -1), (1, -1, -1)])
def test_ct_polarity_fixed(sig, signs):
    """MIT setindeki ters takılı sensör durumu."""
    i, _, fs = sig
    fixed, _ = fix_polarity_3ph(i * np.array(signs)[:, None], fs)
    assert np.allclose(fixed, i)


def test_line_to_phase_three_wire(sig):
    _, v, _ = sig
    vp = line_to_phase(v[0] - v[1], v[1] - v[2])
    v0 = v - v.mean(axis=0)  # sıfır bileşen 3 telli ölçümde görünmez
    assert np.allclose(vp, v0, atol=1e-3 * np.abs(v).max())


def test_save_load_roundtrip_int16(tmp_path, sig):
    i, v, fs = sig
    u = UnifiedMotorSample(dataset="sim", label_tag=LABEL_SIM, recording_id="r", split_group="g", fs=fs,
                           i=i, i_names=list("abc"), i_measured=[True] * 3, v=v, v_names=list("abc"),
                           v_source="phase", fault="broken_bar", bucket=3, notes=["deneme"])
    u.save(tmp_path / "x.npz", int16=True)
    w = UnifiedMotorSample.load(tmp_path / "x.npz")
    assert np.max(np.abs(w.i - i)) / np.max(np.abs(i)) < 1e-4
    assert (w.fault, w.bucket, w.notes, w.fs) == ("broken_bar", 3, ["deneme"], fs)


def test_resample_preserves_frequency():
    fs_in = 50000.0
    x = np.sin(2 * np.pi * 60 * np.arange(int(fs_in)) / fs_in)[None]
    y, fs_out = resample_to(x, fs_in)
    assert fs_out == 16000.0
    f = np.fft.rfftfreq(y.shape[1], 1 / fs_out)
    assert abs(f[np.argmax(np.abs(np.fft.rfft(y[0])))] - 60) < 1.5


@pytest.mark.parametrize("perm", [(1, 2, 0), (2, 0, 1)])
def test_cyclic_permutation_not_chosen_arbitrarily(perm):
    """Regresyon (M1, Wang r3b/r4b torque10): döngüsel permütasyonların hepsi aynı açı yayılımını verir;
    eski ölçüt aralarında rastgele seçip cosφ ≈ 0,15 buluyordu. Q > 0 ve P > 0 kısıtı doğru olanı seçmeli."""
    r = simulate(Scenario(load_frac=0.3))
    i, v, fs = r["i_abc"].astype(np.float64), r["v_abc"].astype(np.float64), r["fs"]
    v_fixed, (_, sign), info = align_voltage_to_current(v[list(perm)], i, fs)
    assert np.allclose(v_fixed, v) and sign == 1
    assert not info["ambiguous"] and info["pf_est"] > 0.5
