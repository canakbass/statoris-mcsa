"""Kaggle çekirdeği tek dosya ister: yerel modülleri ana betiğe gömer.

Kullanım: python scripts/kaggle_bundle.py <çıktı.py> <modül1.py> ... <ana_betik.py>
- `from __future__` satırları tek sefer en üste alınır.
- Ana betikteki `from dsp_ml.* import ...` / `from sim_hil.* import ...` satırları kaldırılır
  (gömülen modüllerin adları zaten aynı ad alanında).
"""
import re
import sys
from pathlib import Path

out, *parts = sys.argv[1:]
body = ["from __future__ import annotations", ""]
for p in parts:
    src = Path(p).read_text()
    src = re.sub(r"^from __future__ import .*$", "", src, flags=re.M)
    src = re.sub(r"^from (dsp_ml|sim_hil)[\w.]* import \([^)]*\)", "", src, flags=re.M | re.S)
    src = re.sub(r"^from (dsp_ml|sim_hil)[\w.]* import .*$", "", src, flags=re.M)
    body += [f"# {'=' * 20} gömülü: {p} {'=' * 20}", src, ""]
Path(out).write_text("\n".join(body))
compile(Path(out).read_text(), out, "exec")
print("paket:", out, sum(1 for _ in open(out)), "satır")
