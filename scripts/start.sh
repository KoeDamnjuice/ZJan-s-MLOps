#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
source .env
set +a
python3 scripts/init_storage.py
bash scripts/compose.sh config --quiet
exec bash scripts/compose.sh up -d --no-recreate --no-build --pull never --wait
