"""Check checkpoints from the smoke runs and load an exported adapter."""
import json
from pathlib import Path
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

root = Path('/workspace')
for mode in ('ddp', 'zero2', 'zero3', 'qlora'):
    checkpoint = root / 'runs' / ('smoke-' + mode) / 'checkpoint-3'
    state = json.loads((checkpoint / 'trainer_state.json').read_text())
    assert state['global_step'] == 3, (mode, state['global_step'])
    assert (checkpoint / 'adapter_config.json').is_file(), mode
    assert (checkpoint / 'adapter_model.safetensors').is_file(), mode
    print('PASS checkpoint', mode, flush=True)
base = root / 'artifacts/tiny-llama'
tokenizer = AutoTokenizer.from_pretrained(base)
model = PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(base), root / 'runs/smoke-ddp/checkpoint-3')
with torch.no_grad():
    outputs = model(**tokenizer('Hello world', return_tensors='pt'))
assert torch.isfinite(outputs.logits).all()
print('PASS adapter reload and forward', flush=True)
config = json.loads((root / 'examples/smoke-zero2.json').read_text())
config.update(resume_from_checkpoint='/workspace/runs/smoke-zero2/checkpoint-3', max_steps=4)
destination = Path('/data/ardic/logs/platform/swift-legacy-validation/smoke-resume.json')
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(config, indent=2))
