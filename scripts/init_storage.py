"""Create non-destructive compatibility links for checked-out training repositories."""
from pathlib import Path
import os

root=Path(os.environ.get('ARDIC_ROOT','/data/ardic')).resolve()
for service in ('yolo','swift'):
    repo=root/'repositories'/f'ardic-{service}-training'
    assert (repo/'scripts/train.py').is_file(), f'Missing training checkout: {repo}'
    paths={'data':root/'storage/datasets'/service,
           'runs':root/'storage/outputs'/service,
           'cache':root/'storage/models/cache'/service,
           'logs':root/'logs'/service/'training'}
    if service=='yolo':
        paths.update(weights=root/'storage/models/yolo',tracking=root/'storage/outputs/yolo-legacy-tracking')
    else:
        paths['artifacts']=root/'storage/models/swift'
    for name,target in paths.items():
        target.mkdir(parents=True,exist_ok=True)
        link=repo/name
        if link.is_symlink():
            assert link.resolve()==target.resolve(), f'Unexpected symlink: {link}'
        elif link.exists():
            raise RuntimeError(f'Refusing to replace existing path: {link}')
        else:
            link.symlink_to(target,target_is_directory=True)
(root/'storage/outputs/mlflow').mkdir(parents=True,exist_ok=True)
(root/'logs/platform').mkdir(parents=True,exist_ok=True)
print('Storage paths and compatibility links verified.')
