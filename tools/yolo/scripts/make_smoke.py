"""Create isolated synthetic fixtures using an explicit platform module configuration."""
import argparse
import json
from pathlib import Path
import shutil
import uuid
from PIL import Image, ImageDraw
import ultralytics

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config',required=True,help='Platform YOLO module JSON')
args=parser.parse_args()
config=json.loads(Path(args.config).read_text())
if config.get('module')!='yolo' or 'parameters' not in config:
    parser.error('Expected a YOLO module configuration')
name='fixture-'+uuid.uuid4().hex[:10]
dataset=Path('/data/ardic/storage/datasets/yolo/fixtures')/name
raw=dataset/'raw'
raw.mkdir(parents=True,exist_ok=False)
metadata=Path('/data/ardic/logs/platform/fixtures')/name
metadata.mkdir(parents=True,exist_ok=False)
classes=metadata/'classes.json'
classes.write_text('["synthetic"]')
for i in range(30):
    im=Image.new('RGB',(128,128),(i*7%255,30,50))
    ImageDraw.Draw(im).rectangle((20,30,60,70),fill='white')
    im.save(raw/f'{i}.png')
    (raw/f'{i}.json').write_text(json.dumps(dict(imagePath=f'{i}.png',imageWidth=128,imageHeight=128,
        shapes=[dict(label='synthetic',shape_type='rectangle',points=[[20,30],[60,70]])])))
data_config={'schema_version':1,'module':'data_transference','parameters':{
    'source':str(raw),'output':str(dataset/'processed'),'classes':str(classes),
    'seed':20261110,'ratios':[0.8,0.1,0.1]}}
(metadata/'data.json').write_text(json.dumps(data_config,indent=2))
models=Path('/data/ardic/storage/models/yolo/fixtures')/name
models.mkdir(parents=True,exist_ok=False)
model=models/'yolo11n.yaml'
shutil.copyfile(Path(ultralytics.__file__).parent/'cfg/models/11/yolo11.yaml',model)
config['parameters'].update(model=str(model),data=str(dataset/'processed/data.yaml'),epochs=1,
    imgsz=128,batch=2,workers=0,name=name,amp=False,pretrained=False)
output=metadata/'yolo.json'
output.write_text(json.dumps(config,indent=2))
print(f'First run data conversion: bash run.sh data_transference {metadata / "data.json"}')
print(f'Then run training: bash run.sh yolo {output}')
