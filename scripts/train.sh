#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
service=${1:?Usage: train.sh yolo|swift CONFIG [options]}
shift
if [[ "$service" == yolo ]]; then
  config=${1:-configs/modules/yolo.json}
  if [[ $# -gt 0 ]]; then shift; fi
  exec bash run.sh yolo "$config" "$@"
fi
# SWIFT compatibility is unchanged; its migration is a separate step.
if [[ "$service" != swift ]]; then echo 'Expected yolo or swift' >&2; exit 2; fi
config=${1:-configs/train.json}
if [[ $# -gt 0 ]]; then shift; fi
exec bash scripts/compose.sh exec -T swift-dev python /platform/mlflow/train_swift.py "$config" "$@"
