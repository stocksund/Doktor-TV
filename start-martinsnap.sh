#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ -f .venv/Scripts/python.exe ]]; then
  task_python='./.venv/Scripts/python.exe'
elif [[ -x .venv/bin/python ]]; then
  task_python='./.venv/bin/python'
else
  echo 'Python-Umgebung fehlt. Bitte die Einrichtung aus README.md ausführen.' >&2
  exit 1
fi
if [[ ! -f static/index.html ]]; then
  echo 'Frontend fehlt. Zuerst npm ci und npm run build ausführen.' >&2
  exit 1
fi
task_port="${1:-8000}"
printf '\nMartinSnap\nRegie: http://127.0.0.1:%s\nBeenden mit Strg+C.\n\n' "$task_port"
exec "$task_python" -m uvicorn hutcam.app:app --host 127.0.0.1 --port "$task_port" --no-access-log
