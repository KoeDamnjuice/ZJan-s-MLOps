#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
IMAGE=${MLFLOW_IMAGE:-zjan/ms-swift:4.6.0-mlflow3.18}
NAME=ms-swift-mlflow
NETWORK=ms-swift-tracking
PORT=${MLFLOW_PORT:-5000}
start_server() {
  mkdir -p "$ROOT/mlflow/artifacts"
  docker network inspect "$NETWORK" >/dev/null 2>&1 || docker network create "$NETWORK" >/dev/null
  if docker container inspect "$NAME" >/dev/null 2>&1; then
    [[ $(docker inspect -f '{{index .Config.Labels "finetune.root"}}' "$NAME") == "$ROOT" ]] || { echo 'Container name belongs to a different deployment.' >&2; exit 1; }
    docker start "$NAME" >/dev/null
  else
    docker run -d --name "$NAME" --restart unless-stopped --init \
      --label "finetune.root=$ROOT" --network "$NETWORK" \
      --user "$(id -u):$(id -g)" -e USER="$(id -un)" -e LOGNAME="$(id -un)" -e HOME=/tmp \
      -p "127.0.0.1:$PORT:5000" -v "$ROOT/mlflow:/mlflow" \
      "$IMAGE" mlflow server --host 0.0.0.0 --port 5000 --workers 1 \
      --backend-store-uri sqlite:////mlflow/mlflow.db \
      --artifacts-destination /mlflow/artifacts \
      --allowed-hosts 'localhost:*,127.0.0.1:*,ms-swift-mlflow:*' >/dev/null
  fi
  for ((i=0;i<60;i++)); do
    if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
      echo "MLflow ready: http://127.0.0.1:$PORT"; return
    fi
    sleep 1
  done
  docker logs --tail 30 "$NAME" >&2
  return 1
}
action=${1:-status}
if [[ $# -gt 0 ]]; then shift; fi
case "$action" in
  build) docker build -f "$ROOT/Dockerfile.mlflow" -t "$IMAGE" "$ROOT" ;;
  start) start_server ;;
  stop) docker stop "$NAME" ;;
  logs) docker logs --tail 60 "$NAME" ;;
  status) docker ps -a --filter "name=^/${NAME}$" --format '{{.Names}} {{.Status}} {{.Ports}}' ;;
  train)
    [[ $# -gt 0 ]] || { echo 'Usage: bash scripts/mlflow.sh train CONFIG [--dry-run]' >&2; exit 2; }
    [[ ${NNODES:-1} == 1 ]] || { echo 'For multi-node, use docker.sh with a reachable MLFLOW_TRACKING_URI; see MLFLOW.md.' >&2; exit 2; }
    start_server
    export FINETUNE_IMAGE="$IMAGE" FINETUNE_NETWORK="$NETWORK"
    export MLFLOW_TRACKING_URI=http://ms-swift-mlflow:5000
    export MLFLOW_EXPERIMENT_NAME=${MLFLOW_EXPERIMENT_NAME:-finetuning}
    export HF_MLFLOW_LOG_ARTIFACTS=${HF_MLFLOW_LOG_ARTIFACTS:-0}
    exec bash "$ROOT/scripts/docker.sh" python scripts/train.py "$@" --mlflow
    ;;
  *) echo 'Usage: mlflow.sh {build|start|stop|status|logs|train CONFIG}' >&2; exit 2 ;;
esac
