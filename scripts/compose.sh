#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -x .docker-tools/cli-plugins/docker-compose ]; then
  export DOCKER_CONFIG="$PWD/.docker-tools"
fi
exec docker compose "$@"
