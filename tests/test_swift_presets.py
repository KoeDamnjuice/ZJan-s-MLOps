import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runner'))
from core import normalize, schema
from swift_presets import parameter_schema,merge,list_presets


class PresetTests(unittest.TestCase):
    def setUp(self):
        definition=parameter_schema()
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'examples').mkdir();(self.root/'schemas').mkdir()
        (self.root/'schemas/parameters.schema.json').write_text(json.dumps(definition))
        self.template={'model':'local-model','dataset':['original.jsonl'],'output_dir':'runs/preset-test',
                       'learning_rate':0.002,'lora_rank':4,'target_modules':['q_proj','v_proj']}
        self.file=self.root/'examples/demo.json';self.file.write_text(json.dumps(self.template))
        self.patcher=patch('swift_presets.repo_root',return_value=self.root)
        self.patcher.start();self.addCleanup(self.patcher.stop)

    def request(self,overrides=None):
        return {'schema_version':1,'module':'swift','parameters':{'preset':'demo','overrides':overrides or {}}}

    def test_template_values_win_over_schema_defaults(self):
        result=normalize('swift',self.request())
        self.assertEqual(result['parameters']['learning_rate'],0.002)
        self.assertEqual(result['parameters']['lora_rank'],4)
        self.assertEqual(result['parameters']['output_dir'],'/data/ardic/storage/outputs/swift/preset-test')

    def test_overrides_win_and_arrays_replace(self):
        result=normalize('swift',self.request({'learning_rate':0.0003,'target_modules':['all-linear']}))
        self.assertEqual(result['parameters']['learning_rate'],0.0003)
        self.assertEqual(result['parameters']['target_modules'],['all-linear'])
        self.assertEqual(json.loads(self.file.read_text()),self.template)

    def test_empty_override_does_not_get_training_defaults(self):
        fields=schema('swift')['properties']['parameters']['properties']['overrides']['properties']
        self.assertNotIn('default',fields['learning_rate'])

    def test_bad_type_unknown_field_and_null_rejected(self):
        for override in ({'learning_rate':'fast'},{'epohs':3},{'dataset':None}):
            with self.assertRaises(ValueError):normalize('swift',self.request(override))

    def test_unknown_and_traversal_preset_rejected(self):
        for name in ('missing','../demo','/tmp/demo','demo.json'):
            request=self.request();request['parameters']['preset']=name
            with self.assertRaises(ValueError):normalize('swift',request)

    def test_symlink_cannot_escape_examples(self):
        outside=self.root/'external.json';outside.write_text(json.dumps(self.template))
        (self.root/'examples/escape.json').symlink_to(outside)
        self.assertNotIn('escape',list_presets())
        request=self.request();request['parameters']['preset']='escape'
        with self.assertRaises(ValueError):normalize('swift',request)

    def test_frozen_snapshot_does_not_reread_preset(self):
        digest=hashlib.sha256(self.file.read_bytes()).hexdigest()
        result=normalize('swift',self.request())
        self.file.unlink()
        frozen=normalize('swift',result,resolved=True)
        self.assertEqual(frozen,result)
        self.assertEqual(frozen['provenance']['preset_sha256'],digest)

    def test_request_cannot_submit_resolved_snapshot(self):
        result=normalize('swift',self.request())
        with self.assertRaises(ValueError):normalize('swift',result)

    def test_nested_dictionary_merge(self):
        self.assertEqual(merge({'a':{'b':1,'c':2}},{'a':{'c':3}}),{'a':{'b':1,'c':3}})

    def test_invalid_preset_parameter_rejected(self):
        self.template['unknown_hyperparameter']=1
        self.file.write_text(json.dumps(self.template))
        with self.assertRaises(ValueError):normalize('swift',self.request())


if __name__=='__main__':unittest.main()
