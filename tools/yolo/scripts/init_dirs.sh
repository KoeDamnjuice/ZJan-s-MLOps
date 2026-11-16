#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw data/processed runs tracking/artifacts cache/ultralytics cache/matplotlib weights
if [ ! -f .env ]; then
  printf 'LOCAL_UID=%s\nLOCAL_GID=%s\nGPU_ID=\nMLFLOW_UI_PORT=15051\n' "$(id -u)" "$(id -g)" > .env
fi
