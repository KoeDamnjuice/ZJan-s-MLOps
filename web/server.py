"""Loopback-only MLOps UI/API. Dispatches the existing runner without shell input."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runner'))
from generic import registry, catalog_item, prepare, discover, update_module, remove_module, read_json, STATE
JOBS = Path(os.environ.get('ARDIC_JOB_ROOT', str(STATE/'jobs')))
PORT = int(os.environ.get('MLOPS_PORT', '18780'))
SUBMISSIONS = JOBS.parent / 'web-submissions'
STATIC = Path(__file__).parent / 'static'
ID = re.compile(r'^[A-Za-z0-9_-]{1,100}$')


def read(path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def save(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    tmp.replace(path)


def tail(path, limit=65536):
    try:
        with path.open('rb') as stream:
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(max(0, size-limit))
            return stream.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def job_state(state):
    if state and state.get('state') == 'running' and state.get('pid'):
        try: os.kill(state['pid'], 0)
        except ProcessLookupError:
            state = dict(state, state='interrupted', error='执行器已退出；请核验项目进程后再运行')
    if state and state.get('state') not in ('starting', 'running') and ID.fullmatch(state.get('run_id', '')) and (JOBS/state['run_id']/'stop-requested.json').exists():
        state = dict(state, state='stopped')
    return state


def submission_state(folder):
    state = read(folder/'status.json', {})
    # The runner prints the authoritative job identity before executing Docker.
    try:
        with (folder/'launcher.log').open() as stream:
            first = json.loads(stream.readline())
        if ID.fullmatch(first.get('run_id', '')):
            state['run_id'] = first['run_id']
    except (OSError, ValueError):
        pass
    if state.get('state') in ('starting', 'running') and state.get('pid'):
        try:
            os.kill(state['pid'], 0)
        except ProcessLookupError:
            state.update(state='interrupted', error='任务控制进程已退出，请检查容器中的任务。')
    return state


def worker(key):
    folder = SUBMISSIONS/key
    state = read(folder/'status.json')
    state.update(state='running', pid=os.getpid())
    save(folder/'status.json', state)
    request = read(folder/'request.json')
    try:
        with (folder/'launcher.log').open('w') as log:
            result = subprocess.run([sys.executable, str(ROOT/'runner/cli.py'), '--snapshot', str(folder/'snapshot.json')],
                                    stdin=subprocess.DEVNULL, text=True, stdout=log, stderr=subprocess.STDOUT,
                                    cwd=ROOT)
        state.update(state='succeeded' if result.returncode == 0 else 'failed', exit_code=result.returncode)
    except Exception as error:
        state.update(state='failed', error=str(error))
    state['finished_at'] = time.time()
    save(folder/'status.json', state)


def submit(body):
    key = body.get('request_id', '')
    if not isinstance(key, str) or not ID.fullmatch(key):
        raise ValueError('无效的提交标识')
    request = body['config']
    snapshot = prepare(request['module'], request['parameters'], request.get('runtime'))
    SUBMISSIONS.mkdir(parents=True, exist_ok=True)
    with (SUBMISSIONS/'.submit.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        folder = SUBMISSIONS/key
        if folder.exists():
            if read(folder/'request.json') != request:
                raise ValueError('提交标识已用于另一份配置')
            return submission_state(folder)
        folder.mkdir()
        save(folder/'request.json', request)
        save(folder/'snapshot.json', snapshot)
        state = {'submission_id': key, 'module': request['module'], 'state': 'starting', 'created_at': time.time()}
        save(folder/'status.json', state)
        try:
            with (folder/'worker.log').open('w') as log:
                process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--worker', key],
                                           stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                           start_new_session=True, cwd=ROOT)
        except OSError as error:
            state.update(state='failed', error=str(error))
            save(folder/'status.json', state)
            raise
        return state


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, value, content_type='application/json; charset=utf-8'):
        raw = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'public, max-age=86400' if content_type == 'font/woff2' else 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def trusted(self):
        host = self.headers.get('Host', '')
        if host not in (f'localhost:{PORT}', f'127.0.0.1:{PORT}'):
            return False
        origin = self.headers.get('Origin')
        return origin is None or origin == 'http://' + host

    def do_GET(self):
        if not self.trusted():
            return self.reply(403, {'error': '仅支持本机 SSH 隧道访问'})
        path = urlsplit(self.path).path
        try:
            if path == '/api/catalog':
                result = []
                for key, desc in registry().items():
                    try: result.append(catalog_item(desc))
                    except (OSError, ValueError) as error:
                        result.append(dict(desc, definition=desc, error=str(error)))
                return self.reply(200, {'modules': result})
            if path == '/api/runtime/schema':
                from runtime import policy
                return self.reply(200, {'schema': read(ROOT/'configs/container-runtime.schema.json'), 'policy': policy()})
            if path == '/api/runtime':
                from containers import inventory
                return self.reply(200, inventory())
            if path == '/api/gpus':
                from gpu_monitor import snapshot as gpu_snapshot
                return self.reply(200, gpu_snapshot())
            if path == '/api/jobs':
                rows = [read(p) for p in JOBS.glob('*/status.json') if not (p.parent/'deleted.json').exists()]
                rows = [job_state(v) for v in rows if v]
                rows = sorted([v for v in rows if v], key=lambda v: v.get('started_at', ''), reverse=True)[:100]
                pending = [submission_state(p.parent) for p in SUBMISSIONS.glob('*/status.json') if not (p.parent/'deleted.json').exists()]
                pending = sorted(pending, key=lambda v: v.get('created_at', 0), reverse=True)[:100]
                return self.reply(200, {'jobs': rows, 'submissions': pending})
            match = re.fullmatch(r'/api/(jobs|submissions)/([A-Za-z0-9_-]{1,100})', path)
            if match:
                kind, key = match.groups()
                folder = (JOBS if kind == 'jobs' else SUBMISSIONS)/key
                if not folder.is_dir() or (folder/'deleted.json').exists():
                    return self.reply(404, {'error': '任务不存在'})
                raw_status = job_state(read(folder/'status.json')) if kind == 'jobs' else submission_state(folder)
                raw_req = read(folder/'request.json', {}) or {}
                raw_snap = read(folder/'snapshot.json', {}) or {}
                parameters = read(folder/'config.json')
                if parameters is None:
                    parameters = raw_req.get('parameters') if kind == 'submissions' else raw_req.get('config')
                module_id = (raw_status or {}).get('module') or (raw_req.get('definition') or {}).get('id') or raw_req.get('module') or (raw_snap.get('definition') or {}).get('id')
                return self.reply(200, {'status': raw_status,
                                       'module': module_id,
                                       'parameters': parameters,
                                       'config': read(folder/'config.json') or read(folder/'request.json'),
                                       'resolved_runtime': read(folder/'resolved-runtime.json') or (raw_snap or raw_req).get('resolved_runtime'),
                                       'docker_command': read(folder/'container-command.json'),
                                       'log': tail(folder/('output.log' if kind == 'jobs' else 'launcher.log'))})
            files = {'/i18n.js': ('i18n.js', 'text/javascript; charset=utf-8'), '/themes.css': ('themes.css', 'text/css; charset=utf-8'),  '/minimal.css': ('minimal.css', 'text/css; charset=utf-8'), '/pixel.woff2': ('pixel.woff2', 'font/woff2'), '/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'), '/style.css': ('style.css', 'text/css; charset=utf-8')}
            if path in files:
                file, mime = files[path]
                return self.reply(200, (STATIC/file).read_bytes(), mime)
            return self.reply(404, {'error': 'Not found'})
        except Exception as error:
            self.reply(500, {'error': str(error)})

    def do_POST(self):
        if not self.trusted() or self.headers.get('X-MLOps-Client') != 'web':
            return self.reply(403, {'error': '请求来源未通过验证'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if size < 1 or size > 262144:
                return self.reply(413, {'error': '配置大小超出限制'})
            body = read_json(self.rfile.read(size).decode())
            match = re.fullmatch(r'/api/(jobs|submissions)/([A-Za-z0-9_-]{1,100})/(restart|stop|delete)', self.path)
            if match:
                from run_controls import control
                return self.reply(200, control(*match.groups(), body, JOBS, SUBMISSIONS, submit))
            if self.path == '/api/validate':
                config = body['config']
                return self.reply(200, prepare(config['module'], config['parameters'], config.get('runtime')))
            if self.path == '/api/discover':
                return self.reply(200, discover(body['repository']))
            if self.path == '/api/modules':
                return self.reply(200, update_module(body['module'], body.get('expected')))
            if self.path == '/api/modules/remove':
                remove_module(body['id'], body['expected'])
                return self.reply(200, {'removed': body['id']})
            if self.path == '/api/jobs':
                return self.reply(202, submit(body))
            return self.reply(404, {'error': 'Not found'})
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, {'error': str(error)})
        except Exception as error:
            self.reply(500, {'error': str(error)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--worker')
    args = parser.parse_args()
    if args.worker:
        if not ID.fullmatch(args.worker):
            raise SystemExit('invalid submission')
        worker(args.worker)
    else:
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
        # sg retains a parent process; tell systemd which PID actually serves HTTP.
        address = os.environ.get('NOTIFY_SOCKET')
        if address:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notification:
                notification.connect('\0'+address[1:] if address.startswith('@') else address)
                notification.sendall(f'READY=1\nMAINPID={os.getpid()}'.encode())
        print(f'ZJan MLOps: http://127.0.0.1:{PORT}', flush=True)
        server.serve_forever()
