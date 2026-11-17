#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
module=${1:?Usage: train.sh yolo|swift [CONFIG] [options]}
shift
case "$module" in yolo|swift) ;; *) echo 'Expected yolo or swift' >&2; exit 2;; esac
config=${1:-configs/modules/$module.json}
if [[ $# -gt 0 ]]; then shift; fi
exec bash run.sh "$module" "$config" "$@"
