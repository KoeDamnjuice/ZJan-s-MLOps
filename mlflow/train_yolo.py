"""Platform-owned YOLO experiment tracking around the independent training API."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from yolo_tracking import setup, metrics, provenance

parser = argparse.ArgumentParser()
parser.add_argument('--config', default='configs/train.json')
parser.add_argument('--name')
args = parser.parse_args()
cfg = json.loads(Path(args.config).read_text())
if args.name:
    cfg['name'] = args.name
sys.path.insert(0, str(Path.cwd() / 'scripts'))
from train import train
mlflow = setup()
with mlflow.start_run(run_name=cfg['name']):
    mlflow.log_params(cfg)
    provenance(mlflow, cfg['data'], cfg['model'])
    platform = Path(__file__).resolve().parents[1]
    mlflow.set_tag('platform_git_commit', subprocess.check_output(['git', '-C', str(platform), 'rev-parse', 'HEAD'], text=True).strip())
    mlflow.log_dict(cfg, 'train-config.json')
    def configure(model):
        def on_epoch(trainer):
            values = dict(trainer.metrics or {})
            values.update(trainer.label_loss_items(trainer.tloss, prefix='train'))
            values.update(trainer.lr or {})
            mlflow.log_metrics(metrics(values), step=trainer.epoch)
        model.add_callback('on_fit_epoch_end', on_epoch)
    model, result = train(cfg, configure_model=configure)
    if result is not None:
        mlflow.log_metrics(metrics(result.results_dict))
    output = Path(model.trainer.save_dir)
    for name in ('results.csv', 'args.yaml', 'results.png', 'confusion_matrix.png', 'weights/best.pt', 'weights/last.pt'):
        file = output/name
        if file.is_file():
            mlflow.log_artifact(str(file), 'training')
    print(f'Run: {mlflow.active_run().info.run_id}; output: {output}')
