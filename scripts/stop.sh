#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Stops only this Compose project; does not delete containers or data.
exec bash scripts/compose.sh stop
