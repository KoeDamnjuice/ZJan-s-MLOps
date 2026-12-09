import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

PLATFORM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLATFORM/'runner'))
import generic
import dispatch

class GenericTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.repo = self.base/'custom project'
        self.repo.mkdir()
        generic.STATE = self.base/'state'
        generic.JOBS = generic.STATE/'jobs'
        dispatch.JOBS = generic.JOBS
        (self.repo/'parameters.json').write_text('{"message":"hello"}')
        (self.repo/'launch.py').write_text('import json,os,sys\nfrom pathlib import Path\nc=json.loads(Path(sys.argv[1]).read_text())\nprint(c["message"],flush=True)\nPath(os.environ["MLOPS_RESULT_FILE"]).write_text(json.dumps({"accuracy":0.75}))\n')
        self.definition = {'id':'custom','title':'用户模块','description':'','repository':str(self.repo),'entrypoint':'launch.py','config':'parameters.json','schema':'',
                           'image':'ghcr.io/mlflow/mlflow:v3.18.0','gpus':'','network':'bridge','shm_size':'1g','mounts':[]}

    def tearDown(self): self.temp.cleanup()

    def test_empty_and_persistent_crud(self):
        self.assertEqual(generic.registry(), {})
        generic.update_module(self.definition)
        self.assertEqual(generic.registry()['custom'], self.definition)
        with self.assertRaises(ValueError): generic.update_module(self.definition)
        changed = dict(self.definition, title='Renamed')
        generic.update_module(changed, self.definition)
        generic.remove_module('custom', changed)
        self.assertTrue((self.repo/'launch.py').exists())
        self.assertEqual(generic.registry(), {})

    def test_discovery_no_guessing(self):
        self.assertEqual(generic.discover(str(self.repo))['selected']['config'],'parameters.json')
        (self.repo/'second.json').write_text('{}')
        self.assertNotIn('config',generic.discover(str(self.repo))['selected'])
        (self.repo/'mlops.json').write_text(json.dumps({'config':'second.json','entrypoint':'launch.py'}))
        self.assertEqual(generic.discover(str(self.repo))['selected']['config'],'second.json')

    def test_paths_and_duplicate_json(self):
        external=self.base/'outside.json';external.write_text('{}')
        (self.repo/'escape.json').symlink_to(external)
        for rel in ('../outside.json','escape.json',str(external)):
            with self.assertRaises(ValueError): generic.inside(self.repo,rel)
        for text in ('{"x":1,"x":2}','{"x":NaN}','{"x":1e999}'):
            with self.assertRaises(ValueError): generic.read_json(text)

    def test_validation_and_no_execution_on_save(self):
        (self.repo/'schema.json').write_text(json.dumps({'type':'object','properties':{'message':{'type':'string'}},'required':['message']}))
        self.definition['schema']='schema.json'
        generic.update_module(self.definition)
        self.assertFalse(generic.JOBS.exists())
        with self.assertRaises(ValueError): generic.prepare('custom',{'message':42})

    def test_run_snapshot_logs_result_failure(self):
        generic.update_module(self.definition)
        snapshot=generic.prepare('custom',{'message':'literal $(touch /tmp/NEVER) ; 日本語'})
        self.assertEqual(dispatch.run(snapshot),0)
        job=next(generic.JOBS.iterdir())
        self.assertIn('literal $(touch', (job/'output.log').read_text())
        self.assertEqual(generic.read(job/'status.json')['result'],{'accuracy':0.75})
        status=generic.read(job/'status.json')
        self.assertTrue(status['container_removed'])
        self.assertNotEqual(subprocess.run(['docker','inspect',status['container_id']],capture_output=True).returncode,0)
        command=generic.read(job/'container-command.json')['argv']
        self.assertTrue(any('dst=/workspace' in item for item in command))
        self.assertFalse(any('dst=/platform' in item for item in command))
        self.assertIn(snapshot['image_id'],command)
        self.assertEqual(generic.read(self.repo/'parameters.json'),{'message':'hello'})
        (self.repo/'launch.py').write_text('raise SystemExit(7)\n')
        with self.assertRaises(ValueError): dispatch.run(snapshot)
        self.assertEqual(dispatch.run(generic.prepare('custom',{})),7)
        statuses=[generic.read(p) for p in generic.JOBS.glob('*/status.json')]
        self.assertTrue(any(v.get('exit_code')==7 and v['state']=='failed' for v in statuses))

    def test_repo_lock(self):
        with generic.locked('busy'):
            with self.assertRaises(ValueError):
                with generic.locked('busy',nonblocking=True): pass

    def test_invalid_container_settings(self):
        for changes in ({'image':'missing-mlops-image:never-pull'}, {'gpus':'--privileged'}, {'network':'host'},
                        {'mounts':[{'source':str(self.repo),'target':'/workspace'}]},
                        {'mounts':[{'source':'/','target':'/host'}]}):
            with self.assertRaises(ValueError):generic.validate_definition(dict(self.definition,**changes))

    def test_runtime_inventory(self):
        from containers import inventory
        runtime=inventory()
        self.assertTrue(any(x['reference']==self.definition['image'] for x in runtime['images']))
        self.assertIn('bridge',runtime['networks'])

    def test_http_end_to_end(self):
        env=dict(os.environ,MLOPS_STATE_ROOT=str(generic.STATE),MLOPS_PORT='18781')
        proc=subprocess.Popen([sys.executable,str(PLATFORM/'web/server.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def api(route,body=None,origin=None):
            headers={'Content-Type':'application/json','X-MLOps-Client':'web'}
            if origin:headers['Origin']=origin
            request=urllib.request.Request('http://127.0.0.1:18781'+route,data=None if body is None else json.dumps(body).encode(),headers=headers)
            with urllib.request.urlopen(request,timeout=3) as response:return json.load(response)
        try:
            for _ in range(50):
                try: api('/api/catalog');break
                except OSError:time.sleep(.1)
            self.assertEqual(api('/api/catalog')['modules'],[])
            with self.assertRaises(urllib.error.HTTPError):api('/api/modules',{'module':self.definition},'http://evil.invalid')
            api('/api/modules',{'module':self.definition})
            self.assertEqual(len(api('/api/catalog')['modules']),1)
            metadata=api('/api/runtime/schema')
            self.assertFalse(metadata['schema']['additionalProperties'])
            body={'request_id':'sample','config':{'module':'custom','parameters':{'message':'HTTP hello'},
                  'runtime':{'gpu':{'mode':'none'},'cpus':1,'memory':'256m','network':'none','workdir':'/tmp','env':{'HTTP_TEST':'yes'}}}}
            preview=api('/api/validate',{'config':body['config']})
            self.assertEqual(preview['resolved_runtime']['cpus'],1)
            self.assertEqual(preview['resolved_runtime']['workdir'],'/tmp')
            self.assertIn('--cpus',preview['docker_argv'])
            with self.assertRaises(urllib.error.HTTPError):
                api('/api/validate',{'config':{**body['config'],'runtime':{'privileged':True}}})
            api('/api/jobs',body);api('/api/jobs',body)
            for _ in range(100):
                state=api('/api/submissions/sample')['status']
                if state['state'] in ('succeeded','failed'):break
                time.sleep(.1)
            self.assertEqual(state['state'],'succeeded')
            jobs=api('/api/jobs')['jobs'];self.assertEqual(len(jobs),1)
            detail=api('/api/jobs/'+jobs[0]['run_id'])
            self.assertIn('HTTP hello',detail['log'])
            self.assertEqual(detail['status']['result']['accuracy'],.75)
            self.assertEqual(detail['resolved_runtime'],preview['resolved_runtime'])
            self.assertEqual(detail['docker_command']['argv'],[x.replace('PREVIEW_RUN_ID',jobs[0]['run_id']) for x in preview['docker_argv']])
        finally:proc.terminate();proc.wait(timeout=5)

if __name__=='__main__':unittest.main(verbosity=2)

