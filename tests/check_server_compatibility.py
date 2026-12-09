"""Read-only module checks and an isolated MLflow connectivity smoke test."""
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'runner'))
import generic
import dispatch

modules = generic.registry()
for key, definition in modules.items():
    item = generic.catalog_item(definition)
    snapshot = generic.prepare(key, item['config'])
    print('COMPATIBLE', definition['title'], snapshot['resolved_runtime']['image'])

yolo = Path('/data/ardic/repositories/ardic-yolo-training')
discovered = generic.discover(str(yolo))
print('YOLO discovery', json.dumps(discovered['selected']))
selected = discovered['selected']
if 'entrypoint' in selected and 'config' in selected:
    definition={'id':'yolo-check','title':'YOLO check','repository':str(yolo),**selected,
                'image':'ardic/yolo-dev:20261116','gpus':'all','network':'bridge','shm_size':'1g','mounts':[]}
    generic.catalog_item(definition)
    print('COMPATIBLE YOLO definition/schema/config')

with tempfile.TemporaryDirectory(prefix='mlops-tracking-smoke-') as directory:
    base=Path(directory)
    generic.STATE=base/'state';generic.JOBS=generic.STATE/'jobs';dispatch.JOBS=generic.JOBS
    (base/'job.json').write_text('{}')
    (base/'run.py').write_text('import os,urllib.request\nprint(urllib.request.urlopen(os.environ["MLFLOW_TRACKING_URI"]+"/health",timeout=10).read().decode())\n')
    generic.update_module({'id':'tracking-smoke','title':'MLflow read-only smoke','repository':str(base),
                           'entrypoint':'run.py','config':'job.json','schema':'',
                           'runtime':{'image':'ghcr.io/mlflow/mlflow:v3.18.0','network':'mlops-tracking','gpu':{'mode':'none'},
                                      'env':{'MLFLOW_TRACKING_URI':'http://mlflow:5000'}}})
    rc=dispatch.run(generic.prepare('tracking-smoke',{}))
    job=next(generic.JOBS.iterdir())
    print('MLFLOW HEALTH',rc,(job/'output.log').read_text().strip())
    if rc: raise SystemExit(rc)
