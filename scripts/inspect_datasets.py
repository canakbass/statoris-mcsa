"""Statoris — Milestone 0 veri seti denetimi (Kaggle çekirdeğinde koşar).

Her veri seti için şunları ÖLÇER ve catalog.json'a yazar:
  - kaynak, lisans, atıf (elle girilen üst veri; ölçüm değil, ayrı alanda)
  - dosya biçimi, dosya sayısı, disk boyutu
  - kanal adları, örnekleme hızı (dosyadan okunan; okunamıyorsa kestirim + bayrak)
  - etiket sayımları ve Statoris 4 kovasına eşleme
  - fiziksel sağlama: temel frekans, faz açıları, I2/I1 (kanalın gerçekten
    3 faz akım/gerilim olduğunu doğrulamak için)

Ölçülemeyen her şey "warnings" listesine açıkça yazılır; sessiz varsayım yok.

Yerelde değil Kaggle'da koşar (ham veri orada). Çıktılar: /kaggle/working/
  catalog.json, inspect_log.txt
"""
from __future__ import annotations

import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
import zipfile
from pathlib import Path

import numpy as np

ON_KAGGLE = os.path.isdir("/kaggle/input")
ONLY_DEFAULT = ""  # ör. "liman,srp": yalnız bu setleri denetle (Kaggle'da ortam değişkeni verilemediği için)
INPUT = Path("/kaggle/input") if ON_KAGGLE else Path(__file__).resolve().parents[1] / "data" / "raw"
TMP = Path("/kaggle/temp") if ON_KAGGLE else Path("/tmp/statoris_inspect")
OUT = Path("/kaggle/working") if ON_KAGGLE else Path(__file__).resolve().parents[1] / "data"
TMP.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

LOG = open(OUT / "inspect_log.txt", "w")


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n"); LOG.flush()


def sh(cmd: str) -> int:
    log("$", cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode:
        log("  çıkış", r.returncode, r.stderr[-500:])
    return r.returncode


def pip(*pk):
    sh(f"{sys.executable} -m pip install -q " + " ".join(pk))


# ---------------------------------------------------------------- fizik sağlama
A = np.exp(2j * np.pi / 3)


def fundamental(x: np.ndarray, fs: float, fmin=5.0, fmax=400.0) -> float:
    """Hann pencereli FFT tepe + parabolik ara değerleme ile temel frekans (Hz)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    x = x - x.mean()
    n = len(x)
    X = np.abs(np.fft.rfft(x * np.hanning(n)))
    f = np.fft.rfftfreq(n, 1 / fs)
    band = (f >= fmin) & (f <= fmax)
    k = np.flatnonzero(band)[np.argmax(X[band])]
    if 0 < k < len(X) - 1:
        a, b, c = np.log(X[k - 1] + 1e-30), np.log(X[k] + 1e-30), np.log(X[k + 1] + 1e-30)
        d = 0.5 * (a - c) / (a - 2 * b + c)
    else:
        d = 0.0
    return float((k + d) * fs / n)


def top_peaks(x: np.ndarray, fs: float, n=4, fmin=5.0, fmax=None, sep_hz=3.0) -> list:
    """En güçlü n spektral tepe [(Hz, göreli genlik)]; ayrık tepeler (sep_hz) seçilir."""
    x = np.asarray(x, float); x = x[np.isfinite(x)]; x = x - x.mean()
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / fs)
    fmax = fmax or fs / 2
    m = (f >= fmin) & (f <= fmax)
    idx = np.flatnonzero(m)[np.argsort(X[m])[::-1]]
    out = []
    for k in idx:
        if all(abs(f[k] - g) > sep_hz for g, _ in out):
            out.append((float(f"{f[k]:.6g}"), float(X[k])))
        if len(out) == n:
            break
    top = out[0][1] if out else 1.0
    return [(g, round(a / top, 3)) for g, a in out]


def phasor(x: np.ndarray, fs: float, f0: float) -> complex:
    x = np.asarray(x, float)
    x = np.nan_to_num(x - np.nanmean(x))
    n = np.arange(len(x))
    w = np.hanning(len(x))
    return complex(2 * np.sum(w * x * np.exp(-2j * np.pi * f0 * n / fs)) / w.sum())


def three_phase_check(sig: dict[str, np.ndarray], fs: float, fmin=5.0, fmax=400.0) -> dict:
    """3 sinyalin dengeli 3 faz sistemi gibi davranıp davranmadığını ölçer."""
    names = list(sig)
    f0 = fundamental(sig[names[0]], fs, fmin, fmax)
    P = {k: phasor(v, fs, f0) for k, v in sig.items()}
    out = {"f0_hz": round(f0, 3),
           "amp": {k: float(f"{abs(p):.5g}") for k, p in P.items()},
           "angle_deg_rel_first": {k: round(float(np.degrees(np.angle(p / P[names[0]]))), 1)
                                   for k, p in P.items()}}
    if len(names) == 3:
        a, b, c = (P[k] for k in names)
        pos = (a + A * b + A * A * c) / 3
        neg = (a + A * A * b + A * c) / 3
        out["seq_ratio_neg_over_pos"] = round(float(abs(neg) / (abs(pos) + 1e-30)), 4)
        out["sequence"] = "abc" if abs(pos) > abs(neg) else "acb"
        out["unbalance_pct"] = round(100 * float(min(abs(neg), abs(pos)) / (max(abs(neg), abs(pos)) + 1e-30)), 3)
    return out


def rms(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.sqrt(np.mean((x - x.mean()) ** 2)))


def dir_size(paths) -> int:
    return int(sum(os.path.getsize(p) for p in paths if os.path.isfile(p)))


def find_dir(pattern: str) -> Path | None:
    hits = sorted(glob.glob(str(INPUT / "**" / pattern), recursive=True))
    return Path(hits[0]) if hits else None


def http_get(url: str, dest: Path, md5: str | None = None, sha256: str | None = None) -> Path:
    """İndir + doğrula; sunucu dosya yerine HTML döndürürse yakalar ve bekleyip yeniden dener."""
    import hashlib
    import requests
    dest.parent.mkdir(parents=True, exist_ok=True)

    def ok(p: Path) -> bool:
        if not p.exists() or p.stat().st_size == 0:
            return False
        head = p.read_bytes()[:256].lstrip().lower()
        if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
            return False
        for alg, want in (("md5", md5), ("sha256", sha256)):
            if want:
                h = hashlib.new(alg)
                with open(p, "rb") as fh:
                    for ch in iter(lambda: fh.read(1 << 20), b""):
                        h.update(ch)
                if h.hexdigest() != want:
                    return False
        return True

    if ok(dest):
        return dest
    ua = "dataset-fetch/1.0"
    for attempt in range(6):
        log("indiriliyor", url[:90], f"(deneme {attempt + 1})")
        try:
            with requests.get(url, stream=True, timeout=180, headers={"User-Agent": ua, "Accept": "*/*"}) as r:
                r.raise_for_status()
                with open(dest, "wb") as fh:
                    for ch in r.iter_content(1 << 20):
                        fh.write(ch)
            if ok(dest):
                log(f"  {dest.stat().st_size / 1e6:.1f} MB doğrulandı")
                return dest
            log("  içerik doğrulanamadı (HTML ya da sağlama uyuşmazlığı)")
        except Exception as e:  # noqa: BLE001
            log(f"  hata: {e}")
        dest.unlink(missing_ok=True)
        time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"indirilemedi ya da doğrulanamadı: {url}")


BUCKETS = {
    0: "Sağlam (referans)",
    1: "1. Şebeke / Pano",
    2: "2. Proses / Yük",
    3: "3. Motor İçi (Rotor / Sargı)",
    4: "4. Mekanik / Aktarma",
}

# ================================================================ veri setleri


def ds_paderborn() -> dict:
    """Kaggle: dippatel03/paderborn-db (resmî KAt arşivinin açılmış .mat kopyası)."""
    r = {"id": "paderborn", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "Paderborn University KAt Bearing DataCenter",
         "source_url": "https://mb.uni-paderborn.de/en/kat/research/bearing-datacenter/data-sets-and-download",
         "access": "Kaggle mirror dippatel03/paderborn-db (resmî sunucu: groups.uni-paderborn.de/kat/BearingDataCenter/)",
         "license": "Resmî sayfada açık lisans metni yok; atıf isteniyor (Lessmeier vd. 2016). "
                    "Zenodo yansısı CC BY 4.0 yazıyor ama yükleyen yazar değil. Ticari kullanım öncesi KAt ile teyit edilmeli.",
         "citation": "C. Lessmeier, J. K. Kimotho, D. Zimmer, W. Sextro, 'Condition Monitoring of Bearing Damage in "
                     "Electromechanical Drive Systems by Using Motor Current Signals of Electric Motors: A Benchmark "
                     "Data Set for Data-Driven Classification', PHM Society European Conf., 2016.",
         "motor": "Inverterle sürülen sabit mıknatıslı senkron motor (PMSM), 425 W — ASENKRON DEĞİL (Lessmeier vd. 2016)",
         "warnings": []}
    root = find_dir("K001")
    if root is None:
        r["error"] = "Kaggle girdisinde K001 klasörü bulunamadı"; return r
    root = root.parent
    mats = sorted(glob.glob(str(root / "*" / "*.mat")))
    r["path"] = str(root); r["format"] = ".mat (MATLAB 5)"; r["n_files"] = len(mats)
    r["disk_bytes"] = dir_size(glob.glob(str(root / "**" / "*"), recursive=True))
    codes = sorted({Path(m).parent.name for m in mats})
    conds = sorted({"_".join(Path(m).stem.split("_")[:3]) for m in mats})
    r["bearing_codes"] = codes; r["operating_conditions"] = conds
    artificial = {"KA01", "KA03", "KA05", "KA06", "KA07", "KA08", "KA09",
                  "KI01", "KI03", "KI05", "KI07", "KI08"}
    lab = {}
    for c in codes:
        kind = ("sağlam" if c.startswith("K0") else
                ("yapay hasar" if c in artificial else "gerçek hasar (hızlandırılmış ömür)"))
        loc = {"K0": "—", "KA": "dış bilezik", "KI": "iç bilezik", "KB": "dış+iç bilezik"}[c[:2]]
        lab[c] = {"kind": kind, "location": loc, "bucket": 0 if c.startswith("K0") else 4,
                  "n_files": sum(1 for m in mats if Path(m).parent.name == c)}
    r["labels"] = lab
    from scipy.io import loadmat
    checks = []
    for code in ["K001", "KA04", "KI04", "KA01"]:
        for cond in conds:
            ps = sorted(glob.glob(str(root / code / f"{cond}_{code}_1.mat")))
            if not ps:
                continue
            m = loadmat(ps[0])
            key = [k for k in m if not k.startswith("__")][0]
            Y = m[key]["Y"][0, 0]
            chans = {}
            for i in range(Y.shape[1]):
                nm = str(Y[0, i]["Name"][0]); d = Y[0, i]["Data"].ravel().astype(float)
                rast = str(Y[0, i]["Raster"][0]) if Y[0, i]["Raster"].size else ""
                chans[nm] = (d, rast)
            if "channels" not in r:
                r["channels"] = {k: {"n_samples": len(v[0]), "raster": v[1],
                                     "fs_hz_from_4s": round(len(v[0]) / 4.0, 1)}
                                 for k, v in chans.items()}
            cur = {k: v[0] for k, v in chans.items() if "current" in k.lower()}
            fs = len(next(iter(cur.values()))) / 4.0
            chk = {"file": Path(ps[0]).name}
            names = list(cur)
            if len(names) == 2:
                f0 = fundamental(cur[names[0]], fs)
                p1, p2 = phasor(cur[names[0]], fs, f0), phasor(cur[names[1]], fs, f0)
                chk.update(f0_hz=round(f0, 2), angle_deg=round(float(np.degrees(np.angle(p2 / p1))), 1),
                           rms={k: round(rms(v), 4) for k, v in cur.items()})
            if "speed" in chans:
                chk["speed_mean"] = round(float(np.mean(chans["speed"][0])), 1)
            if "torque" in chans:
                chk["torque_mean"] = round(float(np.mean(chans["torque"][0])), 3)
            checks.append(chk)
    r["physics_checks"] = checks
    r["warnings"] += [
        "Motor PMSM ve inverter beslemeli: temel frekans şebeke 50 Hz değil; asenkron motor bulguları (kayma, BRB yan bantları) bu setle doğrulanamaz.",
        "Yalnız 2 faz akım var; gerilim kanalı yok → Clarke dönüşümü için ia+ib+ic=0 varsayımı gerekir.",
        "Kaggle yansısında lisans alanı boş.",
    ]
    return r


def ds_kaist() -> dict:
    r = {"id": "kaist", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "KAIST rotating machine — vibration, acoustic, temperature, motor current (varying load)",
         "source_url": "https://data.mendeley.com/datasets/ztmf3m7h5x/3",
         "access": "Kaggle birebir yansı antonionicassio3/kaist-rotating-machine-varying-load",
         "license": "CC BY 4.0",
         "citation": "W. Jung, S.-H. Yun, J. Bae, D. Lim, S.-H. Kim, Y.-H. Park, 'Vibration, acoustic, temperature, and "
                     "motor current dataset of rotating machine under varying operating conditions for fault "
                     "diagnosis', Data in Brief 48 (2023) 109049, doi:10.1016/j.dib.2023.109049",
         "motor": "3 faz asenkron motor, 3010 rpm (README)", "warnings": []}
    pip("nptdms")
    from nptdms import TdmsFile
    files = sorted(glob.glob(str(INPUT / "**" / "current_temp" / "*.tdms"), recursive=True))
    if not files:
        r["error"] = "current_temp/*.tdms bulunamadı"; return r
    r["path"] = str(Path(files[0]).parent); r["format"] = ".tdms (NI)"
    r["n_files"] = len(files); r["disk_bytes"] = dir_size(files)
    lab = {}
    pat = re.compile(r"^(\d)Nm_([A-Za-z]+)(?:_(\w+))?$")
    for f in files:
        m = pat.match(Path(f).stem)
        load, cond, sev = (m.group(1), m.group(2), m.group(3)) if m else ("?", Path(f).stem, None)
        key = cond
        lab.setdefault(key, {"bucket": 0 if cond == "Normal" else 4, "loads_Nm": set(), "severities": set(), "n_files": 0})
        lab[key]["loads_Nm"].add(load); lab[key]["n_files"] += 1
        if sev: lab[key]["severities"].add(sev)
    r["labels"] = {k: {**v, "loads_Nm": sorted(v["loads_Nm"]), "severities": sorted(v["severities"])}
                   for k, v in lab.items()}
    checks = []
    for f in files:
        stem = Path(f).stem
        if not any(stem.startswith(p) for p in ("0Nm_Normal", "2Nm_Normal", "4Nm_Normal", "2Nm_BPFO_30",
                                                 "2Nm_Misalign_05", "4Nm_BPFI_30")):
            if "channels" in r:
                continue
        with TdmsFile.open(f) as tf:
            chans = {}
            for g in tf.groups():
                for ch in g.channels():
                    inc = ch.properties.get("wf_increment")
                    chans[f"{g.name}/{ch.name}"] = {"n_samples": len(ch), "wf_increment": inc,
                                                     "fs_hz": round(1 / inc, 3) if inc else None,
                                                     "unit": ch.properties.get("unit_string")}
            if "channels" not in r:
                r["channels"] = chans
            cur_keys = [k for k in chans if "Mod2" in k]
            if len(cur_keys) == 3:
                fs = chans[cur_keys[0]]["fs_hz"]
                n = int(min(fs * 10, chans[cur_keys[0]]["n_samples"]))
                sig = {}
                for g in tf.groups():
                    for ch in g.channels():
                        k = f"{g.name}/{ch.name}"
                        if k in cur_keys:
                            sig[k] = np.asarray(ch[0:n], float)
                chk = {"file": stem, "fs_hz": fs, "n_read": {k: len(v) for k, v in sig.items()},
                       "nan_frac": {k: (round(float(np.isnan(v).mean()), 4) if len(v) else "kanal boş") for k, v in sig.items()},
                       "rms": {k: round(rms(v), 4) for k, v in sig.items()},
                       "top_peaks_first": top_peaks(sig[cur_keys[0]], fs, n=6, fmax=1000, sep_hz=1.0)}
                if all(len(v) and np.isfinite(v).mean() > 0.9 for v in sig.values()):
                    chk.update(three_phase_check(sig, fs))
                else:
                    chk["note"] = "boş/NaN akım kanalı var; 3 faz kontrolü atlandı"
                checks.append(chk)
    r["physics_checks"] = checks
    lens = {}
    for f in files:
        with TdmsFile.open(f) as tf:
            lens[Path(f).stem] = {ch.name: len(ch) for g in tf.groups() for ch in g.channels() if "Mod2" in g.name or "Mod2" in ch.path}
    r["current_channel_lengths"] = lens
    r["files_with_missing_current"] = [k for k, v in lens.items() if len(set(v.values())) > 1 or min(v.values() or [0]) == 0]
    f0s = [c["f0_hz"] for c in checks if "f0_hz" in c]
    if f0s and abs(f0s[0] - 60) > 2:
        r["warnings"].append(f"Akım temel frekansı ~{f0s[0]} Hz: Kore şebekesi 60 Hz → motor muhtemelen VFD ile sürülüyor. "
                             "README'deki 3010 rpm (fr=50.17 Hz) 2 kutuplu motor için bu beslemeyle tutarsız; Description_v1.pdf ile doğrulanmalı.")
    if any("note" in c for c in checks):
        r["warnings"].append("Bazı dosyalarda akım kanalları NaN içeriyor (bkz. physics_checks.nan_frac).")
    r["warnings"].append("Gerilim kanalı yok (yalnız 3 faz akım + 2 termokupl).")
    return r


def ds_mit_itsc() -> dict:
    r = {"id": "mit_itsc", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "Inter-turn short-circuit in induction motor: flux and current signals (MIT)",
         "source_url": "https://www.kaggle.com/datasets/rebecacunha/mit-short-circuit-flux-and-current-signals",
         "access": "Kaggle", "license": "Kaggle'da lisans alanı boş — belirsiz",
         "citation": "Kaggle kullanıcısı rebecacunha (2021); ilişkili yayın Kaggle sayfasında belirtilmemiş",
         "motor": "Asenkron (başlıktan; 'MIT' = Motor de Indução Trifásico olabilir — doğrulanmadı)", "warnings": []}
    files = sorted(f for f in glob.glob(str(INPUT / "**" / "Renomeado" / "*"), recursive=True)
                   if not Path(f).name.startswith("._"))
    if not files:
        r["error"] = "Renomeado klasörü bulunamadı"; return r
    r["path"] = str(Path(files[0]).parent); r["n_files"] = len(files)
    r["disk_bytes"] = dir_size(files); r["format"] = "Tektronix MSO4034B osiloskop CSV (4 kanal)"
    pat = re.compile(r"^(\d+)_c(\d+)c(\d+)c(\d+)")
    combos = {}
    for f in files:
        m = pat.match(Path(f).name)
        if m:
            k = (m.group(1), m.group(3), m.group(4))
            combos[k] = combos.get(k, 0) + 1
    r["filename_fields"] = {
        "pattern": "<A>_c<sayaç>c<B>c<C>.csv",
        "A_values": sorted({k[0] for k in combos}, key=int),
        "B_values": sorted({k[1] for k in combos}, key=int),
        "C_values": sorted({k[2] for k in combos}, key=int),
        "counts": {f"A={a},B={b},C={c}": n for (a, b, c), n in sorted(combos.items())}}
    r["warnings"].append("Dosya adı alanlarının anlamı (A: kısa devre seviyesi?, B: besleme frekansı?, C: yük %?) "
                         "belgelenmemiş — kestirim, yayınla doğrulanmalı.")
    import pandas as pd
    checks = []
    sample = [f for f in files if Path(f).name.startswith("0_")][:1] + \
             [f for f in files if not Path(f).name.startswith("0_")][:2]
    for f in sample:
        txt = open(f, errors="replace").read() if not f.endswith(".zip") else \
            zipfile.ZipFile(f).read(zipfile.ZipFile(f).namelist()[0]).decode(errors="replace")
        lines = txt.splitlines()
        hdr = {l.split(",")[0]: l.split(",")[1] for l in lines[:20] if "," in l and l.split(",")[0]}
        i0 = next(i for i, l in enumerate(lines) if l.startswith("TIME"))
        df = pd.read_csv(io.StringIO("\n".join(lines[i0:])))
        fs = 1 / float(hdr.get("Sample Interval", "nan"))
        sig = {c: df[c].to_numpy(float) for c in df.columns if c != "TIME"}
        per = {k: {"f0_hz": round(fundamental(v, fs), 2), "top_peaks": top_peaks(v, fs, fmax=1000)}
               for k, v in sig.items()}
        chk = {"file": Path(f).name, "fs_hz": fs, "n_samples": len(df), "per_channel": per,
               "dc": {k: round(float(np.mean(v)), 4) for k, v in sig.items()}}
        # 3'lü alt kümelerden hangisi dengeli 3 faza en yakın? (üçlünün ortanca f0'ında)
        best = None
        for trio in [("CH1", "CH2", "CH3"), ("CH1", "CH2", "CH4"), ("CH1", "CH3", "CH4"), ("CH2", "CH3", "CH4")]:
            f0 = float(np.median([per[k]["f0_hz"] for k in trio]))
            P0 = {k: phasor(sig[k], fs, f0) for k in trio}
            amps = np.array([abs(P0[k]) for k in trio])
            for sb in (1, -1):
                for sc in (1, -1):  # sensör polaritesi ters bağlanmış olabilir
                    P = {trio[0]: P0[trio[0]], trio[1]: sb * P0[trio[1]], trio[2]: sc * P0[trio[2]]}
                    a, b, c = (P[k] / abs(P[k]) for k in trio)  # yalnız açı dengesi
                    ratio = abs((a + A * A * b + A * c) / (a + A * b + A * A * c))
                    score = min(ratio, 1 / max(ratio, 1e-9)) + float(amps.std() / amps.mean())
                    if best is None or score < best[0]:
                        best = (score, trio, f0, {k: round(float(np.degrees(np.angle(P[k] / P[trio[0]]))), 1)
                                                  for k in trio}, (1, sb, sc))
        chk["most_3phase_like_trio"] = {"channels": best[1], "f0_hz": best[2], "polarity": best[4],
                                        "score_angle_plus_amp_cv": round(float(best[0]), 4),
                                        "angles_deg_after_polarity": best[3]}
        checks.append(chk)
        r["channels"] = {k: {"fs_hz": fs, "unit": hdr.get("Vertical Units"), "n_samples": len(df)} for k in sig}
    r["physics_checks"] = checks
    r["warnings"].append("CH1–CH4 hangi sensör (akım / akı) belgelenmemiş; 'most_3phase_like_trio' ve polarite "
                         "faz açısı/genlik dengesinden yapılan KESTİRİMDİR, yayınla doğrulanmalı.")
    return r


def ds_wang() -> dict:
    url = "https://zenodo.org/api/records/14744209/files/motor%20current%20data.zip/content"
    r = {"id": "wang_brb", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "Motor Current for Broken Rotor Bar Detection (Wang Tianyi)",
         "source_url": "https://zenodo.org/records/14744209", "access": "Zenodo doğrudan indirme",
         "license": "CC BY 4.0", "citation": "Wang Tianyi, 'Motor Current for Broken Rotor Bar Detection', Zenodo, "
                                             "doi:10.5281/zenodo.14744209",
         "motor": "Belgelenmemiş (kırık rotor çubuğu → asenkron motor olduğu çıkarımı)", "warnings": []}
    z = zipfile.ZipFile(http_get(url, TMP / "wang" / "motor_current_data.zip", "2906d09240d985075a708fbd136d8524"))
    import pandas as pd
    names = [n for n in z.namelist() if n.endswith(".csv")]
    r["format"] = "CSV (zip içinde)"; r["n_files"] = len(names)
    r["disk_bytes"] = os.path.getsize(TMP / "wang" / "motor_current_data.zip")
    r["uncompressed_bytes"] = sum(z.getinfo(n).file_size for n in names)
    lab = {}
    checks = []
    for n in names:
        cls, f = n.split("/")[-2], n.split("/")[-1]
        nbars = 0 if cls == "Normal" else int(cls[1])
        lab.setdefault(cls, {"broken_bars": nbars, "bucket": 0 if nbars == 0 else 3, "files": []})
        lab[cls]["files"].append(f)
        df = pd.read_csv(z.open(n), index_col=0)
        if "channels" not in r:
            r["channels"] = list(df.columns)
        x = df.to_numpy(float)
        # motorun çalıştığı bölüm: akım RMS'i kayan pencerede eşiğin üstünde
        # kalkış geçici rejimi: ilk yarıdaki 0,1 s RMS tepe / son yarı RMS oranı
        ia = x[:, 0] - np.nanmean(x[:, 0])
        h = len(ia) // 2
        win = 5000
        env = np.sqrt(np.convolve(ia[:h] ** 2, np.ones(win) / win, mode="valid"))
        startup_ratio = float(env.max() / (rms(ia[h:]) + 1e-12))
        seg = slice(h, None)  # kararlı rejim: son %50
        fn = fundamental(x[seg, 0], 1.0, fmin=1e-4, fmax=0.2)  # devir / örnek
        chk = {"file": n, "n_rows": len(df), "steady_rows": len(df) - h,
               "startup_peak_over_steady_rms": round(startup_ratio, 2),
               "f0_cycles_per_sample": float(f"{fn:.6g}"),
               "fs_if_50Hz": round(50 / fn, 1), "fs_if_60Hz": round(60 / fn, 1),
               "dc_offset": {c: round(float(np.nanmean(df[c])), 4) for c in df.columns},
               "nan_count": int(np.isnan(x).sum())}
        cols = list(df.columns)
        chk["current_3ph"] = three_phase_check({c: x[seg, i] for i, c in enumerate(cols[:3])}, 1.0, 1e-4, 0.2)
        chk["voltage_3ph"] = three_phase_check({c: x[seg, i + 3] for i, c in enumerate(cols[3:6])}, 1.0, 1e-4, 0.2)
        chk["top_peaks_Ia_cyc_per_sample"] = top_peaks(x[seg, 0], 1.0, n=6, fmin=1e-4, fmax=0.5, sep_hz=2e-4)
        chk["current_rms"] = {c: round(rms(x[seg, i]), 4) for i, c in enumerate(cols[:3])}
        chk["voltage_rms"] = {c: round(rms(x[seg, i + 3]), 4) for i, c in enumerate(cols[3:6])}
        p_avg = np.mean(np.sum(x[seg, 3:6] * x[seg, 0:3], axis=1))
        s_app = np.sum([rms(x[seg, i + 3]) * rms(x[seg, i]) for i in range(3)])
        chk["pf_as_labelled"] = round(float(p_avg / s_app), 3)
        chk["seq_match_V_I"] = chk["current_3ph"]["sequence"] == chk["voltage_3ph"]["sequence"]
        checks.append(chk)
        log("  wang", n, chk["f0_cycles_per_sample"], chk["fs_if_50Hz"], chk["fs_if_60Hz"])
    r["labels"] = lab
    r["physics_checks"] = checks
    fs60 = [c["fs_if_60Hz"] for c in checks]
    r["fs_estimate"] = {"fs_if_60Hz_median": float(np.median(fs60)), "fs_if_50Hz_median": float(np.median([c["fs_if_50Hz"] for c in checks])),
                        "n_rows": int(checks[0]["n_rows"]),
                        "yorum": "60 Hz hipotezi her dosyada ~50 kHz (yuvarlak) veriyor; 1 001 000 satır = 20,02 s. KESTİRİM: fs = 50 kHz, şebeke 60 Hz."}
    bad = [c["file"] for c in checks if not c["seq_match_V_I"]]
    if bad:
        r["warnings"].append(f"{len(bad)} dosyada gerilim ve akım faz sırası farklı (ör. {bad[0]}): gerilim kanal ataması tutarsız; "
                             "güç/tork hesabından önce düzeltilmeli. Etiketli haliyle güç faktörü: pf_as_labelled.")
    r["warnings"] += ["Örnekleme hızı ve şebeke frekansı belgelenmemiş: yalnız oranları (devir/örnek) ölçülebilir; "
                      "fs_if_50Hz / fs_if_60Hz iki hipotezdir.",
                      "Akım/gerilim birimleri ve sensör kazançları belgelenmemiş (gerilim ~2.4 V DC ofset → ADC çıkışı olabilir).",
                      "'torque10..40' yük seviyesi birimi belgelenmemiş.",
                      "Kayıtta açıklama/yayın yok; motor gücü, kutup sayısı, çubuk sayısı bilinmiyor."]
    return r


LIMAN_FILES = {
 "recordings.csv": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/e52e473f-a2f8-4430-83c9-a03a2313b0cb/file_downloaded",
  "sha256": "efd004ba82158dfbdc635718267a6068264af90ddb4415c892faeef20ddd9aa5"
 },
 "channels.csv": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/d879817f-1049-48cd-8754-2565d3eb5ccc/file_downloaded",
  "sha256": "bb62e3fa498f40f8f034b5089672cc997525bc6a13a6cdca320267310454ea81"
 },
 "state_load_counts.csv": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/a7c1e9e8-5007-4f15-85de-9f6de606222a/file_downloaded",
  "sha256": "496e845916bb923af33bac62691cfe3c7924f2888fb498260b275c190e8d2c17"
 },
 "nominal_motor_configuration.yaml": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/5d691a88-813d-4dab-92ad-271f9feb0d4b/file_downloaded",
  "sha256": "292cf626c04da410c1c66576f0ba652a0a2bfeee5fc5b101bb06b14dc0456c38"
 },
 "phase_mapping.yaml": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/c7d1f69f-07a6-438a-b4da-425ddf34185d/file_downloaded",
  "sha256": "8374606023f38328a704c07f3ba2483e59c732456b220f0fb869c3d1e001b790"
 },
 "source_groups.csv": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/ad08f1d0-4d9c-42cc-9e78-827d7b22e5fc/file_downloaded",
  "sha256": "e0c868dfef9006a80ac263b3a43e535729c449f4095df8a3f7d52d43e921146a"
 },
 "LIMAN-C_current_measurements_v1.zip": {
  "url": "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/eeda20e1-3ae5-46fa-afc4-f934a5ba0cb1/file_downloaded",
  "sha256": "57a6c7f6f54972bf3d0ec92024ebce5d2eaaaa5b47a989a022b1c12acc765565"
 }
}


def ds_liman() -> dict:
    base = "https://data.mendeley.com/public-files/datasets/kccmrf3864/files/"
    r = {"id": "liman_c", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "LIMAN-C: Three-Phase Induction-Motor Current Measurements under Multiple Fault and Load Conditions",
         "source_url": "https://data.mendeley.com/datasets/kccmrf3864/1", "access": "Mendeley doğrudan indirme",
         "license": "CC BY 4.0",
         "citation": "A. Khizhik, S. Ali, A. Ryzhikov, D. Derkach (HSE University), LIMAN LLC verisi, "
                     "Mendeley Data v1, doi:10.17632/kccmrf3864.1",
         "motor": "3 faz asenkron (4 ayrı fiziksel motor grubu)", "warnings": []}
    import requests
    import pandas as pd
    files = {k: v["url"] for k, v in LIMAN_FILES.items()}  # Mendeley API Kaggle'dan güvenilmez; kalıcı adresler
    d = TMP / "liman"
    for fn in ["recordings.csv", "channels.csv", "state_load_counts.csv", "nominal_motor_configuration.yaml",
               "phase_mapping.yaml", "source_groups.csv", "LIMAN-C_current_measurements_v1.zip"]:
        http_get(files[fn], d / fn, sha256=LIMAN_FILES[fn].get("sha256"))
    rec = pd.read_csv(d / "recordings.csv")
    r["recordings_columns"] = list(rec.columns)
    r["nominal_motor_configuration"] = (d / "nominal_motor_configuration.yaml").read_text()[:1200]
    r["state_load_counts"] = pd.read_csv(d / "state_load_counts.csv").to_dict("records")
    z = zipfile.ZipFile(d / "LIMAN-C_current_measurements_v1.zip")
    csvs = [n for n in z.namelist() if n.endswith(".csv")]
    r["format"] = "CSV (kanal başına bir dosya, zip içinde)"; r["n_files"] = len(csvs)
    r["disk_bytes"] = os.path.getsize(d / "LIMAN-C_current_measurements_v1.zip")
    ch = pd.read_csv(d / "channels.csv")
    r["channels_columns"] = list(ch.columns)
    state_col = next(c for c in rec.columns if "state" in c.lower())
    r["labels"] = {}
    bucket = {"normal": 0, "rotor": 3, "bearing": 4, "inter": 3}
    for s, g in rec.groupby(state_col):
        b = next((v for k, v in bucket.items() if k in str(s).lower()), None)
        r["labels"][str(s)] = {"n_recordings": int(len(g)), "bucket": b}
    # fiziksel sağlama: her durumdan iki kayıt, belgelenen eşleme (A=src1, B=src3 +1 kaydırma, C=src2)
    checks = []
    for s, g in rec.groupby(state_col):
        for j in (len(g) // 3, 2 * len(g) // 3):
            row = g.iloc[j]
            sig = {}
            t = None
            for k in (1, 2, 3):
                ap = str(row[f"channel_{k}_archive_path"])
                nm = next(n for n in csvs if n.endswith(ap) or ap.endswith(n))
                df = pd.read_csv(z.open(nm))
                t = df.iloc[:, 1].to_numpy(float) if t is None else t
                sig[k] = df.iloc[:, 2].to_numpy(float)
            fs = 1000.0 / np.median(np.diff(t))
            a, c, b = sig[1], sig[2], np.r_[sig[3][1:], np.nan]
            n = len(a) - 1
            sig3 = {"A(src1)": a[:n], "B(src3+1)": b[:n], "C(src2)": c[:n]}
            checks.append({"state": str(s), "load": int(row["load_condition"]), "recording": str(row["recording_id"]),
                           "fs_hz_from_time": round(float(fs), 2), **three_phase_check(sig3, fs),
                           "rms": {k: round(rms(v), 4) for k, v in sig3.items()},
                           "top_peaks_A": top_peaks(a[:n], fs, n=6, fmax=500, sep_hz=0.5),
                           "nan_count": int(sum(np.isnan(v).sum() for v in sig3.values()))})
    r["physics_checks"] = checks
    r["channels"] = {"A": "src1", "B": "src3 (+1 örnek kaydırma)", "C": "src2",
                     "fs_hz": checks[0]["fs_hz_from_time"] if checks else None, "unit": "belgelenmemiş"}
    r["warnings"] += ["Her durum farklı bir fiziksel motor grubundan: sağlam↔arızalı farkı motor farkıyla karışık "
                      "(yayıncı açıkça uyarıyor). Değerlendirme motor-grubu dışı (OOD) olarak raporlanmalı.",
                      "Akım değerinin birimi/kalibrasyonu belgelenmemiş.",
                      "Sarım kısa devresi grubu yalnız %60/80/100 yükte."]
    return r


def ds_garcia() -> dict:
    url = "https://zenodo.org/api/records/24042759/files/"
    r = {"id": "garcia_perez_drilled_bar", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "Direct-on-line start-up currents of a 1 hp induction motor with one rotor bar drilled in 1 mm steps",
         "source_url": "https://zenodo.org/records/24042759", "access": "Zenodo doğrudan indirme",
         "license": "CC BY 4.0",
         "citation": "A. Garcia-Perez, J. J. Rangel-Magdaleno, Zenodo 2026, doi:10.5281/zenodo.24042759; "
                     "kampanya: Garcia-Perez vd., IEEE SDEMPED 2011, doi:10.1109/DEMPED.2011.6063694",
         "motor": "WEG 00136APE48T, 3 faz sincap kafesli asenkron, 1 hp, 220 V, 60 Hz, 2 kutup, 28 çubuk",
         "warnings": []}
    d = TMP / "garcia"
    zp = http_get(url + "drilled_bar_startups.zip/content", d / "drilled_bar_startups.zip",
                  "1a34389190b2f65db5a23faf2684e2f4")
    ip = http_get(url + "record_index.csv/content", d / "record_index.csv")
    import pandas as pd
    from scipy.io import loadmat
    idx = pd.read_csv(ip)
    r["record_index_columns"] = list(idx.columns)
    z = zipfile.ZipFile(zp)
    mats = [n for n in z.namelist() if n.lower().endswith(".mat")]
    r["format"] = ".mat (MATLAB 5, zip içinde)"; r["n_files"] = len(mats)
    r["disk_bytes"] = os.path.getsize(zp)
    depth_col = next((c for c in idx.columns if "depth" in c.lower()), None)
    load_col = next((c for c in idx.columns if "load" in c.lower()), None)
    if depth_col and load_col:
        r["labels"] = {f"{dep} mm": {"bucket": 0 if float(dep) == 0 else 3,
                                     "n_records": int(len(g)),
                                     "loads": sorted(map(str, g[load_col].unique()))}
                       for dep, g in idx.groupby(depth_col)}
    flag_cols = [c for c in idx.columns if "flag" in c.lower() or "usable" in c.lower() or "quality" in c.lower()]
    r["quality_columns"] = flag_cols
    checks = []
    for n in mats[:: max(1, len(mats) // 6)][:6]:
        m = loadmat(io.BytesIO(z.read(n)))
        i = m["I"].ravel() / 0.1
        fs = 3200.0
        tail = i[-int(fs):]
        checks.append({"file": n, "n_samples": len(i), "duration_s": round(len(i) / fs, 2),
                       "f0_last_1s_hz": round(fundamental(tail, fs), 2),
                       "rms_last_1s_A": round(rms(tail), 3), "peak_startup_A": round(float(np.max(np.abs(i))), 2)})
    r["physics_checks"] = checks
    r["channels"] = {"I": {"fs_hz": 3200.0, "unit": "V (Fluke i200s, 100 mV/A → A = V/0.1)", "phases": 1}}
    r["warnings"] += ["Tek faz akım, yalnız kalkış (run-up) geçici rejimi; sürekli rejim MCSA'sı için kısa kuyruk var.",
                      "README: 24 kayıtta geç kontaktör kapanması, iki seride kayıp blok, seri içi yük kayması, "
                      "sağlam/1 mm/2 mm durumları arasında oturum karışıklığı; pens 40 Hz altı için belirtilmemiş."]
    return r


def ds_srp() -> dict:
    url = "https://zenodo.org/api/records/24649926/files/01_Raw_Measurements.rar/content"
    r = {"id": "srp_pump_drive", "label_tag": "[GERÇEK AÇIK VERİ SETİ]",
         "name": "Experimental Multi-Channel Electrical and Torque Dataset for Operational Regime Classification "
                 "in Sucker-Rod Pumping Drives",
         "source_url": "https://zenodo.org/records/24649926", "access": "Zenodo doğrudan indirme (yalnız ham .rar)",
         "license": "CC BY 4.0", "citation": "Zenodo 24649926 (2026-11-29); kayıttaki ilişkili makale",
         "motor": "Şebekeye bağlı asenkron makine (3 çift kutup) + ABB ACS800 DTC ile yük emülasyonu yapan ikinci makine",
         "warnings": []}
    d = TMP / "srp"
    rp = http_get(url, d / "01_Raw_Measurements.rar", "e82f22cc9c10f25ac2bc68bc198f3e71")
    r["disk_bytes"] = os.path.getsize(rp)
    ex = d / "x"
    ex.mkdir(exist_ok=True)
    ok = False
    tools = []
    for _ in range(2):
        for tool, cmd in [("unrar", f"unrar x -o+ -inul '{rp}' '{ex}/'"),
                          ("7z", f"7z x -y -o'{ex}' '{rp}' > /dev/null"),
                          ("bsdtar", f"bsdtar -xf '{rp}' -C '{ex}'")]:
            if shutil.which(tool):
                tools.append(tool)
                if sh(cmd) == 0 and any(ex.rglob("*.*")):
                    ok = True; break
        if ok:
            break
        sh("apt-get install -y -qq libarchive-tools unrar > /dev/null 2>&1 || "
           "(apt-get update -qq && apt-get install -y -qq libarchive-tools unrar-free > /dev/null 2>&1)")
    r["extract_tools_tried"] = tools
    if not ok:
        r["error"] = "rar açılamadı (araç yok)"; return r
    files = sorted(p for p in ex.rglob("*") if p.is_file())
    r["n_files"] = len(files); r["format"] = sorted({p.suffix for p in files})
    r["uncompressed_bytes"] = sum(p.stat().st_size for p in files)
    r["folders"] = sorted({str(p.parent.relative_to(ex)) for p in files})[:20]
    r["example_files"] = [str(p.relative_to(ex)) for p in files[:12]]
    import pandas as pd
    def read_controldesk(path):
        names, rows = None, []
        for l in path.read_text(errors="replace").splitlines():
            if l.startswith("trace_names"):
                names = []
                for s in l.split(",")[1:]:
                    parts = re.findall(r'""([^"]+)""', s)
                    names.append(parts[1] if len(parts) > 1 else (parts[0] if parts else "t_index"))
            elif l.startswith("trace_values"):
                rows.append([float(v) for v in l.split(",")[1:]])
            elif rows:  # trace_values'tan sonraki satırlar önek taşımaz
                try:
                    vals = [float(v) for v in l.split(",") if v.strip() != ""]
                except ValueError:
                    continue
                if len(vals) == len(rows[0]):
                    rows.append(vals)
                elif len(vals) == len(rows[0]) + 1:
                    rows.append(vals[1:])
        return names, np.array(rows)
    names, arr = read_controldesk(files[0])
    r["first_file_head_raw"] = files[0].read_text(errors="replace").splitlines()[:40]
    if names is None or arr.size == 0:
        # değerler satır başı etiketsizse: trace_size sonrası tüm sayısal satırlar
        raise RuntimeError("ControlDesk değer satırları bulunamadı")
    r["channels"] = names
    r["n_rows_first_file"] = int(arr.shape[0])
    r["fs_hz_from_header"] = "SamplingPeriod 0.0001 s × Downsampling 10 → 1000 Hz (dosya başlığı)"
    col = {n: i for i, n in enumerate(names)}
    checks = []
    for p in [files[0], files[len(files) // 3], files[2 * len(files) // 3]]:
        nm, a = read_controldesk(p)
        c = {k: i for i, k in enumerate(nm)}
        fs = 1000.0
        chk = {"file": str(p.relative_to(ex)), "n_rows": int(a.shape[0]),
               "f0_Ia_hz": round(fundamental(a[:, c["Ia_GCIM"]], fs, 5, 200), 2),
               "f0_V12_hz": round(fundamental(a[:, c["V12_GCIM"]], fs, 5, 200), 2),
               "rms": {k: round(rms(a[:, c[k]]), 3) for k in ("Ia_GCIM", "Ib_GCIM", "V12_GCIM", "V23_GCIM")},
               "torque_feedback_mean": round(float(np.mean(a[:, c["CSF_torque_feedback"]])), 3)}
        ia, ib = a[:, c["Ia_GCIM"]], a[:, c["Ib_GCIM"]]
        chk["Ia_Ib_angle_deg"] = round(float(np.degrees(np.angle(phasor(ib, fs, chk["f0_Ia_hz"]) / phasor(ia, fs, chk["f0_Ia_hz"])))), 1)
        checks.append(chk)
    r["physics_checks"] = checks
    lab = {}
    for p in files:
        split, cls = p.relative_to(ex).parts[0], p.relative_to(ex).parts[1]
        lab.setdefault(cls, {"bucket": 0 if cls[0] in "AB" else 2, "train": 0, "validation": 0})
        lab[cls]["train" if split.lower().startswith("train") else "validation"] += 1
    r["labels"] = lab
    r["warnings"] += ["Pompa gerçek değil: pistonlu pompa yük profili, VFD sürücülü ikinci makineyle laboratuvarda emüle edilmiş.",
                      "1 kHz örnekleme: rulman/kavitasyon geniş bant içeriği için yetersiz; yük rejimi (Kova 2) için uygun.",
                      "Santrifüj pompa değil; kavitasyon sınıfı yok (gaz girişimi ve yetersiz sıvı en yakın karşılıklar)."]
    return r


def main():
    log("Statoris M0 denetimi", time.strftime("%Y-%m-%d %H:%M:%S"), "Kaggle" if ON_KAGGLE else "yerel")
    log("girdi klasörleri:", sorted(os.listdir(INPUT))[:20] if INPUT.exists() else "yok")
    results = []
    only = (os.environ.get("STATORIS_ONLY") or ONLY_DEFAULT).split(",")
    for fn in [ds_paderborn, ds_kaist, ds_mit_itsc, ds_wang, ds_liman, ds_garcia, ds_srp]:
        name = fn.__name__[3:]
        if only != [""] and name not in only:
            continue
        log(f"\n===== {name}")
        t = time.time()
        try:
            r = fn()
        except Exception as e:
            r = {"id": name, "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-2000:]}
        r["inspect_seconds"] = round(time.time() - t, 1)
        log(json.dumps({k: v for k, v in r.items() if k not in ("traceback",)}, ensure_ascii=False, default=str)[:3000])
        results.append(r)
        (OUT / "catalog.json").write_text(json.dumps(
            {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "buckets": BUCKETS,
             "datasets": results}, indent=1, ensure_ascii=False, default=str))
    log("\nBİTTİ:", [(r["id"], "HATA" if "error" in r else "ok") for r in results])


if __name__ == "__main__":
    main()
