"""Stable CLI for module discovery, configuration validation and synchronous jobs."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from core import ROOT, registry, descriptor, schema, normalize, read_json, invocation


def write_json(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module', nargs='?')
    parser.add_argument('config', nargs='?', help='JSON path, relative to current directory; - reads stdin')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--schema', action='store_true')
    parser.add_argument('--presets', action='store_true', help='List SWIFT-owned preset names')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--validate', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.list:
        print(json.dumps(registry(), ensure_ascii=False, indent=2)); return 0
    if not args.module: parser.error('module required')
    desc = descriptor(args.module)
    if args.presets:
        if args.module != 'swift': parser.error('--presets is only supported for swift')
        from swift_presets import list_presets
        print(json.dumps(list_presets(), ensure_ascii=False, indent=2)); return 0
    if args.schema:
        print(json.dumps(schema(args.module), ensure_ascii=False, indent=2)); return 0
    if not args.config: parser.error('config required (or - for stdin)')
    text = sys.stdin.read() if args.config == '-' else Path(args.config).read_text(encoding='utf-8-sig')
    request = read_json(text)
    config = normalize(args.module, request)
    if args.validate:
        print(json.dumps(config, ensure_ascii=False, indent=2)); return 0
    service = desc['service']
    command = ['bash', str(ROOT/'scripts/compose.sh'), 'exec', '-T', service,
               'bash', f'/platform/modules/{args.module}/entry.sh']
    if args.dry_run:
        print(json.dumps({'module':args.module,'service':service,'config':config,'dispatch':command,
                         'module_command':invocation(args.module, config, '<temporary-parameters.json>')}, ensure_ascii=False, indent=2))
        return 0
    # Service-level exclusion applies to jobs using this runner, not external training commands.
    base = Path(os.environ.get('ARDIC_JOB_ROOT','/data/ardic/logs/platform/jobs'))
    base.mkdir(parents=True, exist_ok=True)
    with (base/f'.{service}.lock').open('a') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError(f'{service} already has a runner job; retry after it finishes')
        run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:10]
        job = base/run_id
        job.mkdir()
        write_json(job/'request.json', request)
        write_json(job/'config.json', config)
        started = datetime.now(timezone.utc).isoformat()
        status = {'run_id':run_id,'module':args.module,'service':service,'state':'running','started_at':started}
        write_json(job/'status.json', status)
        print(json.dumps({'run_id':run_id,'directory':str(job)}), flush=True)
        envelope = json.dumps({'run_id':run_id,'config':config}, ensure_ascii=False)
        rc = 1
        try:
            with (job/'output.log').open('w') as log:
                result = subprocess.run(command, input=envelope, text=True, stdout=log, stderr=subprocess.STDOUT)
                rc = result.returncode
            status.update(state='succeeded' if rc == 0 else 'failed', exit_code=rc)
        except KeyboardInterrupt:
            # Docker exec transport interruption does not prove the container workload stopped.
            status.update(state='interrupted', error='Transport interrupted; inspect container before starting another job')
            raise
        except OSError as error:
            status.update(state='failed', error=str(error), exit_code=rc)
        finally:
            status['finished_at'] = datetime.now(timezone.utc).isoformat()
            write_json(job/'status.json', status)
        print(json.dumps(status, ensure_ascii=False), flush=True)
        if rc: print(f'Job failed; see {job / "output.log"}', file=sys.stderr)
        return rc


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
