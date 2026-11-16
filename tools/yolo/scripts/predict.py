import argparse
import json
from pathlib import Path
from common import fresh_output


def main():
    p = argparse.ArgumentParser(description='Stream detection results to annotated images, labels and JSONL')
    p.add_argument('--weights', required=True)
    p.add_argument('--source', required=True)
    p.add_argument('--name', required=True)
    p.add_argument('--device', default='0')
    p.add_argument('--imgsz', type=int, default=1280)
    p.add_argument('--conf', type=float, default=0.25)
    p.add_argument('--iou', type=float, default=0.7)
    a = p.parse_args()
    if not 0 <= a.conf <= 1 or not 0 <= a.iou <= 1:
        raise ValueError('conf and iou must be between 0 and 1')
    if not Path(a.weights).is_file():
        raise FileNotFoundError(a.weights)
    out = fresh_output('runs/predict', a.name)
    from ultralytics import YOLO
    results = YOLO(a.weights).predict(source=a.source, device=a.device, imgsz=a.imgsz, conf=a.conf,
                                     iou=a.iou, project='runs/predict', name=a.name,
                                     save=True, save_txt=True, save_conf=True, stream=True, exist_ok=False)
    # Open after the first result so Ultralytics creates its exact requested directory.
    handle = None
    try:
        for result in results:
            if handle is None:
                handle = (out/'predictions.jsonl').open('w', encoding='utf-8')
            handle.write(json.dumps({'source': result.path, 'detections': result.summary()}, ensure_ascii=False)+'\n')
    finally:
        if handle:
            handle.close()


if __name__ == '__main__':
    main()
