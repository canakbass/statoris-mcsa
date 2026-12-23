#!/usr/bin/env bash
# Statoris demosu. İnternet gerekmez.
#   ./run_demo.sh            yalnız bu bilgisayar
#   ./run_demo.sh --telefon  aynı ağdaki telefonlar da bağlanabilir (oturum açma yok: yalnız kendi hotspot'unda kullan)
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { echo "Sanal ortam yok: uv venv --python 3.13 .venv && uv pip install -r requirements.txt"; exit 1; }
make -C firmware -s
host=127.0.0.1
if [ "${1:-}" = "--telefon" ]; then
  host=0.0.0.0
  for ip in $(ip -4 -o addr show scope global | awk '{split($4,a,"/"); print a[1]}'); do echo "Telefondan: http://$ip:8000"; done
fi
echo "Bu bilgisayardan: http://127.0.0.1:8000"
exec .venv/bin/python -m uvicorn edge_server.app:app --host "$host" --port 8000 --log-level warning
