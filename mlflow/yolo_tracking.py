import hashlib
import json
import math
import os
import re
from pathlib import Path
import subprocess
import sys


def setup():
    import mlflow
    from ultralytics import settings
    settings.update({'mlflow': False, 'wandb': False, 'comet': False})
    uri = os.environ['MLFLOW_TRACKING_URI']
    if not uri.startswith(('http://', 'https://')):
        raise ValueError('Platform tracking requires a remote MLflow server')
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment('ardic-defect-detection')
    return mlflow


def metrics(values):
    return {re.sub(r'[^a-zA-Z0-9_./ -]', '', k): float(v) for k, v in values.items()
            if isinstance(v, (float, int)) and math.isfinite(float(v))}


def provenance(mlflow, data, weights):
    import yaml
    data = Path(data).resolve()
    config = yaml.safe_load(data.read_text(encoding='utf-8'))
    root = Path(config.get('path', data.parent))
    if not root.is_absolute():
        raise ValueError('Use generated data.yaml with an absolute path')
    manifest = root/'manifest.json'
    if not manifest.is_file():
        raise ValueError('Missing dataset manifest; run prepare_data.py first')
    mlflow.log_artifact(str(data), 'dataset')
    mlflow.log_artifact(str(manifest), 'dataset')
    mlflow.set_tag('dataset_sha256', hashlib.sha256(manifest.read_bytes()).hexdigest())
    if Path(weights).is_file():
        mlflow.set_tag('input_weights_sha256', hashlib.sha256(Path(weights).read_bytes()).hexdigest())
    mlflow.log_text(subprocess.check_output([sys.executable, '-m', 'pip', 'freeze'], text=True), 'environment.lock.txt')
    for folder in ('scripts', 'configs'):
        for file in sorted(Path(folder).glob('*')):
            if file.is_file():
                mlflow.log_artifact(str(file), f'source/{folder}')
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
        mlflow.set_tag('git_commit', revision)
    except (FileNotFoundError, subprocess.CalledProcessError):
        mlflow.set_tag('git_commit', 'unavailable')


def fresh_output(project, name):
    target = Path(project)/name
    if target.exists():
        raise ValueError(f'Output already exists: {target}; choose a new run name')
    return target
