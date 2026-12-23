"""Ölçülen tüm sayıları üretir ve docs/RESULTS.md'ye yazar (DECISIONS J3: elle sayı yok).

Bölümler:
  M2 — Python ↔ saf C eşdeğerlik, süre ve ayak izi (simülatör + yerel açık veri demo dilimleri)
Kullanım: .venv/bin/python scripts/run_benchmarks.py
Açık veri dilimleri (data/processed/demo) ve değerlendirme arşivi (kaggle/archive/m3) depoda yoktur.
Bunlar eksikse sonuç yalnız ekrana yazılır; RESULTS.md'deki açık veri bölümleri silinmesin diye dosyaya dokunulmaz.
"""
from __future__ import annotations

import glob
import platform
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dsp_ml.c_bridge import compare, footprint, run_c  # noqa: E402
from dsp_ml.dataset_configs import config_for  # noqa: E402
from dsp_ml.features import FEATURE_NAMES, FEATURE_SCHEMA_VERSION, MotorConfig, extract  # noqa: E402
from dsp_ml.schema import UnifiedMotorSample  # noqa: E402
from sim_hil.induction_motor import Scenario, simulate  # noqa: E402

CFG = MotorConfig(f_nom=50, pole_pairs=2, P_rated=7500, V_rated=400, I_rated=14.2, eta=0.88, rpm_rated=1455,
                  Rs=0.9, n_balls=8, ball_d=15.08, pitch_d=65.0)


def both(i, v, fs, cfg, repeat=1):
    i32 = np.asarray(i, np.float32); v32 = None if v is None else np.asarray(v, np.float32)
    t = time.perf_counter()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        py = extract(i32.astype(np.float64), None if v32 is None else v32.astype(np.float64), fs, cfg)
    t_py = time.perf_counter() - t
    c, meta = run_c(i32, v32, fs, cfg, repeat=repeat)
    return py, c, meta, t_py


def m2() -> list[str]:
    L = ["## M2 — Python ↔ saf C öznitelik motoru", ""]
    cc = subprocess.run(["gcc", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    L += [f"- Ölçüm: {time.strftime('%Y-%m-%d %H:%M')} · {platform.machine()} · {cc} · `-std=c99 -O2 -Wall -Wextra -Werror -pedantic`",
          f"- Öznitelik şeması v{FEATURE_SCHEMA_VERSION}, {len(FEATURE_NAMES)} öznitelik; tolerans öznitelik başına (DECISIONS J5)",
          "- **Süreler bu PC'de ölçülmüştür; MCU süresi değildir.** MCU ölçümü donanım adımında yapılacak.", ""]
    # simülatör
    rows, n_ok, n_all = [], 0, 0
    scen = [dict(), dict(fault="broken_bar", severity=0.5), dict(fault="bearing_outer", severity=0.8),
            dict(fault="loose_contact", severity=0.7), dict(fault="voltage_unbalance", severity=0.5),
            dict(fault="cavitation", severity=0.8), dict(fault="harmonics", severity=0.7, pwm=True)]
    t_c, t_p = [], []
    for kw in scen:
        r = simulate(Scenario(duration_s=16.5, load_frac=0.75, **kw))
        for mode, v in (("3F", r["v_abc"]), ("1F", r["v_abc"][:1]), ("yalnız akım", None)):
            py, c, meta, tp = both(r["i_abc"], v, r["fs"], CFG, repeat=3)
            bad = compare(py, c); n_all += 1; n_ok += not bad
            t_c.append(meta["sure_us"] / 1000); t_p.append(tp * 1000)
            if bad:
                rows.append(f"| {kw.get('fault', 'healthy')} | {mode} | {'; '.join(bad)[:120]} |")
    L += ["### Eşdeğerlik", "",
          "| Kaynak | Pencere | Eşdeğer |", "|---|---|---|",
          f"| `[FİZİKSEL SİMÜLASYON]` 7 senaryo × 3 mod (16 kHz, 16,5 s) | {n_all} | **{n_ok}/{n_all}** |"]
    by = {}
    for p in sorted(glob.glob(str(ROOT / "data/processed/demo/*/*.npz"))):
        u = UnifiedMotorSample.load(p)
        py, c, meta, tp = both(u.i, u.v, u.fs, config_for(u.dataset, u.f_line_nominal, u.load_label))
        d = by.setdefault(u.dataset, {"n": 0, "ok": 0, "us": [], "fs": u.fs})
        d["n"] += 1; d["ok"] += not compare(py, c); d["us"].append(meta["sure_us"])
    for ds, d in by.items():
        L.append(f"| `[GERÇEK AÇIK VERİ SETİ]` {ds} (fs {d['fs']:.0f} Hz) | {d['n']} | **{d['ok']}/{d['n']}** |")
    L += [""] + (["Uyuşmazlıklar:", "", "| Senaryo | Mod | Ayrıntı |", "|---|---|---|"] + rows + [""] if rows else [])
    fp = footprint()
    ws = int(meta["workspace_bytes"])
    L += ["### Ayak izi ve süre", "",
          "| Ölçü | Değer |", "|---|---|",
          f"| Kod (`size` text) | {fp['text']:,} B ({fp['text'] / 1024:.1f} KB) |".replace(",", " "),
          f"| Başlatılmış veri (data) | {fp['data']} B |",
          f"| Çalışma alanı `sizeof(stat_workspace_t)` (MCU'da .bss) | {ws:,} B ({ws / 1024:.0f} KB) |".replace(",", " "),
          f"| C süresi, 16,5 s / 16 kHz / 6 kanal pencere (medyan, bu PC) | {np.median(t_c):.1f} ms |",
          f"| Python referans süresi (aynı pencere, medyan) | {np.median(t_p):.0f} ms |",
          "",
          "Yalnız 16 kHz çalışan cihazda `-DSTAT_FRAME_MAX=3200` çalışma alanını ~20 KB küçültür. Sıcak döngü float32'dir (ESP32-S3'te double donanımı yok).", ""]
    return L


def sim_eval() -> list[str]:
    """Karar motorunun simülatör tablosu (build_demo_baseline.py çıktısı)."""
    import json
    from sim_hil.induction_motor import FAULT_BUCKET
    L = ["## M4 — Karar motoru `[FİZİKSEL SİMÜLASYON — BORU HATTI GÖSTERİMİ]`", "",
         "Kurallar yazılırken kullanılmayan tohumlar. Arızaları simülatör ürettiği için bu, saha başarımı değildir.", "",
         "| Mod | Arızalı pencere | Doğru kova | Doğru kovayı içeren \"ayırt edilemedi\" | Yanlış kova | Kaçırılan | Ölçüm sorunu denen | Sağlamda yanlış uyarı |", "|---|---|---|---|---|---|---|---|"]
    miss = {}
    for m, t in json.loads((ROOT / "edge_server/sim_eval.json").read_text()).items():
        c = dict.fromkeys("dogru belirsiz yanlis kacan olcum fp h".split(), 0)
        for k, o in t.items():
            f = k.split("|")[0]
            for r, n in o.items():
                g = r.split("+") if r[0].isdigit() else None
                if f == "healthy":
                    c["h"] += n; c["fp"] += n * (r != "normal"); continue
                q = "olcum" if r == "olcum_sorunu" else "kacan" if g is None else "yanlis" if str(FAULT_BUCKET[f]) not in g else "dogru" if len(g) == 1 else "belirsiz"
                c[q] += n
                if q == "kacan":
                    miss.setdefault(m, {}).setdefault(f, 0); miss[m][f] += n
        L.append(f"| {m} | {sum(c[q] for q in ('dogru', 'belirsiz', 'yanlis', 'kacan', 'olcum'))} | {c['dogru']} | {c['belirsiz']} | {c['yanlis']} | {c['kacan']} | {c['olcum']} | {c['fp']} / {c['h']} |")
    return L + [""] + [f"- {m} modunda kaçanlar: " + ", ".join(f"{f} {n}" for f, n in d.items()) for m, d in miss.items()] + [""]


def profile_c() -> list[str]:
    """gprof ile C motorunun sıcak noktaları (16,5 s / 16 kHz / 6 kanal pencere)."""
    import struct
    import tempfile
    from dsp_ml.c_bridge import _cfg_vec
    fw = ROOT / "firmware"
    exe = fw / "build" / "stat_cli_prof"
    subprocess.run(["gcc", "-std=c99", "-O2", "-pg", "-Isrc", "-D_POSIX_C_SOURCE=199309L", "tests/stat_cli.c",
                    "src/stat_features.c", "-o", str(exe), "-lm"], cwd=fw, check=True)
    r = simulate(Scenario(duration_s=16.5))
    i, v = r["i_abc"].astype(np.float32), r["v_abc"].astype(np.float32)
    with tempfile.TemporaryDirectory() as td:
        b = Path(td) / "in.bin"
        with open(b, "wb") as f:
            f.write(struct.pack("<4i", 0x54415453, 3, 3, i.shape[1])); f.write(struct.pack("<2f", r["fs"], 0.0))
            f.write(struct.pack("<15f", *_cfg_vec(CFG))); f.write(i.tobytes()); f.write(v.tobytes())
        subprocess.run([str(exe), str(b), "5"], cwd=td, capture_output=True, check=True)
        prof = subprocess.run(["gprof", "-b", "-p", str(exe), "gmon.out"], cwd=td, capture_output=True, text=True).stdout
    rows = [l.split() for l in prof.splitlines() if l.strip() and l.strip()[0].isdigit()]
    L = ["### C süresinin nedeni (gprof, bu PC)", "", "| İşlev | Süre payı | Çağrı (5 pencere) |", "|---|---|---|"]
    for row in rows[:5]:
        L.append(f"| `{row[-1]}` | %{row[0]} | {row[3] if len(row) > 6 else '—'} |")
    L += ["", "İlk sürüm örnek başına `cos/sin` çağırıyordu (aynı PC'de ~176 ms); döner fazör yinelemesine geçildi. Güncel süre yukarıdaki tabloda.", ""]
    return L


def memory_split(ws_bytes: int) -> list[str]:
    import json
    ae = ROOT / "firmware" / "build" / "ae_footprint.json"
    ae_row = "| TinyML otomatik kodlayıcı (INT8 ağırlık + aktivasyon arenası) | henüz dışa aktarılmadı (M3) |"
    if ae.exists():
        a = json.loads(ae.read_text())
        ae_row = f"| TinyML otomatik kodlayıcı: kod + INT8 model + arena ({a['d']} öznitelikli sentetik TEST modeli) | {a['total_bytes']} B |"
    return ["### Bellek ayrımı (\"TinyML < 100 KB\" hedefi yalnız model içindir)", "",
            "| Bileşen | Bellek |", "|---|---|", ae_row,
            f"| DSP + FFT çalışma tamponu (`stat_workspace_t`, model DEĞİL) | {format(ws_bytes, ',').replace(',', ' ')} B ({ws_bytes / 1024:.0f} KB) |",
            "", "TinyML hedefi (< 100 KB) model + arena içindir; DSP tamponu ayrı bir bütçedir (ARCHITECTURE §9).", ""]


def main():
    L = ["# Statoris — Ölçülen Sonuçlar", "",
         "_Bu dosya `scripts/run_benchmarks.py` tarafından üretilir; elle düzenlenmez._", ""]
    L += m2()
    ws = int(run_c(simulate(Scenario(duration_s=2.0))["i_abc"], None, 16000.0, CFG)[1]["workspace_bytes"])
    L += memory_split(ws)
    L += profile_c()
    if (ROOT / "kaggle/archive/m3/m3_results.json").exists():
        sys.path.insert(0, str(ROOT / "scripts"))
        from report_m3 import section
        L += section()
    if (ROOT / "edge_server/sim_eval.json").exists():
        L += sim_eval()
    print("\n".join(L))
    if glob.glob(str(ROOT / "data/processed/demo/*/*.npz")) and (ROOT / "kaggle/archive/m3/m3_results.json").exists():
        (ROOT / "docs" / "RESULTS.md").write_text("\n".join(L))
    else:
        print("\nAçık veri dilimleri ya da değerlendirme arşivi yok: docs/RESULTS.md değiştirilmedi.", file=sys.stderr)


if __name__ == "__main__":
    main()
