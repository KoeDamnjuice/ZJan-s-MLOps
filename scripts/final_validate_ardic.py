import json
import re
import tempfile
import sys
from pathlib import Path
from mlflow.tracking import MlflowClient

root=Path('/data/ardic')
client=MlflowClient()
results={}
prefix=sys.argv[1] if len(sys.argv)>1 else ''
for service in ('yolo','swift'):
    log=(root/'logs/platform'/f'{prefix}{service}-training.log').read_text()
    assert f'PASS {service} training:' in log
    run_id=re.findall(r'/runs/([a-f0-9]{32})',log)[-1]
    run=client.get_run(run_id)
    assert run.info.status=='FINISHED' and run.data.metrics
    results[service]={'run_id':run_id,'status':run.info.status,'metrics':len(run.data.metrics),'git_commit':run.data.tags.get('git_commit',run.data.tags.get('mlflow.source.git.commit'))}
    if prefix == 'lean-':
        assert results[service]['git_commit'], f'Missing Git provenance: {service}'
        assert run.data.tags.get('platform_git_commit'), f'Missing platform provenance: {service}'
    if service=='yolo':
        with tempfile.TemporaryDirectory() as temp:
            model=client.download_artifacts(run_id,'training/best.pt',temp)
            assert Path(model).stat().st_size>1000000
    else:
        name=re.findall(r'PASS swift training: ([\w-]+)',log)[-1]
        assert (root/'storage/outputs/swift'/name/'checkpoint-3/adapter_model.safetensors').is_file()
with tempfile.TemporaryDirectory() as temp:
    historical=client.download_artifacts('5a823856a09740379125af446c1cdfa3','training/best.pt',temp)
    assert Path(historical).stat().st_size>1000000
results['historical_mlflow_model_download']='PASS'
(root/'logs/platform'/f'{prefix}final-validation.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
