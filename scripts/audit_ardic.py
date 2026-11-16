from pathlib import Path
import hashlib
import json
import sqlite3

old=Path('/data/zjan')
new=Path('/data/ardic')
pairs=[('ardic-yolo-training/data','storage/datasets/yolo'),
       ('ardic-yolo-training/weights','storage/models/yolo'),
       ('ardic-yolo-training/runs','storage/outputs/yolo'),
       ('ms-swift-training/data','storage/datasets/swift'),
       ('ms-swift-training/artifacts/tiny-llama','storage/models/swift/tiny-llama'),
       ('ms-swift-training/runs','storage/outputs/swift'),
       ('ms-swift-training/mlflow/artifacts','storage/outputs/mlflow/artifacts')]
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
    return h.hexdigest()
count=0
for source,target in pairs:
    for file in (old/source).rglob('*'):
        if file.is_file():
            dest=new/target/file.relative_to(old/source)
            assert dest.is_file(), str(dest)
            assert digest(file)==digest(dest), str(dest)
            count+=1
for config in ['classes.json','train.json']:
    assert digest(old/'ardic-yolo-training/configs'/config)==digest(new/'repositories/ardic-yolo-training/configs'/config)
with sqlite3.connect(f'file:{new}/storage/outputs/mlflow/mlflow.db?mode=ro',uri=True) as db:
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
result={'files_verified_sha256':count,'yolo_user_configs_unchanged':True,'mlflow_sqlite_integrity':'ok'}
(new/'logs/platform/migration-audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
