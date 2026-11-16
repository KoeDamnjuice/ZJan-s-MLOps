"""Run existing synthetic fixtures with unique outputs; never overwrite config files."""
import json
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

service = sys.argv[1]
name = 'platform-smoke-' + uuid.uuid4().hex[:12]
if service == 'yolo':
    cfg = json.loads(Path('/platform/tests/fixtures/yolo/smoke.json').read_text())
    cfg.update(name=name, epochs=1, device='0', workers=0, batch=2, imgsz=128,
               amp=False, pretrained=False, exist_ok=False)
elif service == 'swift':
    cfg = json.loads(Path('/platform/tests/fixtures/swift/smoke-qlora.json').read_text())
    cfg.update(output_dir='runs/' + name, max_steps=3, run_name=name)
else:
    raise ValueError(service)
with tempfile.TemporaryDirectory(prefix='ardic-smoke-') as tmp:
    config = Path(tmp) / 'config.json'
    config.write_text(json.dumps(cfg, indent=2))
    if service == 'yolo':
        command = [sys.executable, '/platform/mlflow/train_yolo.py', '--config', str(config)]
    else:
        command = [sys.executable, '/platform/mlflow/train_swift.py', str(config)]
    print(json.dumps({'service': service, 'name': name, 'config': cfg}), flush=True)
    subprocess.run(command, check=True)
print(f'PASS {service} training: {name}', flush=True)
