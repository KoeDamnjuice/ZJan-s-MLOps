#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in
  yolo) service=yolo-dev ;;
  swift) service=swift-dev ;;
  *) echo 'Usage: bash scripts/enter.sh {yolo|swift}' >&2; exit 2 ;;
esac
exec bash "$(dirname "$0")/compose.sh" exec "$service" bash
