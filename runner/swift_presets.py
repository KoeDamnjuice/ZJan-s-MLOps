"""Resolve SWIFT-owned presets once; container execution uses the frozen snapshot."""
import copy
import hashlib
import re
from pathlib import Path
from jsonschema import Draft202012Validator

NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')


def repo_root():
    from core import ROOT
    if ROOT == Path('/platform'):
        return Path('/workspace')
    return ROOT.parent/'ardic-swift-training'


def parameter_schema():
    from core import read_json
    result = read_json((repo_root()/'schemas/parameters.schema.json').read_text())
    Draft202012Validator.check_schema(result)
    return result


def strip_defaults(value):
    if isinstance(value, dict):
        return {k:strip_defaults(v) for k,v in value.items() if k!='default'}
    if isinstance(value, list):return [strip_defaults(v) for v in value]
    return value


def list_presets():
    directory = (repo_root()/'examples').resolve()
    return sorted(f.stem for f in directory.glob('*.json')
                  if NAME.fullmatch(f.stem) and f.resolve().is_relative_to(directory) and f.is_file())


def request_schema():
    from core import ROOT, read_json
    definition = read_json((ROOT/'modules/swift/schema.json').read_text())
    override = strip_defaults(parameter_schema())
    override.pop('required', None)
    override.pop('$schema', None)
    override['default'] = {}
    definition['properties']['parameters']['properties']['overrides'] = override
    return definition


def validate(value, definition):
    errors = sorted(Draft202012Validator(definition).iter_errors(value),key=lambda e:str(list(e.absolute_path)))
    if errors:
        raise ValueError('\n'.join(f'{".".join(map(str,e.absolute_path)) or "$"}: {e.message}' for e in errors))


def merge(base, overrides):
    result=copy.deepcopy(base)
    for key,value in overrides.items():
        if isinstance(value,dict) and isinstance(result.get(key),dict):
            result[key]=merge(result[key],value)
        else:result[key]=copy.deepcopy(value)
    return result


def validate_snapshot(config):
    """Do not reread the preset or reapply defaults after host resolution."""
    from core import ROOT,read_json
    definition=read_json((ROOT/'modules/swift/schema.json').read_text())
    definition['properties']['parameters']=parameter_schema()
    definition['properties']['provenance']={
        'type':'object','additionalProperties':False,
        'properties':{'preset':{'type':'string','pattern':NAME.pattern},
                      'preset_sha256':{'type':'string','pattern':'^[a-f0-9]{64}$'}},
        'required':['preset','preset_sha256']}
    definition['required']+=['runtime','provenance']
    validate(config,definition)
    target=Path(config['parameters']['output_dir']).resolve()
    base=Path('/data/ardic/storage/outputs/swift').resolve()
    if target==base or not target.is_relative_to(base):
        raise ValueError(f'parameters.output_dir: must be inside {base}')
    return copy.deepcopy(config)


def resolve_request(config):
    from core import defaults,read_json
    request=defaults(copy.deepcopy(config),request_schema())
    validate(request,request_schema())
    name=request['parameters']['preset']
    directory=(repo_root()/'examples').resolve()
    file=directory/(name+'.json')
    if not file.resolve().is_relative_to(directory):
        raise ValueError('Preset must stay inside the SWIFT examples directory')
    if not file.is_file():raise ValueError(f'Unknown SWIFT preset: {name}')
    raw=file.read_bytes()
    template=read_json(raw.decode('utf-8-sig'))
    if not isinstance(template,dict):raise ValueError('Preset must contain a JSON object')
    params=defaults(merge(template,request['parameters']['overrides']),parameter_schema())
    # Legacy templates use runs/... relative to the training checkout. Resolve that
    # established storage mapping explicitly, without changing the template on disk.
    out=params.get('output_dir')
    if isinstance(out,str) and out.startswith('runs/'):
        params['output_dir']=str(Path('/data/ardic/storage/outputs/swift')/out[len('runs/'):])
    resolved={'schema_version':1,'module':'swift','parameters':params,'runtime':request['runtime'],
              'provenance':{'preset':name,'preset_sha256':hashlib.sha256(raw).hexdigest()}}
    return validate_snapshot(resolved)
