"""Manage local image archives without modifying Docker's global data root."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runner'))
from containers import LIBRARY, inventory

parser=argparse.ArgumentParser(description=__doc__)
sub=parser.add_subparsers(dest='action',required=True)
sub.add_parser('list')
load=sub.add_parser('load');load.add_argument('archive')
export=sub.add_parser('save');export.add_argument('image');export.add_argument('archive')
args=parser.parse_args()
if args.action=='list':print(json.dumps(inventory(),ensure_ascii=False,indent=2))
else:
    LIBRARY.mkdir(parents=True,exist_ok=True)
    relative=Path(args.archive)
    if relative.is_absolute() or relative.name!=args.archive:parser.error('archive 必须是镜像库内的文件名')
    file=LIBRARY/relative
    if file.is_symlink():parser.error('不支持符号链接归档')
    if args.action=='load':
        if not file.is_file():parser.error('归档不存在')
        raise SystemExit(subprocess.call(['docker','load','--input',str(file)]))
    if file.exists():parser.error('归档已存在，请使用新文件名')
    if not args.archive.endswith('.tar'):parser.error('导出文件使用 .tar 后缀')
    # O_EXCL avoids overwriting another user's archive.
    with file.open('xb') as stream:rc=subprocess.call(['docker','save',args.image],stdout=stream)
    if rc:print('导出失败；保留部分文件供检查，请换新文件名重试',file=sys.stderr)
    raise SystemExit(rc)
