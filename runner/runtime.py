"""Container policy and partial runtime layering; project parameters are opaque."""
import copy
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ('image', 'gpus', 'network', 'shm_size', 'mounts')
DEFAULTS = {'image': '', 'gpu': {'mode': 'none'}, 'cpus': None, 'memory': None,
            'shm_size': '1g', 'network': 'bridge', 'workdir': '/workspace', 'mounts': [], 'env': {}}
RESERVED = ('/workspace', '/mlops-run', '/proc', '/sys', '/dev', '/etc', '/bin', '/sbin',
            '/lib', '/lib64', '/usr', '/run', '/var/run', '/boot')

def policy():
    path = Path(os.environ.get('MLOPS_RUNTIME_POLICY', str(ROOT/'configs/runtime-policy.json')))
    value = json.loads(path.read_text())
    if set(value) - {'defaults', 'mount_allowlist'}:
        raise ValueError('未知平台 runtime policy 字段')
    roots = value.get('mount_allowlist', [])
    if not isinstance(roots, list) or not all(isinstance(p, str) and Path(p).is_absolute() and p != '/' for p in roots):
        raise ValueError('mount_allowlist 必须为绝对目录列表，禁止根目录')
    return value

def partial(value):
    schema = json.loads((ROOT/'configs/container-runtime.schema.json').read_text())
    errors = list(Draft202012Validator(schema).iter_errors(value))
    if errors:
        raise ValueError('Container Runtime: '+errors[0].message)
    return copy.deepcopy(value)

def module_layer(value):
    layer = {k: value[k] for k in LEGACY if k in value and k != 'gpus'}
    if 'gpus' in value:
        gpus = value['gpus']
        if not isinstance(gpus, str) or not re.fullmatch(r'|all|\d+(,\d+)*', gpus):
            raise ValueError('GPU 填编号如 0 或 0,1；留空表示 CPU')
        layer['gpu'] = {'mode': 'all' if gpus == 'all' else 'device' if gpus else 'none'}
        if gpus and gpus != 'all': layer['gpu']['devices'] = gpus.split(',')
    layer = partial(layer)
    structured = partial(value.get('runtime', {}))
    return {**layer, **structured}

def merge(base, override):
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key == 'env':
            result[key] = {**result.get(key, {}), **value}
            result[key] = {k: v for k, v in result[key].items() if v is not None}
        else: result[key] = copy.deepcopy(value)
    return result

def overlaps(a, b):
    return a == b or a.startswith(b.rstrip('/')+'/') or b.startswith(a.rstrip('/')+'/')

def validate_code_mount(root):
    """Required repository binds must not expose host roots/system sockets either."""
    if any(overlaps(str(root), p) for p in ('/proc','/sys','/dev','/run','/var/run','/etc','/usr','/boot')):
        raise ValueError('代码仓不能是宿主机根目录或系统目录')
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        # Symlinks inside a bind resolve inside the container, not on the host.
        for name in dirs+files:
            child = Path(directory)/name
            if stat.S_ISSOCK(child.lstat().st_mode):
                raise ValueError('代码挂载不能包含 socket: '+str(child))

def validate(value, roots):
    value = partial(value)
    if value['cpus'] is not None and not math.isfinite(value['cpus']):
        raise ValueError('CPU 必须为有限正数')
    if not value['image'] or value['image'].startswith('-') or any(c.isspace() for c in value['image']):
        raise ValueError('请选择已加载的 Docker 镜像')
    gpu = value['gpu']
    if gpu['mode'] == 'device' and not gpu.get('devices'):
        raise ValueError('device 模式需要 GPU 编号')
    if gpu['mode'] != 'device' and gpu.get('devices'):
        raise ValueError('只有 device 模式允许 devices')
    workdir = PurePosixPath(value['workdir'])
    if not workdir.is_absolute() or '..' in workdir.parts:
        raise ValueError('workdir 须为容器绝对路径')
    value['workdir'] = str(workdir)
    for key, val in value['env'].items():
        if key.startswith('MLOPS_') or key in ('HOME', 'PYTHONUNBUFFERED', 'NVIDIA_VISIBLE_DEVICES', 'NVIDIA_DRIVER_CAPABILITIES'):
            raise ValueError('不能覆盖平台保留环境变量: '+key)
        if val is not None and '\x00' in val: raise ValueError('环境变量不能包含 NUL')
    mounts = []
    allowed = [Path(p).resolve() for p in roots]
    for item in value['mounts']:
        source, target = item['source'], item['target']
        if not Path(source).is_absolute(): raise ValueError('挂载源须为绝对路径')
        path = Path(source).resolve(strict=True)
        if not path.is_dir() or not any(path.is_relative_to(root) for root in allowed):
            raise ValueError('挂载源不在平台 allowlist 内: '+str(path))
        normalized = PurePosixPath('/'+target.lstrip('/')) if target.startswith('/') else PurePosixPath(target)
        if not normalized.is_absolute() or '..' in normalized.parts:
            raise ValueError('容器挂载路径须为绝对路径')
        target = str(normalized)
        if any(overlaps(target, p) for p in RESERVED): raise ValueError('不能覆盖平台或系统保留挂载')
        if any(overlaps(str(path), p) for p in ('/proc','/sys','/dev','/run','/var/run')):
            raise ValueError('不能挂载系统目录')
        if any(c in str(path)+target for c in (',','\n','\r','\x00')):
            raise ValueError('挂载路径包含不支持的字符')
        # A directory bind also exposes sockets below it; reject them, including symlinks.
        visited = set()
        for directory, dirs, files in os.walk(path, followlinks=True, onerror=lambda e: (_ for _ in ()).throw(e)):
            canonical = Path(directory).resolve()
            if canonical in visited:
                dirs[:] = []
                continue
            visited.add(canonical)
            for name in dirs+files:
                child = Path(directory)/name
                if child.is_symlink():
                    resolved = child.resolve()
                    if not any(resolved.is_relative_to(root) for root in allowed):
                        raise ValueError('挂载包含越界软链接: '+str(child))
                if child.exists() and stat.S_ISSOCK(child.stat().st_mode):
                    raise ValueError('挂载不能包含 socket: '+str(child))
        if any(overlaps(target, m['target']) for m in mounts): raise ValueError('挂载目标不能重复或嵌套')
        mounts.append({'source': str(path), 'target': target, 'read_only': item.get('read_only', False)})
    value['mounts'] = mounts
    return value

def resolve(definition, override=None):
    config = policy()
    result = merge(DEFAULTS, partial(config.get('defaults', {})))
    result = merge(result, module_layer(definition))
    result = merge(result, partial({} if override is None else override))
    return validate(result, config['mount_allowlist'])

def legacy_view(runtime):
    gpu = runtime['gpu']
    return {**runtime, 'gpus': 'all' if gpu['mode'] == 'all' else ','.join(gpu['devices']) if gpu['mode'] == 'device' else ''}
