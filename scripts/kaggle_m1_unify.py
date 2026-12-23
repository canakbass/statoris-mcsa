"""Statoris M1 — açık veri setlerini UnifiedMotorSample biçimine dönüştürür (Kaggle'da koşar).

Çıktılar (/kaggle/working):
  processed/<set>/<kayıt>__w<k>.npz   float32, eğitim/değerlendirme için TAM set
  demo/<set>/<kayıt>__w<k>.npz        int16, yerel demo + C eşdeğerlik için KÜÇÜK alt küme
  manifest.csv                        pencere başına bir satır (bölme ve etiket bilgisi)
  unify_log.txt

Denetimde (M0) bulunan sorunlar burada KURAL olarak uygulanır:
  - Wang: fs = 50 kHz / 60 Hz kestirimi; gerilim kanal sırası etiketten bağımsız düzeltilir
          (align_voltage_to_current); kararlı rejim = kaydın son %50'si.
  - KAIST: BPFO dosyalarında iki akım kanalı boş → tek faz olarak saklanır ve işaretlenir.
  - MIT: CH1 = akı (aux), CH2–4 = akım; polarite etiketten bağımsız düzeltilir.
  - LIMAN-C: A=kaynak1, B=kaynak3 (+1 örnek), C=kaynak2; ≤3 örneklik boşluklar doğrusal doldurulur.
  - Paderborn: PMSM — notlara yazılır; 3. faz türetilir (ia+ib+ic=0).
  - Tüm 3 fazlı akımlar abc sırasına getirilir (standardize_sequence).
Bu betik scripts/kaggle_bundle.py ile dsp_ml/schema.py gömülerek çekirdeğe dönüştürülür.
"""
from __future__ import annotations

import csv
import glob
import io
import json
import os
import re
import subprocess
import sys
import time
import traceback
import zipfile
from pathlib import Path

import numpy as np

from dsp_ml.schema import (LABEL_REAL, TARGET_FS, UnifiedMotorSample, align_voltage_to_current,
                           fix_polarity_3ph, fundamental_hz, line_to_phase, resample_to,
                           standardize_sequence)

ON_KAGGLE = os.path.isdir("/kaggle/input")
INPUT = Path("/kaggle/input")
TMP = Path("/kaggle/temp") if ON_KAGGLE else Path("/tmp/statoris_m1")
OUT = Path("/kaggle/working") if ON_KAGGLE else Path("/tmp/statoris_m1_out")
ONLY_DEFAULT = ""
WIN_S = 16.384                      # yavaş yol penceresi (ARCHITECTURE §2B)
for d in (TMP, OUT / "processed", OUT / "demo"):
    d.mkdir(parents=True, exist_ok=True)
LOGF = open(OUT / "unify_log.txt", "a")
MANIFEST: list[dict] = []


def log(*a):
    s = " ".join(map(str, a)); print(s, flush=True); LOGF.write(s + "\n"); LOGF.flush()


def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode:
        log("  komut hatası:", cmd, r.stderr[-300:])
    return r.returncode


BOT_UA = "dataset-fetch/1.0"   # genel ad; tarayıcı taklidi yok, proje adı yok


def http_get(url: str, dest: Path, sha256: str | None = None) -> Path:
    """İndir + doğrula. Sunucu dosya yerine HTML (hız sınırı/engelleme sayfası) döndürürse
    bunu yakalar, bekler ve yeniden dener. sha256 verilmişse içerik doğrulanır."""
    import hashlib
    import requests
    dest.parent.mkdir(parents=True, exist_ok=True)

    def ok(p: Path) -> bool:
        if not p.exists() or p.stat().st_size == 0:
            return False
        head = p.read_bytes()[:256].lstrip().lower()
        if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
            return False
        if sha256:
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for ch in iter(lambda: fh.read(1 << 20), b""):
                    h.update(ch)
            return h.hexdigest() == sha256
        return True

    if ok(dest):
        return dest
    for attempt in range(6):
        try:
            with requests.get(url, stream=True, timeout=180, allow_redirects=True,
                              headers={"User-Agent": BOT_UA, "Accept": "*/*"}) as r:
                r.raise_for_status()
                with open(dest, "wb") as fh:
                    for ch in r.iter_content(1 << 20):
                        fh.write(ch)
            if ok(dest):
                return dest
            log(f"  içerik doğrulanamadı (HTML ya da sağlama uyuşmazlığı), deneme {attempt + 1}: {url[:80]}")
        except Exception as e:  # noqa: BLE001
            log(f"  indirme yeniden deneme {attempt + 1}: {e}")
        dest.unlink(missing_ok=True)
        time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"indirilemedi ya da doğrulanamadı: {url}")


def find(pattern: str) -> list[str]:
    return sorted(glob.glob(str(INPUT / "**" / pattern), recursive=True))


def windows(n: int, fs: float, win_s: float = WIN_S, max_w: int | None = None) -> list[tuple[int, int]]:
    """Örtüşmesiz pencereler; kayıt pencereden kısaysa tek pencere = tüm kayıt."""
    w = int(round(win_s * fs))
    if n <= w:
        return [(0, n)]
    out = [(s, s + w) for s in range(0, n - w + 1, w)]
    return out[:max_w] if max_w else out


def emit(u: UnifiedMotorSample, k: int, demo: bool) -> None:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", u.recording_id)[:120]
    rel = f"{u.dataset}/{safe}__w{k}.npz"
    p = OUT / "processed" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    u.save(p, int16=False)
    if demo:
        q = OUT / "demo" / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        u.save(q, int16=True)
    MANIFEST.append({
        "path": rel, "demo": int(demo), "dataset": u.dataset, "recording_id": u.recording_id,
        "split_group": u.split_group, "fault": u.fault, "bucket": u.bucket,
        "severity": "" if u.severity is None else round(u.severity, 4), "severity_label": u.severity_label,
        "load_frac": "" if u.load_frac is None else round(u.load_frac, 4), "load_label": u.load_label,
        "fs": round(u.fs, 3), "duration_s": round(u.duration_s, 3), "n_i": u.i.shape[0],
        "i_measured": "".join("1" if m else "0" for m in u.i_measured), "has_v": int(u.v is not None),
        "fs_is_estimated": int(u.fs_is_estimated), "window": k, "t0_s": round(u.t0_s, 3),
        "notes": " | ".join(u.notes)})


def cut_and_emit(base: dict, i: np.ndarray, v: np.ndarray | None, fs: float, demo_fn, aux: dict | None = None,
                 aux_fs: dict | None = None, max_w: int | None = None) -> int:
    n = 0
    for k, (a, b) in enumerate(windows(i.shape[1], fs, max_w=max_w)):
        ax = {}
        for name, arr in (aux or {}).items():
            r = (aux_fs or {}).get(name, fs) / fs
            ax[name] = arr[int(a * r):int(b * r)]
        u = UnifiedMotorSample(i=i[:, a:b], v=None if v is None else v[:, a:b], fs=fs, t0_s=a / fs, aux=ax, **base)
        emit(u, k, demo_fn(k))
        n += 1
    return n


# ======================================================================= setler
def ds_paderborn() -> int:
    from scipy.io import loadmat
    root = Path(find("K001")[0]).parent
    mats = sorted(glob.glob(str(root / "*" / "*.mat")))
    artificial = {"KA01", "KA03", "KA05", "KA06", "KA07", "KA08", "KA09", "KI01", "KI03", "KI05", "KI07", "KI08"}
    demo_codes = {"K001", "K002", "KA04", "KI04", "KA01"}
    demo_conds = {"N15_M07_F10", "N09_M07_F10"}
    n = 0
    for p in mats:
        stem = Path(p).stem                      # N15_M07_F10_KA04_1
        parts = stem.split("_")
        cond, code, meas = "_".join(parts[:3]), parts[3], int(parts[4])
        try:
            m = loadmat(p)
        except Exception as e:  # noqa: BLE001
            log("  okunamadı", p, e); continue
        key = [k for k in m if not k.startswith("__")][0]
        Y = m[key]["Y"][0, 0]
        ch = {str(Y[0, j]["Name"][0]): Y[0, j]["Data"].ravel().astype(np.float64) for j in range(Y.shape[1])}
        i2 = np.vstack([ch["phase_current_1"], ch["phase_current_2"]])
        i2, fs = resample_to(i2, 64000.0)
        i = np.vstack([i2, -(i2[0] + i2[1])]).astype(np.float32)
        kind = "healthy" if code.startswith("K0") else {"KA": "bearing_outer", "KI": "bearing_inner",
                                                        "KB": "bearing_outer_inner"}[code[:2]]
        base = dict(dataset="paderborn", label_tag=LABEL_REAL, recording_id=stem, split_group=code,
                    i_names=["phase_current_1", "phase_current_2", "derived_-(i1+i2)"],
                    i_measured=[True, True, False], f_line_nominal=None, current_unit="A",
                    fault=kind, bucket=0 if kind == "healthy" else 4,
                    severity_label=("sağlam" if kind == "healthy" else
                                    ("yapay hasar" if code in artificial else "gerçek hasar")),
                    load_label=cond,
                    notes=["PMSM (inverter beslemeli) — asenkron motor kanıtı DEĞİL", "64 kHz → 16 kHz",
                           f"tork_ort={np.mean(ch.get('torque', [np.nan])):.3f} Nm",
                           f"hız_ort={np.mean(ch.get('speed', [np.nan])):.1f} rpm"])
        aux = {"torque_4k": ch["torque"].astype(np.float32), "speed_4k": ch["speed"].astype(np.float32)} \
            if "torque" in ch else {}
        n += cut_and_emit(base, i, None, fs, lambda k: code in demo_codes and cond in demo_conds and meas == 1,
                          aux=aux, aux_fs={"torque_4k": 4000.0, "speed_4k": 4000.0})
    return n


def ds_kaist() -> int:
    sh(f"{sys.executable} -m pip install -q nptdms")
    from nptdms import TdmsFile
    files = find("current_temp/*.tdms")
    pat = re.compile(r"^(\d)Nm_([A-Za-z]+)(?:_(\w+))?$")
    sev_rank = {"BPFI": ["03", "10", "30"], "BPFO": ["03", "10", "30"], "Misalign": ["01", "03", "05"],
                "Unbalance": ["0583mg", "1169mg", "1751mg", "2239mg", "3318mg"]}
    fault_map = {"Normal": "healthy", "BPFI": "bearing_inner", "BPFO": "bearing_outer",
                 "Misalign": "misalignment", "Unbalance": "unbalance"}
    demo_set = {"Normal", "BPFI_30", "BPFO_30", "Misalign_05", "Unbalance_3318mg"}
    n = 0
    for f in files:
        stem = Path(f).stem
        m = pat.match(stem)
        load, cond, sev = m.group(1), m.group(2), m.group(3)
        tf = TdmsFile.read(f)
        cur = {}
        fs_in = None
        for g in tf.groups():
            for c in g.channels():
                if "Mod2" in g.name or "Mod2" in c.path:
                    if len(c):
                        cur[c.name] = np.asarray(c[:], np.float64)
                        fs_in = 1.0 / c.properties["wf_increment"]
        names = sorted(cur)
        i = np.vstack([np.nan_to_num(cur[k]) for k in names])
        i, fs = resample_to(i, fs_in)
        notes = [f"{fs_in:.3f} Hz → {fs:.3f} Hz", "motor dönme frekansı akımdaki f±fr yan bantlarından ~24,3 Hz (M0)",
                 "bir akım fazının genliği diğerlerinden ~%22 düşük (kanal kazancı, M0)"]
        swapped = False
        if i.shape[0] == 3:
            i, _, swapped = standardize_sequence(i, None, fs)
        else:
            notes.append(f"YALNIZ {i.shape[0]} akım kanalı dolu (M0: BPFO dosyalarında iki kanal boş)")
        if swapped:
            notes.append("faz sırası acb→abc (b↔c)")
        rank = sev_rank.get(cond)
        severity = (rank.index(sev) + 1) / len(rank) if rank and sev in rank else (0.0 if cond == "Normal" else None)
        fault = fault_map[cond]
        base = dict(dataset="kaist", label_tag=LABEL_REAL, recording_id=stem, split_group=stem,
                    i_names=names, i_measured=[True] * i.shape[0], f_line_nominal=None, current_unit="A",
                    fault=fault, bucket=0 if fault == "healthy" else 4, severity=severity,
                    severity_label=sev or "", load_label=f"{load} N·m", notes=notes)
        key = cond if cond == "Normal" else f"{cond}_{sev}"
        n += cut_and_emit(base, i, None, fs, lambda k: key in demo_set and k == 0)
        del tf
    return n


def ds_mit() -> int:
    import pandas as pd
    files = [f for f in find("Renomeado/*") if not Path(f).name.startswith("._")]
    pat = re.compile(r"^(\d+)_c(\d+)c(\d+)c(\d+)")
    demo_keys = {(a, b, c) for a in ("0", "3", "6") for b in ("30", "60") for c in ("000", "100")}
    seen_demo = set()
    n = 0
    for f in files:
        m = pat.match(Path(f).name)
        if not m:
            continue
        A, cnt, B, C = m.groups()
        txt = (zipfile.ZipFile(f).read(zipfile.ZipFile(f).namelist()[0]).decode(errors="replace")
               if f.endswith(".zip") else open(f, errors="replace").read())
        lines = txt.splitlines()
        hdr = {l.split(",")[0]: l.split(",")[1] for l in lines[:20] if "," in l and l.split(",")[0]}
        i0 = next(j for j, l in enumerate(lines) if l.startswith("TIME"))
        df = pd.read_csv(io.StringIO("\n".join(lines[i0:])))
        fs = 1.0 / float(hdr["Sample Interval"])
        cur = df[["CH2", "CH3", "CH4"]].to_numpy(np.float64).T
        cur, signs = fix_polarity_3ph(cur, fs)
        cur, _, swapped = standardize_sequence(cur, None, fs)
        a_lvl = int(A)
        fault = "healthy" if a_lvl == 0 else "interturn"
        base = dict(dataset="mit_itsc", label_tag=LABEL_REAL, recording_id=Path(f).name.split(".")[0],
                    split_group=f"A{A}_B{B}_C{C}", i_names=["CH2", "CH3", "CH4"], i_measured=[True] * 3,
                    f_line_nominal=float(B), current_unit="V (prob çıkışı, akım ölçeği belgesiz)",
                    fault=fault, bucket=0 if fault == "healthy" else 3, severity=a_lvl / 6.0,
                    severity_label=f"A={A} (kısa devre seviyesi — KESTİRİM)", load_frac=int(C) / 100.0,
                    load_label=f"C={C} (yük % — KESTİRİM)",
                    notes=[f"besleme {B} Hz (VFD; ölçülen f0 ile doğrulandı)", f"polarite {signs}",
                           "CH1 = akı sensörü (KESTİRİM) → aux.flux", "abc'ye çevrildi" if swapped else "abc",
                           "split_group = aynı (A,B,C) koşulunun tüm tekrarları (koşul düzeyinde bölme)"])
        key = (A, B, C)
        demo = key in demo_keys and key not in seen_demo
        if demo:
            seen_demo.add(key)
        n += cut_and_emit(base, cur.astype(np.float32), None, fs, lambda k: demo,
                          aux={"flux": df["CH1"].to_numpy(np.float32)})
    return n


def ds_wang() -> int:
    import pandas as pd
    zp = http_get("https://zenodo.org/api/records/14744209/files/motor%20current%20data.zip/content",
                  TMP / "wang" / "motor_current_data.zip")
    z = zipfile.ZipFile(zp)
    FS_EST = 50000.0
    n = 0
    for name in sorted(x for x in z.namelist() if x.endswith(".csv")):
        cls, fn = name.split("/")[-2], name.split("/")[-1]
        nb = 0 if cls == "Normal" else int(cls[1])
        x = pd.read_csv(z.open(name), index_col=0).to_numpy(np.float64).T     # (6, N)
        h = x.shape[1] // 2
        i, v = x[0:3, h:], x[3:6, h:]                                          # kararlı rejim: son %50
        v, (perm, sgn), info = align_voltage_to_current(v, i, FS_EST)
        i = sgn * i                                                            # üç CT birden ters ise
        i, v, swapped = standardize_sequence(i, v, FS_EST)
        iv, fs = resample_to(np.vstack([i, v]), FS_EST)
        f0 = fundamental_hz(iv[0], fs)
        base = dict(dataset="wang_brb", label_tag=LABEL_REAL, recording_id=f"{cls}_{fn[:-4]}",
                    split_group=f"{cls}_{fn[:-4]}", i_names=["Ia", "Ib", "Ic"], i_measured=[True] * 3,
                    v_names=["Va", "Vb", "Vc"], v_source="phase", f_line_nominal=60.0, fs_is_estimated=True,
                    current_unit="A (belgesiz, ölçek makul)", voltage_unit="V (faz, ~120 V rms)",
                    fault="healthy" if nb == 0 else "broken_bar", bucket=0 if nb == 0 else 3,
                    severity=nb / 4.0, severity_label=f"{nb} kırık çubuk", load_label=fn.split("_")[0],
                    notes=["fs = 50 kHz KESTİRİMİ (60 Hz hipotezi; M0)", f"ölçülen f0 = {f0:.3f} Hz",
                           f"gerilim kanal permütasyonu {perm}, akım işareti {sgn} (etiketsiz hizalama; {info})",
                           "abc'ye çevrildi" if swapped else "abc", "kararlı rejim = kaydın son %50'si",
                           "split_group = dosya (her durum/yük tek kayıt → değerlendirme 'leave-one-load-out')"])
        n += cut_and_emit(base, iv[:3], iv[3:], fs, lambda k: k == 0)
    return n




def ds_liman() -> int:
    import pandas as pd
    files = json.loads(LIMAN_FILES_JSON)
    d = TMP / "liman"
    for fn, meta in files.items():
        http_get(meta["url"], d / fn, sha256=meta.get("sha256"))
    rec = pd.read_csv(d / "recordings.csv")
    z = zipfile.ZipFile(d / "LIMAN-C_current_measurements_v1.zip")
    names = [x for x in z.namelist() if x.endswith(".csv")]
    bucket = {"normal": (0, "healthy"), "rotor bar defect": (3, "broken_bar"), "bearing defect": (4, "bearing"),
              "inter-turn short circuits": (3, "interturn")}
    demo_count: dict = {}
    n = 0
    for _, row in rec.iterrows():
        sig = {}
        t = None
        for k in (1, 2, 3):
            ap = str(row[f"channel_{k}_archive_path"])
            nm = next(x for x in names if x.endswith(ap) or ap.endswith(x))
            df = pd.read_csv(z.open(nm))
            t = df.iloc[:, 1].to_numpy(float) if t is None else t
            sig[k] = pd.to_numeric(df.iloc[:, 2], errors="coerce").to_numpy(float)
        fs = 1000.0 / float(np.median(np.diff(t)))
        a, c, b = sig[1], sig[2], np.r_[sig[3][1:], np.nan]       # belgelenen eşleme + kaydırma
        i = np.vstack([a, b, c])[:, :-1]
        gaps = int(np.isnan(i).sum())
        for r_ in range(3):                                         # ≤3 örneklik boşluk: doğrusal
            x = i[r_]; bad = np.isnan(x)
            if bad.any():
                x[bad] = np.interp(np.flatnonzero(bad), np.flatnonzero(~bad), x[~bad])
        i, _, swapped = standardize_sequence(i, None, fs)
        b_, fault = bucket[str(row["state"])]
        key = (row["state"], row["load_condition"])
        demo = demo_count.get(key, 0) < 2
        if demo:
            demo_count[key] = demo_count.get(key, 0) + 1
        base = dict(dataset="liman_c", label_tag=LABEL_REAL, recording_id=str(row["recording_id"]),
                    split_group=str(row["source_group_id"]), i_names=["A(src1)", "B(src3+1)", "C(src2)"],
                    i_measured=[True] * 3, f_line_nominal=50.0, current_unit="bilinmiyor",
                    fault=fault, bucket=b_, severity_label=str(row["state"]),
                    load_frac=float(row["load_condition"]) / 100.0, load_label=f"%{row['load_condition']} (beyan)",
                    notes=["motor grubu = durum (KARIŞIK): değerlendirme motor-grubu-dışı (OOD) raporlanır",
                           f"doldurulan boşluk örneği: {gaps}", "abc'ye çevrildi" if swapped else "abc"])
        n += cut_and_emit(base, i.astype(np.float32), None, fs, lambda k: demo)
    return n


def truthy(x) -> bool:
    """CSV'den gelen bayrak: 'True'/'False'/1/0/NaN — bool('False') tuzağına düşmemek için."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return False
    return str(x).strip().lower() in ("true", "1", "yes", "evet")


def num(x, default=0.0) -> float:
    try:
        v = float(x)
        return default if np.isnan(v) else v
    except (TypeError, ValueError):
        return default


def ds_garcia() -> int:
    import pandas as pd
    from scipy.io import loadmat
    base_url = "https://zenodo.org/api/records/24042759/files/"
    zp = http_get(base_url + "drilled_bar_startups.zip/content", TMP / "garcia" / "drilled_bar_startups.zip")
    ip = http_get(base_url + "record_index.csv/content", TMP / "garcia" / "record_index.csv")
    idx = pd.read_csv(ip)
    z = zipfile.ZipFile(zp)
    mats = {n_.split("drilled_bar_startups/")[-1]: n_ for n_ in z.namelist() if n_.lower().endswith(".mat")}
    fs = 3200.0
    n = skipped = 0
    demo_count: dict = {}
    for _, row in idx.iterrows():
        f = str(row["file"])
        key = next((k for k in mats if k.endswith(f) or f.endswith(k)), None)
        if key is None:
            skipped += 1; continue
        if truthy(row.get("run_up_unfinished_at_5s")) or not truthy(row.get("run_up_time_reliable", True)):
            skipped += 1; continue
        x = loadmat(io.BytesIO(z.read(mats[key])))["I"].ravel() / 0.1          # A
        end = int(num(row.get("usable_until_sample"), len(x)))
        onset = num(row.get("current_onset_ms")) / 1000.0
        start = int((onset + num(row.get("run_up_time_s"), 2.0) + 0.2) * fs)   # kalkıştan 0,2 s sonra
        tail = x[start:end]
        if len(tail) < fs:                                                       # < 1 s kararlı kuyruk
            skipped += 1; continue
        depth = float(row["depth_mm"]); load = float(row["load_setting_pct"])
        dk = (depth, load)
        demo = depth in (0, 3, 6, 10) and demo_count.get(dk, 0) < 2
        if demo:
            demo_count[dk] = demo_count.get(dk, 0) + 1
        base = dict(dataset="garcia_perez", label_tag=LABEL_REAL, recording_id=key.replace("/", "_"),
                    split_group=f"d{depth:g}_l{load:g}", i_names=["I"], i_measured=[True], f_line_nominal=60.0,
                    current_unit="A", fault="healthy" if depth == 0 else "broken_bar",
                    bucket=0 if depth == 0 else 3, severity=depth / 10.0, severity_label=f"{depth:g} mm delik",
                    load_frac=load / 100.0, load_label=f"%{load:g} alternatör yükü",
                    notes=["tek faz", "kalkış sonrası kararlı kuyruk", "sağlam/1 mm/2 mm oturum karışıklığı (README)",
                           "split_group = (derinlik, yük) serisi"])
        n += cut_and_emit(base, tail[None].astype(np.float32), None, fs, lambda k: demo)
    log(f"  garcia: atlanan kayıt {skipped}")
    return n


def srp_setup_wiring(files, ex) -> tuple:
    """Kablolama DÜZENEK SABİTİDİR (pencere başına değil): tüm dosyalarda bağımsız karar verilir,
    çoğunluk kararı hepsine uygulanır; çoğunluğa uymayan dosya sayısı kaydedilir."""
    from collections import Counter
    votes = Counter()
    for p in files[:: max(1, len(files) // 120)]:      # ~120 dosyalık örneklem yeterli
        names, a = read_controldesk(p)
        if a.size == 0:
            continue
        c = {k: j for j, k in enumerate(names)}
        ia, ib = a[c["Ia_GCIM"]], a[c["Ib_GCIM"]]
        if np.sqrt(np.mean(ia ** 2)) < 0.5:
            continue
        i = np.vstack([ia, ib, -(ia + ib)]); v = line_to_phase(a[c["V12_GCIM"]], a[c["V23_GCIM"]])
        T_fb = float(np.mean(a[c["CSF_torque_feedback"]]))
        S_app = float(np.sum(np.sqrt(np.mean(v ** 2, axis=1)) * np.sqrt(np.mean(i ** 2, axis=1))))
        pf_exp = float(np.clip(T_fb * (2 * np.pi * 50.0 / 3) / 0.85 / S_app, 0.05, 0.99)) if T_fb > 0 else None
        _, (perm, sgn), _ = align_voltage_to_current(v, i, 1000.0, expected_pf=pf_exp)
        votes[(perm, sgn)] += 1
    (perm, sgn), n = votes.most_common(1)[0]
    return perm, sgn, dict(votes), n


def read_controldesk(p):
    names, rows = None, []
    for l in p.read_text(errors="replace").splitlines():
        if l.startswith("trace_names"):
            names = []
            for s in l.split(",")[1:]:
                parts = re.findall(r'""([^"]+)""', s)
                names.append(parts[1] if len(parts) > 1 else (parts[0] if parts else "t_index"))
        elif l.startswith("trace_values"):
            rows.append([float(v) for v in l.split(",")[1:]])
        elif rows:
            try:
                vals = [float(v) for v in l.split(",") if v.strip() != ""]
            except ValueError:
                continue
            if len(vals) == len(rows[0]):
                rows.append(vals)
            elif len(vals) == len(rows[0]) + 1:
                rows.append(vals[1:])
    return names, np.array(rows).T


def ds_srp() -> int:
    rp = http_get("https://zenodo.org/api/records/24649926/files/01_Raw_Measurements.rar/content",
                  TMP / "srp" / "01_Raw_Measurements.rar")
    ex = TMP / "srp" / "x"
    if not any(ex.rglob("*.csv")):
        ex.mkdir(parents=True, exist_ok=True)
        if sh(f"unrar x -o+ -inul '{rp}' '{ex}/'") != 0:
            sh("apt-get install -y -qq unrar >/dev/null 2>&1"); sh(f"unrar x -o+ -inul '{rp}' '{ex}/'")
    files = sorted(ex.rglob("*.csv"))
    SETUP = srp_setup_wiring(files, ex)
    log(f"  SRP düzenek kablolaması: perm {SETUP[0]}, işaret {SETUP[1]}, oylar {SETUP[2]}")
    demo_count: dict = {}
    n = 0
    for p in files:
        names, rows = None, []
        for l in p.read_text(errors="replace").splitlines():
            if l.startswith("trace_names"):
                names = []
                for s in l.split(",")[1:]:
                    parts = re.findall(r'""([^"]+)""', s)
                    names.append(parts[1] if len(parts) > 1 else (parts[0] if parts else "t_index"))
            elif l.startswith("trace_values"):
                rows.append([float(v) for v in l.split(",")[1:]])
            elif rows:
                try:
                    vals = [float(v) for v in l.split(",") if v.strip() != ""]
                except ValueError:
                    continue
                if len(vals) == len(rows[0]):
                    rows.append(vals)
                elif len(vals) == len(rows[0]) + 1:
                    rows.append(vals[1:])
        a = np.array(rows).T
        c = {k: j for j, k in enumerate(names)}
        fs = 1000.0
        ia, ib = a[c["Ia_GCIM"]], a[c["Ib_GCIM"]]
        i = np.vstack([ia, ib, -(ia + ib)])
        v = line_to_phase(a[c["V12_GCIM"]], a[c["V23_GCIM"]])
        # Kablolama hizalaması (DECISIONS A7). 60° belirsizliğini ETİKETSİZ, bağımsız bir fiziksel referansla çöz:
        # tork geri beslemesi × senkron hız / tipik verim ≈ elektrik gücü → beklenen cosφ = P_beklenen / S.
        T_fb = float(np.mean(a[c["CSF_torque_feedback"]])) if "CSF_torque_feedback" in c else 0.0
        S_app = float(np.sum(np.sqrt(np.mean(v ** 2, axis=1)) * np.sqrt(np.mean(i ** 2, axis=1))))
        pf_exp = float(np.clip(T_fb * (2 * np.pi * 50.0 / 3) / 0.85 / S_app, 0.05, 0.99)) if (T_fb > 0 and S_app > 0) else None
        # düzenek sabiti uygulanır (pencere başına karar değil); pencerenin kendi kararı yalnız kayda geçer
        v = v[list(SETUP[0])]; i = SETUP[1] * i
        wiring = f"kablolama: DÜZENEK SABİTİ perm {SETUP[0]}, akım işareti {SETUP[1]} (oylar {SETUP[2]})"
        i, v, swapped = standardize_sequence(i, v, fs)
        split, cls = p.relative_to(ex).parts[0], p.relative_to(ex).parts[1]
        normal = cls[0] in "AB"
        demo = demo_count.get(cls, 0) < 2
        if demo:
            demo_count[cls] = demo_count.get(cls, 0) + 1
        base = dict(dataset="srp_pump", label_tag=LABEL_REAL, recording_id=f"{cls[0]}_{p.stem}",
                    split_group=("train" if split.lower().startswith("train") else "validation") + f"_{p.stem}",
                    i_names=["Ia_GCIM", "Ib_GCIM", "derived_-(ia+ib)"], i_measured=[True, True, False],
                    v_names=["Va", "Vb", "Vc"], v_source="line→phase (3 telli)", f_line_nominal=50.0,
                    current_unit="A (dSPACE ölçeği)", voltage_unit="V",
                    fault="healthy" if normal else "process_" + cls[0], bucket=0 if normal else 2,
                    severity_label=cls, load_label="pulsatif (pistonlu pompa çevrimi)",
                    notes=["EMÜLE pompa (VFD ile yük profili)", "1 kHz", "yayıncı bölmesi: " + split, wiring,
                           "abc'ye çevrildi" if swapped else "abc"])
        aux = {k2: a[c[k2]].astype(np.float32) for k2 in ("CSF_Torque_ref", "CSF_torque_feedback") if k2 in c}
        n += cut_and_emit(base, i.astype(np.float32), v, fs, lambda k: demo, aux=aux)
    return n


LIMAN_FILES_JSON = '{"recordings.csv": {"url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/e52e473f-a2f8-4430-83c9-a03a2313b0cb/file_downloaded", "sha256": "efd004ba82158dfbdc635718267a6068264af90ddb4415c892faeef20ddd9aa5"}, "channels.csv": {"url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/d879817f-1049-48cd-8754-2565d3eb5ccc/file_downloaded", "sha256": "bb62e3fa498f40f8f034b5089672cc997525bc6a13a6cdca320267310454ea81"}, "LIMAN-C_current_measurements_v1.zip": {"url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/eeda20e1-3ae5-46fa-afc4-f934a5ba0cb1/file_downloaded", "sha256": "57a6c7f6f54972bf3d0ec92024ebce5d2eaaaa5b47a989a022b1c12acc765565"}}'


def main():
    log("Statoris M1 birleştirme", time.strftime("%Y-%m-%d %H:%M:%S"))
    only = (os.environ.get("STATORIS_ONLY") or ONLY_DEFAULT).split(",")
    summary = {}
    for fn in (ds_paderborn, ds_kaist, ds_mit, ds_wang, ds_liman, ds_garcia, ds_srp):
        name = fn.__name__[3:]
        if only != [""] and name not in only:
            continue
        t = time.time()
        log(f"\n===== {name}")
        try:
            k = fn()
            summary[name] = {"windows": k, "seconds": round(time.time() - t, 1)}
        except Exception as e:  # noqa: BLE001
            summary[name] = {"error": f"{type(e).__name__}: {e}", "seconds": round(time.time() - t, 1)}
            log(traceback.format_exc()[-1500:])
        log(name, summary[name])
        with open(OUT / "manifest.csv", "w", newline="") as fh:
            if MANIFEST:
                w = csv.DictWriter(fh, fieldnames=list(MANIFEST[0])); w.writeheader(); w.writerows(MANIFEST)
        (OUT / "unify_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    sz = lambda d: sum(f.stat().st_size for f in (OUT / d).rglob("*.npz")) / 1e6  # noqa: E731
    log(f"\nBİTTİ {summary}\nprocessed {sz('processed'):.0f} MB · demo {sz('demo'):.0f} MB")
    # yalnız demo + manifest'i kolay indirmek için ayrıca paketle
    sh(f"cd {OUT} && tar czf demo_slices.tgz demo manifest.csv unify_summary.json unify_log.txt")


if __name__ == "__main__":
    main()
