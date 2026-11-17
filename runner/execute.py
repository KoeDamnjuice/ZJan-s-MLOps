"""Container boundary: read and validate one config from stdin, then run one module."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from core import normalize, read_json, child_environment, invocation


def execute(module, config, run_id):
    config = normalize(module, config, resolved=True)
    env = child_environment(module, config, run_id)
    env['PYTHONUNBUFFERED'] = '1'
    with tempfile.TemporaryDirectory(prefix='ardic-module-') as tmp:
        path = Path(tmp)/'parameters.json'
        path.write_text(json.dumps(config['parameters'], ensure_ascii=False))
        env['ARDIC_CONFIG_FILE'] = str(path)
        command = invocation(module, config, path)
        print(json.dumps({'event':'module_started','module':module,'run_id':run_id,'command':command}), flush=True)
        return subprocess.call(command, env=env, cwd='/workspace')


if __name__ == '__main__':
    try:
        envelope = read_json(sys.stdin.read())
        raise SystemExit(execute(sys.argv[1], envelope['config'], envelope['run_id']))
    except (ValueError, KeyError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
