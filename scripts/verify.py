"""GPU optimizer and MLflow metric/artifact round trip; leaves labeled test runs."""
import json
import os
import sys
import tempfile
from pathlib import Path
import torch
import mlflow
from mlflow.tracking import MlflowClient

service = sys.argv[1]
assert torch.cuda.is_available(), 'CUDA unavailable'
assert torch.cuda.device_count() == 1, 'Expected exactly one assigned GPU'
model = torch.nn.Linear(8, 2).cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.001)
for step in range(3):
    optimizer.zero_grad()
    loss = model(torch.randn(4, 8, device='cuda')).square().mean()
    loss.backward()
    optimizer.step()
torch.cuda.synchronize()
client = MlflowClient()
# The legacy YOLO entry point otherwise creates a client-local file artifact root.
# Pre-create its experiment using the server's artifact proxy, without editing code.
if service == 'yolo':
    experiment = client.get_experiment_by_name('ardic-defect-detection')
    if experiment is None:
        eid = client.create_experiment('ardic-defect-detection')
        experiment = client.get_experiment(eid)
    assert experiment.artifact_location.startswith('mlflow-artifacts:'), experiment.artifact_location
mlflow.set_experiment('ardic-platform-validation')
with mlflow.start_run(run_name=f'{service}-gpu-and-mlflow') as run:
    mlflow.set_tags({'purpose': 'platform-validation', 'service': service})
    mlflow.log_params({'torch': torch.__version__, 'gpu': torch.cuda.get_device_name(0)})
    mlflow.log_metric('loss', loss.item())
    mlflow.log_text('ARDIC artifact round trip\n', 'probe.txt')
    with tempfile.TemporaryDirectory() as target:
        downloaded = client.download_artifacts(run.info.run_id, 'probe.txt', target)
        assert Path(downloaded).read_text() == 'ARDIC artifact round trip\n'
    assert 'loss' in client.get_run(run.info.run_id).data.metrics
    print(json.dumps({'service': service, 'torch': torch.__version__, 'cuda': torch.version.cuda,
                      'gpu': torch.cuda.get_device_name(0), 'run_id': run.info.run_id,
                      'tracking_uri': os.environ['MLFLOW_TRACKING_URI'], 'result': 'PASS'}))
