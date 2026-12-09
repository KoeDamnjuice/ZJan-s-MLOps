"""User-owned local projects; no training framework knowledge."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import fcntl
from contextlib import contextmanager
from jsonschema import Draft202012Validator

STATE = Path(os.environ.get('MLOPS_STATE_ROOT', '/data/ardic/logs/platform'))
JOBS = Path(os.environ.get('ARDIC_JOB_ROOT', str(STATE/'jobs')))
ID = re.compile(r'^[A-Za-z0-9_-]{1,100}$')
LIMIT = 262144

def read_json(text):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result: raise ValueError('重复 JSON 键: '+k)
            result[k] = v
        return result
    def reject(value): raise ValueError('非有限数值: '+value)
    result = json.loads(text, object_pairs_hook=pairs, parse_constant=reject)
    # Also catches floating point overflow such as 1e999.
    json.dumps(result, allow_nan=False)
    return result

def read(path):
    if path.stat().st_size > LIMIT: raise ValueError('文件超过 256 KiB')
    return read_json(path.read_text(encoding='utf-8-sig'))

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name)
    try:
        with os.fdopen(fd, 'w') as out:
            json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)

@contextmanager
def locked(name, nonblocking=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE/('.'+name+'.lock')).open('a') as stream:
        try: fcntl.flock(stream, fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
        except BlockingIOError: raise ValueError('该仓库已有运行任务，请等待完成')
        yield

def registry():
    path = STATE/'modules.json'
    return read(path) if path.exists() else {}

def repository(value):
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError('请填写服务器上的绝对目录路径')
    root = Path(value).resolve(strict=True)
    if not root.is_dir(): raise ValueError('代码仓目录不存在')
    return root

def inside(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError('文件路径必须相对于仓库目录')
    file = (root/relative).resolve(strict=True)
    if not file.is_relative_to(root) or not file.is_file():
        raise ValueError('文件必须位于仓库内部')
    return file

def discover(value):
    root = repository(value)
    manifest = root/'mlops.json'
    declared = read(inside(root, 'mlops.json')) if manifest.exists() else {}
    if not isinstance(declared, dict): raise ValueError('mlops.json 必须是对象')
    excluded = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'datasets', 'weights', 'runs', 'cache', 'artifacts'}
    configs, scripts = [], []
    count = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        depth = len(Path(directory).relative_to(root).parts)
        dirs[:] = sorted(d for d in dirs if d not in excluded and not d.startswith('.') and depth < 4)
        for name in sorted(files):
            count += 1
            if count > 5000: break
            file = Path(directory)/name
            if file.is_symlink() or not file.is_file(): continue
            rel = file.relative_to(root).as_posix()
            if file.suffix == '.json' and name != 'mlops.json' and not name.endswith('.schema.json'):
                if file.stat().st_size <= LIMIT:
                    try:
                        if isinstance(read(file), dict): configs.append(rel)
                    except (ValueError, OSError): pass
            if file.suffix in ('.sh', '.py'): scripts.append(rel)
        if count > 5000: break
    selected = {k: declared[k] for k in ('entrypoint', 'config', 'schema') if declared.get(k)}
    for value in selected.values(): inside(root, value)
    if not selected.get('config') and len(configs) == 1: selected['config'] = configs[0]
    return {'repository': str(root), 'selected': selected, 'configs': configs, 'scripts': scripts,
            'truncated': count > 5000, 'declared': bool(declared)}

def validate_definition(value, runtime_override=None):
    if not isinstance(value, dict): raise ValueError('模块必须为对象')
    if set(value) & {'privileged', 'devices', 'cap_add', 'pid', 'ipc', 'security_opt', 'docker_args', 'args', 'volumes'}:
        raise ValueError('禁止任意 Docker 权限或参数，请使用 Container Runtime 配置')
    result = {k: value.get(k, '') for k in ('id', 'title', 'description', 'repository', 'entrypoint', 'config', 'schema')}
    if not all(isinstance(v, str) for v in result.values()): raise ValueError('模块字段必须为文本')
    if not ID.fullmatch(result['id']): raise ValueError('无效模块 ID')
    if not result['title'].strip() or len(result['title']) > 120: raise ValueError('请填写模块名称（最多 120 字）')
    root = repository(result['repository'])
    from runtime import validate_code_mount
    validate_code_mount(root)
    result['repository'] = str(root)
    entry = inside(root, result['entrypoint'])
    if entry.suffix not in ('.sh', '.py') and not os.access(entry, os.X_OK):
        raise ValueError('入口须为 .sh、.py 或可执行文件')
    config = read(inside(root, result['config']))
    if not isinstance(config, dict): raise ValueError('参数文件必须为 JSON 对象')
    if result['schema']:
        definition = read(inside(root, result['schema']))
        # No remote schema fetching: project schemas must be self-contained.
        def references(obj):
            if isinstance(obj, dict):
                if '$ref' in obj and not obj['$ref'].startswith('#'): raise ValueError('Schema 仅支持文件内引用')
                for item in obj.values(): references(item)
            elif isinstance(obj, list):
                for item in obj: references(item)
        references(definition)
        Draft202012Validator.check_schema(definition)
    from containers import settings
    settings(value, runtime_override)
    # Preserve sparse defaults and legacy definitions; never freeze platform defaults on save.
    from runtime import LEGACY, partial
    result.update({k:value[k] for k in LEGACY if k in value})
    if 'runtime' in value: result['runtime'] = partial(value['runtime'])
    if ',' in str(root) or '\n' in str(root): raise ValueError('仓库路径不能含逗号或换行')
    return result

def update_module(value, expected=None):
    desc = validate_definition(value)
    with locked('modules'):
        modules = registry()
        if modules.get(desc['id']) != expected: raise ValueError('模块已被修改，请刷新后重试')
        modules[desc['id']] = desc
        save(STATE/'modules.json', modules)
    return desc

def remove_module(key, expected):
    with locked('modules'):
        modules = registry()
        if key not in modules or modules[key] != expected: raise ValueError('模块已被修改，请刷新后重试')
        del modules[key]
        save(STATE/'modules.json', modules)

def schema(desc):
    root = repository(desc['repository'])
    return read(inside(root, desc['schema'])) if desc.get('schema') else {}

def catalog_item(desc):
    checked = validate_definition(desc)
    from containers import settings
    resolved, _ = settings(checked)
    return dict(checked, resolved_runtime={k:v for k,v in resolved.items() if k != 'gpus'}, definition=desc, schema=schema(checked),
                config=read(inside(repository(checked['repository']), checked['config'])))

def prepare(module, config, runtime=None):
    desc = validate_definition(registry()[module], runtime)
    if not isinstance(config, dict): raise ValueError('配置必须为 JSON 对象')
    json.dumps(config, allow_nan=False)
    errors = list(Draft202012Validator(schema(desc)).iter_errors(config))
    if errors: raise ValueError('\n'.join(f'{list(e.path)}: {e.message}' for e in errors[:10]))
    entry = inside(repository(desc['repository']), desc['entrypoint'])
    from containers import settings
    resolved, image_id = settings(desc, runtime)
    resolved_runtime = {k:v for k,v in resolved.items() if k != 'gpus'}
    desc.update(resolved)
    desc['runtime'] = resolved_runtime
    from containers import create_command
    preview = create_command(desc, image_id, JOBS/'PREVIEW_RUN_ID', 'PREVIEW_RUN_ID')
    return {'definition': desc, 'config': config, 'image_id': image_id,
            'resolved_runtime': resolved_runtime, 'docker_argv': preview,
            'entry_sha256': hashlib.sha256(entry.read_bytes()).hexdigest()}
