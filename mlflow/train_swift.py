"""Inject experiment reporting without coupling the training repository to MLflow."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('config')
parser.add_argument('--dry-run', action='store_true')
args = parser.parse_args()
config = json.loads(Path(args.config).read_text())
reporters = config.get('report_to') or []
if isinstance(reporters, str): reporters = [reporters]
reporters = [x for x in reporters if x != 'none']
if 'mlflow' not in reporters and 'all' not in reporters: reporters.append('mlflow')
config['report_to'] = reporters
config.setdefault('run_name', Path(config['output_dir']).name)
env = os.environ.copy()
if not env.get('MLFLOW_TRACKING_URI', '').startswith(('http://', 'https://')):
    raise ValueError('Platform tracking requires a remote MLflow server')
tags = json.loads(env.get('MLFLOW_TAGS', '{}'))
for tag, repo in [('git_commit', Path.cwd()), ('platform_git_commit', Path(__file__).resolve().parents[1])]:
    tags[tag] = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
env['MLFLOW_TAGS'] = json.dumps(tags)
with tempfile.TemporaryDirectory(prefix='ardic-train-') as tmp:
    path = Path(tmp)/'config.json'
    path.write_text(json.dumps(config))
    command = [sys.executable, 'scripts/train.py', str(path)]
    if args.dry_run: command.append('--dry-run')
    raise SystemExit(subprocess.call(command, env=env))
