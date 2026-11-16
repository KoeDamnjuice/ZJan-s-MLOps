#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for service in yolo swift; do
  bash scripts/compose.sh exec -T "$service-dev" python -m pip check
  bash scripts/compose.sh exec -T "$service-dev" git -C /workspace rev-parse HEAD
  bash scripts/compose.sh exec -T "$service-dev" python /platform/scripts/verify.py "$service"
done
