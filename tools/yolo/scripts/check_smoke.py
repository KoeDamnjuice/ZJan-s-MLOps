import json
from pathlib import Path
from common import setup

mlflow = setup()
client = mlflow.tracking.MlflowClient()
experiment = client.get_experiment_by_name('ardic-defect-detection')
for name in ('synthetic-smoke', 'synthetic-test'):
    runs = client.search_runs([experiment.experiment_id], filter_string=f"tags.mlflow.runName = '{name}'",
                              order_by=['attributes.start_time DESC'], max_results=1)
    assert runs and runs[0].info.status == 'FINISHED', (name, runs)
    run = runs[0]
    assert 'metrics/mAP50B' in run.data.metrics, run.data.metrics
    if name == 'synthetic-smoke':
        assert client.get_metric_history(run.info.run_id, 'train/box_loss')
        assert any(a.path == 'training/best.pt' for a in client.list_artifacts(run.info.run_id, 'training'))
    print(name, run.info.run_id, run.info.status, sorted(run.data.metrics))
rows = [json.loads(line) for line in Path('runs/predict/synthetic-predict/predictions.jsonl').read_text().splitlines()]
assert len(rows) == 30, len(rows)
assert Path('runs/train/synthetic-smoke/weights/best.pt').is_file()
print('MLflow metrics, checkpoint artifacts and 30 inference records verified')
