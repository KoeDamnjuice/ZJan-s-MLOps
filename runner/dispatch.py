"""Execute one user entrypoint with a frozen JSON config and capture its result."""
import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import uuid
from generic import JOBS, inside, locked, prepare, read, registry, repository, save

def now(): return datetime.now(timezone.utc).isoformat()

def run(snapshot):
    desc, config = snapshot['definition'], snapshot['config']
    root = repository(desc['repository'])
    entry = inside(root, desc['entrypoint'])
    if hashlib.sha256(entry.read_bytes()).hexdigest() != snapshot['entry_sha256']:
        raise ValueError('启动脚本已改变，请重新提交')
    key = hashlib.sha256(str(root).encode()).hexdigest()
    with locked('repo-'+key, nonblocking=True):
        run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:10]
        job = JOBS/run_id
        job.mkdir(parents=True)
        save(job/'config.json', config)
        save(job/'request.json', snapshot)
        status = {'run_id': run_id, 'module': desc['id'], 'title': desc['title'],
                  'repository': str(root), 'state': 'running', 'started_at': now(), 'pid': os.getpid()}
        try:
            status['git_commit'] = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'], stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
            status['git_dirty'] = bool(subprocess.check_output(['git','-C',str(root),'status','--porcelain'], text=True, timeout=5))
        except (OSError, subprocess.SubprocessError): status['git_commit'] = None
        save(job/'status.json', status)
        print(__import__('json').dumps({'run_id':run_id}), flush=True)
        rc = 1
        try:
            from containers import execute
            rc = execute(desc, snapshot['image_id'], job, run_id, status, lambda:save(job/'status.json',status))
            if (job/'result.json').exists():
                try: status['result'] = read(job/'result.json')
                except (OSError, ValueError) as error: status['result_warning'] = str(error)
        except BaseException as error:
            status.update(state='interrupted' if isinstance(error, KeyboardInterrupt) else 'failed', error=str(error), exit_code=rc)
        finally:
            status['finished_at'] = now()
            save(job/'status.json', status)
        return rc

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module', nargs='?')
    parser.add_argument('config', nargs='?')
    parser.add_argument('--snapshot')
    parser.add_argument('--runtime', help='Container Runtime 覆盖 JSON 文件（独立于项目参数）')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--validate', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.list:
        print(__import__('json').dumps(registry(), ensure_ascii=False, indent=2)); return 0
    if args.snapshot and args.runtime: parser.error('--snapshot 不能与 --runtime 混用')
    if args.snapshot: snapshot = read(Path(args.snapshot))
    else:
        if not args.module or not args.config: parser.error('module and config are required')
        snapshot = prepare(args.module, read(Path(args.config)), read(Path(args.runtime)) if args.runtime else None)
    if args.validate or args.dry_run:
        print(__import__('json').dumps(snapshot, ensure_ascii=False, indent=2)); return 0
    return run(snapshot)

if __name__ == '__main__':
    try: raise SystemExit(main())
    except (ValueError, OSError, KeyError) as error:
        print(str(error), file=sys.stderr); raise SystemExit(2)
