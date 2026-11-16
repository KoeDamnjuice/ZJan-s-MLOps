"""Synthetic plumbing test only; no defect quality claims."""
import json
from pathlib import Path
import shutil
from PIL import Image, ImageDraw
import ultralytics
from prepare_data import convert

root = Path('data/smoke-raw')
root.mkdir(parents=True, exist_ok=False)
for i in range(30):
    im = Image.new('RGB', (128, 128), (i * 7 % 255, 30, 50))
    ImageDraw.Draw(im).rectangle((20, 30, 60, 70), fill='white')
    im.save(root/f'{i}.png')
    (root/f'{i}.json').write_text(json.dumps(dict(imagePath=f'{i}.png', imageWidth=128,
        imageHeight=128, shapes=[dict(label='synthetic', shape_type='rectangle', points=[[20,30],[60,70]])])))
Path('configs/smoke-classes.json').write_text('["synthetic"]')
convert(root, 'data/processed/smoke', 'configs/smoke-classes.json')
Path('weights').mkdir(exist_ok=True)
shutil.copyfile(Path(ultralytics.__file__).parent/'cfg/models/11/yolo11.yaml', 'weights/yolo11n.yaml')
cfg = json.loads(Path('configs/train.json').read_text())
cfg.update(model='weights/yolo11n.yaml', data='data/processed/smoke/data.yaml', epochs=1,
           imgsz=128, batch=2, workers=0, name='synthetic-smoke', amp=False, pretrained=False)
Path('configs/smoke.json').write_text(json.dumps(cfg, indent=2))
