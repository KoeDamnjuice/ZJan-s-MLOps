#!/usr/bin/env bash
set -euo pipefail
cd /data/zjan/ms-swift-training
bash scripts/mlflow.sh start
docker run --rm --init --network ms-swift-tracking --shm-size=1g --user "$(id -u):$(id -g)" -v "$PWD:/workspace" -w /workspace -e HOME=/workspace/cache/home -e USER="$(id -un)" -e LOGNAME="$(id -un)" -e TORCHINDUCTOR_CACHE_DIR=/workspace/cache/inductor -e MLFLOW_TRACKING_URI=http://ms-swift-mlflow:5000 -e HF_MLFLOW_LOG_ARTIFACTS=0 -e TOKENIZERS_PARALLELISM=false zjan/ms-swift:4.6.0-mlflow3.18 python scripts/check_mlflow.py
