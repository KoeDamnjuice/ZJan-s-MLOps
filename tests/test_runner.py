import json
from pathlib import Path
import sys
import tempfile
import unittest
import fcntl
import os
import subprocess
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runner'))
from core import ROOT, normalize, read_json, invocation, child_environment
from execute import execute


class RunnerTests(unittest.TestCase):
    def config(self,filename):
        return json.loads((ROOT/'configs/modules'/filename).read_text())

    def test_defaults_are_typed_and_input_not_mutated(self):
        source=self.config('yolo.json')
        source['parameters'].pop('batch',None)
        source.pop('runtime',None)
        result=normalize('yolo',source)
        self.assertEqual(result['parameters']['batch'],4)
        self.assertIs(result['runtime']['tracking'],True)
        self.assertNotIn('batch',source['parameters'])

    def test_unknown_parameter_rejected(self):
        config=self.config('yolo.json'); config['parameters']['epohs']=1
        with self.assertRaises(ValueError):normalize('yolo',config)

    def test_boolean_is_not_integer_and_string_not_number(self):
        for value in (True,'2',0):
            config=self.config('yolo.json');config['parameters']['epochs']=value
            with self.assertRaises(ValueError):normalize('yolo',config)

    def test_module_mismatch_and_missing_model(self):
        config=self.config('swift.json')
        with self.assertRaises(ValueError):normalize('yolo',config)
        del config['parameters']['preset']
        with self.assertRaises(ValueError):normalize('swift',config)

    def test_split_constraints(self):
        config=self.config('data.json');config['parameters']['ratios']=[0.8,0.2,0.2]
        with self.assertRaises(ValueError):normalize('data_transference',config)

    def test_output_path_escape_and_nested_dataset_rejected(self):
        config=self.config('swift.json')
        config['parameters']['overrides']['output_dir']='/data/ardic/storage/outputs/swift/../../../../outside'
        with self.assertRaises(ValueError):normalize('swift',config)
        config=self.config('data.json')
        config['parameters']['output']=config['parameters']['source']+'/generated'
        with self.assertRaises(ValueError):normalize('data_transference',config)

    def test_strict_json(self):
        for text in ('{"x":1,"x":2}','{"x":NaN}','{"x":1e999}'):
            with self.assertRaises(ValueError):read_json(text)

    def test_values_are_arguments_not_shell(self):
        config=self.config('data.json')
        config['parameters']['source']='/data/with spaces/$(touch sentinel); raw'
        config=normalize('data_transference',config)
        command=invocation('data_transference',config,'/tmp/config.json')
        self.assertIn(config['parameters']['source'],command)
        self.assertEqual(command[0],'python')

    def test_context_preserves_json_types(self):
        config=normalize('yolo',self.config('yolo.json'))
        env=child_environment('yolo',config,'id')
        self.assertIs(json.loads(env['ARDIC_PARAM_AMP']),True)
        self.assertEqual(json.loads(env['ARDIC_PARAMETERS_JSON']),config['parameters'])

    def test_tracking_switch(self):
        config=normalize('yolo',self.config('yolo.json'))
        self.assertIn('/platform/mlflow/train_yolo.py',invocation('yolo',config,'temp'))
        config['runtime']['tracking']=False
        self.assertIn('scripts/train.py',invocation('yolo',config,'temp'))

    def test_busy_service_is_rejected_before_dispatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with (root/'.yolo-dev.lock').open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                result=subprocess.run([sys.executable,str(ROOT/'runner/cli.py'),'yolo',str(ROOT/'configs/modules/yolo.json')],
                    env={**os.environ,'ARDIC_JOB_ROOT':directory},capture_output=True,text=True)
                self.assertEqual(result.returncode,2)
                self.assertIn('already has a runner job',result.stderr)
                self.assertFalse(any(p.is_dir() for p in root.iterdir()))

    def test_container_passes_config_and_propagates_failure(self):
        config=normalize('swift',self.config('swift.json'))
        def fake(command,env,cwd):
            self.assertEqual(cwd,'/workspace')
            params=json.loads(Path(command[-1]).read_text())
            self.assertEqual(params['model'],config['parameters']['model'])
            self.assertEqual(env['ARDIC_MODULE'],'swift')
            self.assertEqual(json.loads(env['ARDIC_PARAM_DATASET']),params['dataset'])
            return 7
        with patch('execute.subprocess.call',side_effect=fake):
            self.assertEqual(execute('swift',config,'run-test'),7)


if __name__=='__main__':unittest.main()
