"""Statoris — açık motor akım/gerilim veri setlerini YERELE indirme betiği (isteğe bağlı).

NOT (2 Aralık 2026 kararı): Ham veri ve eğitim Kaggle'da tutuluyor; denetim
scripts/inspect_datasets.py ile Kaggle çekirdeğinde yapılıyor ve oradaki
indirmeleri kendisi yapıyor. Bu betik yalnızca tam yerel kopya gerektiğinde
(ör. internetsiz geliştirme) kullanılır; varsayılan akışta çalıştırılmaz.

Her veri seti /data/raw/<ad>/ altına iner. Her dosya için boyut ve (varsa)
kaynağın yayımladığı sağlama değeri (md5/sha256) doğrulanır. Yarım kalan
indirmeler HTTP Range ile kaldığı yerden sürer; tamamlanmış dosyalar atlanır.

Seçim gerekçeleri ve elenen adaylar: data/DATASET_CATALOG.md
Bütçe dışı / giriş isteyen setler: data/MANUAL_DOWNLOADS.md

Kullanım:
    .venv/bin/python scripts/discover_and_download.py            # hepsi
    .venv/bin/python scripts/discover_and_download.py liman_c    # tek set
    .venv/bin/python scripts/discover_and_download.py --dry-run  # yalnız plan
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
UA = {"User-Agent": "dataset-fetch/1.0"}

PU_BASE = "https://groups.uni-paderborn.de/kat/BearingDataCenter/"
# Temsili alt küme: 2 sağlam + 2 gerçek dış bilezik + 2 gerçek iç bilezik hasarı.
# Her .rar = 4 çalışma koşulu × 20 ölçüm × 4 s (bkz. Lessmeier vd. 2016).
PU_CODES = ["K001", "K002", "KA04", "KA16", "KI04", "KI16"]
PU_SIZES = {  # sunucu dizin listesindeki yaklaşık boyut (MB), yalnız plan için
    "K001": 166, "K002": 154, "KA04": 173, "KA16": 159, "KI04": 165, "KI16": 159}

ZEN = "https://zenodo.org/api/records/"

# (yerel ad, url, bayt, sağlama "alg:hex" veya None)
MANIFEST: dict[str, list[tuple[str, str, int | None, str | None]]] = {
    "paderborn": [
        (f"{c}.rar", f"{PU_BASE}{c}.rar", None, None) for c in PU_CODES
    ] + [
        ("readme_versions.txt", f"{PU_BASE}readme_versions.txt", None, None),
        ("docs/Lessmeier2016_PHME_CM_bearing.pdf",
         "http://mb.uni-paderborn.de/fileadmin-mb/kat/PDF/Veroeffentlichungen/"
         "20160703_PHME16_CM_bearing.pdf", None, None),
    ],
    "liman_c": [],  # aşağıda Mendeley API'den doldurulur
    "wang_brb": [
        ("motor_current_data.zip",
         ZEN + "14744209/files/motor%20current%20data.zip/content",
         321975870, "md5:2906d09240d985075a708fbd136d8524"),
    ],
    "garcia_perez_drilled_bar": [
        ("drilled_bar_startups.zip", ZEN + "24042759/files/drilled_bar_startups.zip/content",
         143279486, "md5:1a34389190b2f65db5a23faf2684e2f4"),
        ("README.txt", ZEN + "24042759/files/README.txt/content", 2931,
         "md5:743977d3fc2790f012cd8f05e175f809"),
        ("README.pdf", ZEN + "24042759/files/README.pdf/content", 157414,
         "md5:af45404835ab6121757af49e21f36b0a"),
        ("record_index.csv", ZEN + "24042759/files/record_index.csv/content", 233622,
         "md5:406250be22b1e1f6ab27321c05a8ee90"),
        ("SHA256SUMS.txt", ZEN + "24042759/files/SHA256SUMS.txt/content", 221731,
         "md5:c6fe9e90259a552fac5927036b8ae65f"),
    ],
    "srp_pump_drive": [
        # Yalnız ham ölçümler; 02_Preprocessed (485 MB) pencerelenmiş/normalize kopya,
        # kendi ön işlememizi yapacağımız için indirilmiyor.
        ("01_Raw_Measurements.rar", ZEN + "24649926/files/01_Raw_Measurements.rar/content",
         298906845, "md5:e82f22cc9c10f25ac2bc68bc198f3e71"),
    ],
}


def fill_liman() -> None:
    d = requests.get("https://data.mendeley.com/public-api/datasets/kccmrf3864",
                     headers=UA, timeout=30).json()
    for f in d["files"]:
        sub = "data/" if f["filename"].endswith(".zip") else "metadata/"
        MANIFEST["liman_c"].append((
            sub + f["filename"], f["content_details"]["download_url"], f["size"],
            "sha256:" + f["content_details"]["sha256_hash"]))


def file_hash(path: Path, alg: str) -> str:
    h = hashlib.new(alg)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, size: int | None, checksum: str | None) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    if dest.exists() and (size is None or dest.stat().st_size == size):
        status = "mevcut"
    else:
        for attempt in range(5):
            have = part.stat().st_size if part.exists() else 0
            hdr = dict(UA, **({"Range": f"bytes={have}-"} if have else {}))
            try:
                with requests.get(url, headers=hdr, stream=True, timeout=60) as r:
                    if r.status_code == 416:  # zaten tamam
                        break
                    if r.status_code == 429:
                        time.sleep(30 * (attempt + 1)); continue
                    r.raise_for_status()
                    mode = "ab" if have and r.status_code == 206 else "wb"
                    with part.open(mode) as fh:
                        for chunk in r.iter_content(1 << 20):
                            fh.write(chunk)
                break
            except (requests.RequestException, OSError) as e:
                print(f"    yeniden deneme {attempt + 1}: {e}", flush=True)
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"indirilemedi: {url}")
        part.rename(dest)
        status = "indirildi"
    got = dest.stat().st_size
    if size is not None and got != size:
        raise RuntimeError(f"boyut uyuşmuyor {dest}: {got} != {size}")
    verified = None
    if checksum:
        alg, want = checksum.split(":")
        verified = file_hash(dest, alg) == want
        if not verified:
            raise RuntimeError(f"sağlama uyuşmuyor {dest} ({alg})")
    return {"file": str(dest.relative_to(ROOT)), "url": url, "bytes": got,
            "checksum": checksum, "checksum_ok": verified, "status": status}


def main(argv: list[str]) -> None:
    dry = "--dry-run" in argv
    wanted = [a for a in argv if not a.startswith("--")] or list(MANIFEST)
    fill_liman()
    if dry:
        tot = 0
        for ds in wanted:
            for name, url, size, _ in MANIFEST[ds]:
                mb = (size / 1e6) if size else PU_SIZES.get(name.split(".")[0], 0) * 1.048576
                tot += mb
                print(f"{ds:26s} {name:45s} {mb:8.1f} MB")
        print(f"TOPLAM ≈ {tot / 1e3:.2f} GB")
        return
    log_path = RAW / "download_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    for ds in wanted:
        for name, url, size, checksum in MANIFEST[ds]:
            print(f"[{ds}] {name} ...", flush=True)
            rec = download(url, RAW / ds / name, size, checksum)
            rec["dataset"] = ds
            rec["time_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            log[rec["file"]] = rec
            log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False))
            print(f"    {rec['status']}: {rec['bytes'] / 1e6:.1f} MB, sağlama={rec['checksum_ok']}",
                  flush=True)
    print("TAMAM")


if __name__ == "__main__":
    main(sys.argv[1:])
