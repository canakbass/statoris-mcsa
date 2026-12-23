#!/usr/bin/env bash
# Kullanım: kaggle/push.sh <çekirdek_klasörü>
# Klasörde bundle.txt varsa listelenen dosyalar (sırayla) code_file'a gömülür;
# yoksa scripts/<code_file> kopyalanır.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root/kaggle/$1"
src=$(python3 -c "import json;print(json.load(open('kernel-metadata.json'))['code_file'])")
if [ -f bundle.txt ]; then
  mapfile -t parts < <(grep -v '^\s*$' bundle.txt | sed "s|^|$root/|")
  "$root/.venv/bin/python" "$root/scripts/kaggle_bundle.py" "$src" "${parts[@]}"
else
  cp "$root/scripts/$src" .
fi
uvx -q --with six kaggle kernels push -p .
