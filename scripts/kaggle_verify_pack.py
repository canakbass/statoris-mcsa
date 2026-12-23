"""Kaynak kodu tek dosyalık bir Kaggle çekirdeğine paketler; testler ve ölçümler orada koşar.

Neden: geliştirme makinesinin belleği hatalı (3 Aralık 2026); yerel sayılara güvenilmez.
Her dosyanın sha256'sı 3 ayrı süreçte hesaplanır; paket geri açılıp karşılaştırılır; Kaggle tekrar denetler.
"""
import base64, hashlib, io, json, subprocess, sys, tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "kaggle" / "verify" / "statoris_verify.py"
files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "--", "dsp_ml", "firmware", "sim_hil", "tests",
                        "scripts", "edge_server", "dashboard", "pytest.ini"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
HASH = "import hashlib,json,sys;print(json.dumps({f:hashlib.sha256(open(f,'rb').read()).hexdigest() for f in sys.argv[1:]}))"
passes = [json.loads(subprocess.run([sys.executable, "-c", HASH, *files], cwd=ROOT, capture_output=True, text=True, check=True).stdout) for _ in range(3)]
if not (passes[0] == passes[1] == passes[2]):
    sys.exit("dosya özetleri süreçler arasında farklı: paketlenmedi, yeniden dene")
man = passes[0]
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as t:
    for f in files:
        t.add(ROOT / f, f)
blob = base64.b64encode(buf.getvalue()).decode()
OUT.write_text(f'''import base64, glob, hashlib, io, json, os, shutil, subprocess, sys, tarfile
MAN = json.loads({json.dumps(json.dumps(man))})
W = "/kaggle/temp/statoris"; os.makedirs(W, exist_ok=True)
tarfile.open(fileobj=io.BytesIO(base64.b64decode(BLOB := "{blob}"))).extractall(W, filter="data")
bad = [f for f, h in MAN.items() if hashlib.sha256(open(f"{{W}}/{{f}}", "rb").read()).hexdigest() != h]
print("özet denetimi:", len(MAN), "dosya, bozuk:", bad, flush=True)
assert not bad
src = {{"wang_brb": "unify-fix/", "liman_c": "unify-fix/", "srp_pump": "unify-fix2/"}}
for p in glob.glob("/kaggle/input/**/demo/*/*.npz", recursive=True):
    ds = p.split("/")[-2]
    if src.get(ds, "m1-unify/") in p:
        os.makedirs(f"{{W}}/data/processed/demo/{{ds}}", exist_ok=True); shutil.copy(p, f"{{W}}/data/processed/demo/{{ds}}/")
os.makedirs(f"{{W}}/kaggle/archive/m3", exist_ok=True); os.makedirs(f"{{W}}/docs", exist_ok=True)
for n in ("features.parquet", "m3_results.json"):
    shutil.copy(glob.glob(f"/kaggle/input/**/{{n}}", recursive=True)[0], f"{{W}}/kaggle/archive/m3/")
print("demo:", {{d: len(os.listdir(f"{{W}}/data/processed/demo/{{d}}")) for d in os.listdir(f"{{W}}/data/processed/demo")}}, flush=True)
rc = []
for k in range(3):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=W, capture_output=True, text=True)
    print(f"--- pytest tur {{k + 1}}", r.stdout[-1800:], r.stderr[-400:], flush=True); rc.append(r.returncode)
b = subprocess.run([sys.executable, "scripts/build_demo_baseline.py", "edge_server"], cwd=W, capture_output=True, text=True)
print("temel çizgi çıkışı", b.returncode, b.stdout[-7000:], b.stderr[-1500:], flush=True)
subprocess.run([sys.executable, "scripts/report_m3.py", "--json", "edge_server/evidence.json"], cwd=W, check=True)
for n in ("baseline", "ae_model", "sim_eval", "evidence"):
    shutil.copy(f"{{W}}/edge_server/{{n}}.json", "/kaggle/working/")
r = subprocess.run([sys.executable, "scripts/run_benchmarks.py"], cwd=W, capture_output=True, text=True)
print("ölçüm çıkışı", r.returncode, r.stderr[-1500:], flush=True)
if r.returncode == 0:
    shutil.copy(f"{{W}}/docs/RESULTS.md", "/kaggle/working/RESULTS.md")
json.dump({{"pytest": rc, "benchmark": r.returncode}}, open("/kaggle/working/verify.json", "w"))
''')
ns = OUT.read_text(); b = ns.split('BLOB := "')[1].split('"')[0]
with tarfile.open(fileobj=io.BytesIO(base64.b64decode(b))) as t:
    again = {m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
if again != man:
    sys.exit("paket geri açılınca özetler tutmadı: yeniden dene")
compile(ns, str(OUT), "exec")
print("paket tamam:", len(man), "dosya,", OUT.stat().st_size // 1024, "KB")
