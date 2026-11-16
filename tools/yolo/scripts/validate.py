import argparse
from pathlib import Path
from common import setup, metrics, provenance, fresh_output


def main():
    p = argparse.ArgumentParser(description='Evaluate validation or frozen test set')
    p.add_argument('--weights', required=True)
    p.add_argument('--data', default='data/processed/v1/data.yaml')
    p.add_argument('--split', choices=['val', 'test'], default='val')
    p.add_argument('--name', required=True)
    p.add_argument('--device', default='0')
    p.add_argument('--imgsz', type=int, default=1280)
    a = p.parse_args()
    fresh_output('runs/evaluate', a.name)
    if not Path(a.weights).is_file():
        raise FileNotFoundError(a.weights)
    mlflow = setup()
    from ultralytics import YOLO
    with mlflow.start_run(run_name=a.name):
        mlflow.log_params(vars(a))
        provenance(mlflow, a.data, a.weights)
        result = YOLO(a.weights).val(data=a.data, split=a.split, device=a.device, imgsz=a.imgsz,
                                    project='runs/evaluate', name=a.name, plots=True, exist_ok=False)
        mlflow.log_metrics(metrics(result.results_dict))
        for i, cls in enumerate(result.box.ap_class_index):
            precision, recall, ap50, ap = result.box.class_result(i)
            mlflow.log_metrics({f'class_{int(cls)}/{k}': float(v) for k, v in
                                dict(precision=precision, recall=recall, mAP50=ap50, mAP50_95=ap).items()})
        mlflow.log_artifacts(str(result.save_dir), 'evaluation')


if __name__ == '__main__':
    main()
