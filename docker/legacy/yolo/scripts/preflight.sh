#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(pwd -P)" = /data/zjan/ardic-yolo-training || { echo 'Expected /data/zjan/ardic-yolo-training'; exit 1; }
bash scripts/compose.sh version
docker ps -a --format '{{.Names}} {{.Ports}}'
nvidia-smi
df -h .
test -f .env || { echo 'Create .env from .env.example and choose GPU_ID'; exit 1; }
bash scripts/compose.sh config --quiet
echo 'Preflight complete. GPU reservations do not prevent other containers using the same GPU.'
