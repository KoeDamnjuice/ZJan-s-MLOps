#!/usr/bin/env bash
# Historical two-GPU validation: run inside a training environment with two visible GPUs.
set -euo pipefail
cd /workspace
mkdir -p /data/ardic/logs/swift/legacy-validation
python -m pip check
python -m compileall -q scripts
python -c 'import torch, transformers, swift, deepspeed, bitsandbytes; print("torch",torch.__version__,"transformers",transformers.__version__,"swift",swift.__version__); print("GPUs",torch.cuda.device_count()); assert torch.cuda.device_count()==2'
python -c 'from swift.model import MODEL_MAPPING; assert "qwen3_5" in MODEL_MAPPING; print("Registered model types:", sorted(k for k in MODEL_MAPPING if any(s in k for s in ("qwen", "llama", "mistral"))))'
torchrun --standalone --nproc_per_node=2 /platform/tools/swift/scripts/smoke.py > /data/ardic/logs/swift/legacy-validation/nccl-ddp.log 2>&1
python /platform/tools/swift/scripts/make_fixture.py
for mode in ddp zero2 zero3 qlora; do
  python scripts/train.py "examples/smoke-$mode.json" > "logs/smoke-$mode.log" 2>&1
done
python /platform/tools/swift/scripts/check_results.py
python scripts/train.py /data/ardic/logs/platform/swift-legacy-validation/smoke-resume.json > /data/ardic/logs/swift/legacy-validation/smoke-resume.log 2>&1
python -c 'import json; s=json.load(open("runs/smoke-zero2/checkpoint-4/trainer_state.json")); assert s["global_step"] == 4; print("PASS resumed global_step=4")'
echo VALIDATION_COMPLETE
