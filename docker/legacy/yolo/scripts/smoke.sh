#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
run() { bash scripts/compose.sh run --rm trainer "$@"; }
run python -m pip check
run python -m unittest discover -s tests -v
run python -c 'import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.device_count(), torch.cuda.get_device_name(0))'
run python scripts/make_smoke.py
run python scripts/train.py --config configs/smoke.json
run python scripts/validate.py --weights runs/train/synthetic-smoke/weights/best.pt --data data/processed/smoke/data.yaml --split test --name synthetic-test --imgsz 128
run python scripts/predict.py --weights runs/train/synthetic-smoke/weights/best.pt --source data/smoke-raw --name synthetic-predict --imgsz 128
run python scripts/check_smoke.py
echo 'Synthetic smoke PASS (not a quality evaluation)'
