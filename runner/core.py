"""Shared, framework-independent module contracts and invocation planning."""
import copy
import json
import math
import os
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def read_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result
    def reject(value):
        raise ValueError(f'Non-finite JSON value: {value}')
    result = json.loads(text, object_pairs_hook=pairs, parse_constant=reject)
    def finite(value):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError('Non-finite JSON number')
        if isinstance(value, dict):
            for child in value.values(): finite(child)
        elif isinstance(value, list):
            for child in value: finite(child)
    finite(result)
    return result


def registry():
    return read_json((ROOT/'modules/registry.json').read_text())


def descriptor(module):
    modules = registry()
    if module not in modules:
        raise ValueError(f'Unknown module {module!r}; choose: {", ".join(modules)}')
    return modules[module]


def schema(module):
    descriptor(module)
    if module == 'swift':
        from swift_presets import request_schema
        return request_schema()
    result = read_json((ROOT/'modules'/module/'schema.json').read_text())
    Draft202012Validator.check_schema(result)
    return result


def defaults(value, definition):
    if isinstance(value, dict):
        for key, prop in definition.get('properties', {}).items():
            if key not in value and 'default' in prop:
                value[key] = copy.deepcopy(prop['default'])
            if key in value: defaults(value[key], prop)
    return value


def normalize(module, config, resolved=False):
    if module == 'swift':
        from swift_presets import resolve_request, validate_snapshot
        return validate_snapshot(config) if resolved else resolve_request(config)
    definition = schema(module)
    result = defaults(copy.deepcopy(config), definition)
    errors = sorted(Draft202012Validator(definition).iter_errors(result), key=lambda e: str(list(e.absolute_path)))
    if errors:
        raise ValueError('\n'.join(f'{".".join(map(str,e.absolute_path)) or "$"}: {e.message}' for e in errors))
    params = result['parameters']
    if module == 'data_transference':
        if not math.isclose(sum(params['ratios']), 1.0, rel_tol=0, abs_tol=1e-9):
            raise ValueError('parameters.ratios: values must sum to 1')
        if params['source'].rstrip('/') == params['output'].rstrip('/'):
            raise ValueError('source and output must differ')
        if Path(params['output']).resolve().is_relative_to(Path(params['source']).resolve()):
            raise ValueError('output must not be nested inside the input dataset')
    output_key, output_root = {
        'data_transference': ('output', '/data/ardic/storage/datasets'),
        'yolo': ('project', '/data/ardic/storage/outputs/yolo'),
        'swift': ('output_dir', '/data/ardic/storage/outputs/swift'),
    }[module]
    target = Path(params[output_key]).resolve()
    base = Path(output_root).resolve()
    if target == base or not target.is_relative_to(base):
        raise ValueError(f'parameters.{output_key}: must be inside {base}')
    return result


def child_environment(module, config, run_id):
    env = os.environ.copy()
    env['ARDIC_MODULE'] = module
    env['ARDIC_RUN_ID'] = run_id
    env['ARDIC_CONFIG_JSON'] = json.dumps(config, ensure_ascii=False)
    env['ARDIC_PARAMETERS_JSON'] = json.dumps(config['parameters'], ensure_ascii=False)
    for key, value in config['parameters'].items():
        # JSON encoding preserves booleans, arrays and numbers without shell evaluation.
        env['ARDIC_PARAM_' + key.upper()] = json.dumps(value, ensure_ascii=False)
    return env


def invocation(module, config, temp_config, platform=Path('/platform')):
    """Fixed executable mapping; user values never become a shell program."""
    params = config['parameters']
    if module == 'data_transference':
        return ['python', 'scripts/prepare_data.py',
                '--source', params['source'], '--output', params['output'], '--classes', params['classes'],
                '--seed', str(params['seed']), '--ratios', *map(str, params['ratios'])]
    if module == 'yolo':
        script = str(platform/'mlflow/train_yolo.py') if config['runtime']['tracking'] else 'scripts/train.py'
        return ['python', script, '--config', str(temp_config)]
    if module == 'swift':
        script = str(platform/'mlflow/train_swift.py') if config['runtime']['tracking'] else 'scripts/train.py'
        return ['python', script, str(temp_config)]
    raise ValueError(module)
