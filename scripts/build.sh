#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
source .env
set +a
target=${1:-runtime}
suffix=""
if [[ "$target" == rebuild ]]; then suffix=".rebuild"; fi
case "$target" in runtime|rebuild) ;; *) echo 'Usage: build.sh [runtime|rebuild]' >&2; exit 2;; esac
# This host has no buildx plugin; the classic builder supports named targets.
export DOCKER_BUILDKIT=0
docker build --target "$target" --build-arg RUNTIME_IMAGE="$YOLO_RUNTIME_IMAGE" -f "docker/yolo${suffix}.Dockerfile" -t "$YOLO_IMAGE" .
docker build --target "$target" --build-arg RUNTIME_IMAGE="$SWIFT_RUNTIME_IMAGE" -f "docker/swift${suffix}.Dockerfile" -t "$SWIFT_IMAGE" .
