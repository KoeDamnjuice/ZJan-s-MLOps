"""CPU two-rank integration test; does not take GPUs from running jobs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import mlflow
from mlflow.tracking import MlflowClient

root = Path('/workspace')
os.chdir(root)
suffix = uuid.uuid4().hex[:10]
experiment = 'integration-demo-' + suffix
os.environ.update(MLFLOW_EXPERIMENT_NAME=experiment, NPROC_PER_NODE='2', NNODES='1', NODE_RANK='0')
client = MlflowClient()
experiment_id = client.create_experiment(experiment)
config = json.loads((root / 'examples/smoke-ddp.json').read_text())
config.update(output_dir='runs/mlflow-demo-' + suffix, run_name='cpu-two-rank-' + suffix,
              torch_dtype='float32', bf16=False, fp16=False, use_cpu=True,
              ddp_backend='gloo', gradient_checkpointing=False, report_to=['none'])
config_path = Path('/data/ardic/logs/platform/swift-legacy-validation') / ('mlflow-demo-' + suffix + '.json')
config_path.parent.mkdir(parents=True, exist_ok=True)
config_path.write_text(json.dumps(config, indent=2))
command = [sys.executable, '/platform/mlflow/train_swift.py', str(config_path)]
subprocess.run(command + ['--dry-run'], check=True)
assert len(client.search_runs([experiment_id])) == 0, 'Dry run created an MLflow run'
subprocess.run(command, check=True)
runs = client.search_runs([experiment_id])
assert len(runs) == 1, f'Expected one rank-zero run, found {len(runs)}'
run = runs[0]
assert run.info.status == 'FINISHED', run.info.status
assert run.data.params, 'No parameters logged'
assert run.data.metrics, 'No metrics logged'
histories = {key: client.get_metric_history(run.info.run_id, key) for key in run.data.metrics}
assert any(len(values) >= 3 for values in histories.values()), 'No metric history across training steps'
client.log_artifact(run.info.run_id, str(config_path), artifact_path='config')
download_dir = root / 'artifacts' / ('mlflow-download-' + suffix)
download_dir.mkdir()
downloaded = client.download_artifacts(run.info.run_id, 'config/' + config_path.name, str(download_dir))
assert json.loads(Path(downloaded).read_text()) == config
summary = dict(experiment=experiment, experiment_id=experiment_id, run_id=run.info.run_id,
               status=run.info.status, params_count=len(run.data.params), metrics=run.data.metrics,
               dry_run_no_run=True, two_ranks_one_run=True, artifact_round_trip=True,
               model='local random tiny Llama', hardware='CPU, 2 ranks, Gloo')
(root / 'artifacts/mlflow-check.json').write_text(json.dumps(summary, indent=2))
print('MLFLOW_VALIDATION_PASS', json.dumps(summary), flush=True)
