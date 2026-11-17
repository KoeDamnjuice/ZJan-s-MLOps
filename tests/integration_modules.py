"""Opt-in server integration checks using existing synthetic fixtures; creates unique outputs."""
import json
from pathlib import Path
import subprocess
import uuid

ROOT=Path(__file__).resolve().parents[1]
tag='modules-'+uuid.uuid4().hex[:10]
logs=Path('/data/ardic/logs/platform')/tag
logs.mkdir()
dataset=f'/data/ardic/storage/datasets/yolo/processed/{tag}'
configs={
 'data_transference':{'source':'/data/ardic/storage/datasets/yolo/smoke-raw','output':dataset,'classes':'/platform/tests/fixtures/yolo/smoke-classes.json'},
 'yolo':{'model':'/data/ardic/storage/models/yolo/yolo11n.yaml','data':dataset+'/data.yaml','name':tag,
         'epochs':1,'imgsz':128,'batch':2,'workers':0,'amp':False,'pretrained':False},
 'swift':json.loads((ROOT/'tests/fixtures/swift/smoke-qlora.json').read_text())}
configs['swift'].update(output_dir=f'/data/ardic/storage/outputs/swift/{tag}',run_name=tag,use_hf=False)
summary={}
for module,params in configs.items():
    config={'schema_version':1,'module':module,'parameters':params}
    path=logs/f'{module}.json'
    path.write_text(json.dumps(config,indent=2))
    result=subprocess.run(['bash',str(ROOT/'run.sh'),module,str(path)],text=True,capture_output=True)
    (logs/f'{module}-dispatch.log').write_text(result.stdout+result.stderr)
    print(module,result.returncode,result.stdout,result.stderr,flush=True)
    assert result.returncode==0, f'{module} failed: {logs}'
    lines=[json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
    summary[module]=lines[-1]
    assert summary[module]['state']=='succeeded'
# A valid request targeting an existing output must fail without corrupting it.
before=(Path(dataset)/'manifest.json').read_bytes()
result=subprocess.run(['bash',str(ROOT/'run.sh'),'data_transference',str(logs/'data_transference.json')],text=True,capture_output=True)
assert result.returncode!=0
assert (Path(dataset)/'manifest.json').read_bytes()==before
failure=[json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')][-1]
assert failure['state']=='failed' and failure['exit_code']!=0
summary['existing_output_rejected']=failure
(logs/'summary.json').write_text(json.dumps(summary,indent=2))
print('PASS module integration:',logs,flush=True)
