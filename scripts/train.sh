#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
service=${1:?Usage: train.sh yolo|swift CONFIG [options]}
shift
config=${1:-configs/train.json}
if [[ $# -gt 0 ]]; then shift; fi
case "$service" in
  yolo) args=(python /platform/mlflow/train_yolo.py --config "$config" "$@") ;;
  swift) args=(python /platform/mlflow/train_swift.py "$config" "$@") ;;
  *) echo 'Expected yolo or swift' >&2; exit 2 ;;
esac
exec bash scripts/compose.sh exec -T "$service-dev" "${args[@]}"
