"""Record actions. Stop only owned task containers; deletion preserves artifacts."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time

ID = re.compile(r'^[A-Za-z0-9_-]{1,100}$')
ACTIVE = {'starting', 'running'}


def read(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def run_id(folder):
    value = read(folder/'status.json').get('run_id')
    if not value:
        try:
            with (folder/'launcher.log').open() as stream:
                value = json.loads(stream.readline()).get('run_id')
        except (OSError, ValueError):
            pass
    return value if isinstance(value, str) and ID.fullmatch(value) else None


def alive(status):
    if status.get('state') not in ACTIVE or not status.get('pid'):
        return False
    try:
        command = Path(f'/proc/{int(status["pid"])}/cmdline').read_bytes()
        return b'runner/cli.py' in command or b'--worker' in command
    except (OSError, ValueError):
        return False


def containers(key):
    from containers import docker
    ids = docker('ps', '-aq', '--filter', 'label=mlops.owner=task-runner',
                 '--filter', 'label=mlops.run_id='+key).splitlines()
    return [json.loads(docker('inspect', value))[0] for value in ids]


def control(kind, key, action, body, jobs, submissions, submit):
    if kind not in ('jobs', 'submissions') or not ID.fullmatch(key):
        raise ValueError('无效的运行记录')
    folder = (jobs if kind == 'jobs' else submissions)/key
    if not (folder/'status.json').is_file() or (folder/'deleted.json').exists():
        raise ValueError('运行记录不存在或已删除')
    # Serialize actions across both the submission ID and its eventual run ID.
    with (jobs.parent/'.run-controls.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (folder/'deleted.json').exists():
            raise ValueError('运行记录已删除')
        deadline = time.monotonic()+25
        while True:
            run = key if kind == 'jobs' else run_id(folder)
            job = jobs/run if run else None
            linked = [p.parent for p in submissions.glob('*/status.json') if run and run_id(p.parent) == run]
            if kind == 'submissions' and folder not in linked:
                linked.append(folder)
            records = ([job] if job and job.is_dir() else []) + linked
            details = containers(run) if run else []
            active_containers = [c for c in details if c['State']['Running'] or c['State']['Status'] == 'created']
            pending = any(alive(read(p/'status.json')) or
                          (read(p/'status.json').get('state') == 'starting' and time.time()-read(p/'status.json').get('created_at', 0) < 60)
                          for p in records)
            if action != 'stop':
                if pending or active_containers:
                    raise ValueError('请先停止任务，等待任务结束后再操作')
                break
            for container in active_containers:
                if container['State']['Running']:
                    labels = container['Config'].get('Labels') or {}
                    if labels.get('mlops.owner') != 'task-runner' or labels.get('mlops.run_id') != run:
                        raise ValueError('容器归属不匹配，拒绝停止')
                    (job/'stop-requested.json').write_text(json.dumps({'requested_at': time.time()}))
                    result = subprocess.run(['docker', 'stop', '--time', '10', container['Id']], capture_output=True, text=True, timeout=20)
                    if result.returncode:
                        # The runner may have finished and removed the container meanwhile.
                        if containers(run): raise ValueError(result.stderr.strip())
            if not pending and not active_containers:
                return {'stopped': key}
            if time.monotonic() >= deadline:
                raise ValueError('已请求停止，任务仍在收尾，请刷新状态后重试')
            time.sleep(0.3)
        if action == 'delete':
            for record in records or [folder]:
                (record/'deleted.json').write_text(json.dumps({'deleted_at': time.time()}))
            return {'deleted': key}
        if action == 'restart':
            snapshot = read((job/'request.json') if job else (folder/'snapshot.json'))
            if not snapshot.get('definition') or 'config' not in snapshot:
                raise ValueError('该记录没有可用的参数快照，无法重启')
            parameters = snapshot['config'] if 'parameters' not in body else body['parameters']
            if not isinstance(parameters, dict):
                raise ValueError('运行参数必须是 JSON 对象')
            default_runtime = snapshot.get('resolved_runtime') or snapshot['definition'].get('runtime')
            runtime = default_runtime if 'runtime' not in body else body['runtime']
            if runtime is not None and not isinstance(runtime, dict):
                raise ValueError('容器运行设置必须是 JSON 对象')
            return submit({'request_id': body.get('request_id'), 'config': {
                'module': snapshot['definition']['id'], 'parameters': parameters,
                'runtime': runtime}})
        raise ValueError('不支持的操作')
