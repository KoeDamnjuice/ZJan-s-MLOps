#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
IMAGE=${FINETUNE_IMAGE:-zjan/ms-swift:4.6.0-torch2.10}
mkdir -p "$ROOT"/{cache,cache/home,cache/huggingface,cache/modelscope,cache/torch,cache/triton,cache/extensions,runs,logs,artifacts}
docker_args=(run --rm --init --gpus "${GPU_REQUEST:-all}" --shm-size=16g
  --user "$(id -u):$(id -g)" --ulimit memlock=-1 --ulimit stack=67108864
  -v "$ROOT:/workspace" -w /workspace
  -e USER="$(id -un)" -e LOGNAME="$(id -un)" -e TORCHINDUCTOR_CACHE_DIR=/workspace/cache/inductor
  -e HOME=/workspace/cache/home -e HF_HOME=/workspace/cache/huggingface
  -e MODELSCOPE_CACHE=/workspace/cache/modelscope -e TORCH_HOME=/workspace/cache/torch
  -e TRITON_CACHE_DIR=/workspace/cache/triton -e TORCH_EXTENSIONS_DIR=/workspace/cache/extensions
  -e TOKENIZERS_PARALLELISM=false
  -e NPROC_PER_NODE="${NPROC_PER_NODE:-2}" -e NNODES="${NNODES:-1}"
  -e NODE_RANK="${NODE_RANK:-0}" -e MASTER_ADDR="${MASTER_ADDR:-127.0.0.1}"
  -e MASTER_PORT="${MASTER_PORT:-29521}")
for var in HF_TOKEN HF_ENDPOINT CUDA_VISIBLE_DEVICES NCCL_SOCKET_IFNAME GLOO_SOCKET_IFNAME MLFLOW_TRACKING_URI MLFLOW_EXPERIMENT_NAME MLFLOW_RUN_ID MLFLOW_TAGS MLFLOW_NESTED_RUN HF_MLFLOW_LOG_ARTIFACTS; do
  if [[ -v "$var" ]]; then docker_args+=(-e "$var"); fi
done
if [[ ${NNODES:-1} -gt 1 ]]; then
  docker_args+=(--network host)
elif [[ -n ${FINETUNE_NETWORK:-} ]]; then
  docker_args+=(--network "$FINETUNE_NETWORK")
fi
if [[ -t 0 && -t 1 ]]; then docker_args+=(-it); fi
if [[ $# -eq 0 ]]; then set -- bash; fi
exec docker "${docker_args[@]}" "$IMAGE" "$@"
