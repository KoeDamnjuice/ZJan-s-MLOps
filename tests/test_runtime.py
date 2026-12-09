import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'runner'))
import runtime
import containers
import generic
import dispatch


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.data = self.base/'data'; self.data.mkdir()
        self.policy = {'defaults': {'image':'test:image', 'cpus':2, 'env':{'BASE':'yes','REMOVE':'yes'}}, 'mount_allowlist':[str(self.data)]}
        self.mock_policy = patch.object(runtime, 'policy', return_value=self.policy)
        self.mock_policy.start()

    def tearDown(self):
        self.mock_policy.stop(); self.temp.cleanup()

    def test_layering_and_legacy(self):
        old = {'image':'swift:old','gpus':'0,1','shm_size':'4g','network':'bridge','mounts':[]}
        result = runtime.resolve(old)
        self.assertEqual(result['gpu'], {'mode':'device','devices':['0','1']})
        self.assertEqual(result['cpus'], 2)
        definition = {**old, 'runtime':{'image':'yolo:new','env':{'REMOVE':None,'MODULE':'yes'}}}
        result = runtime.resolve(definition, {'image':'asr:task','gpu':{'mode':'none'},'cpus':None,'env':{'BASE':'task'}})
        self.assertEqual(result['image'], 'asr:task')
        self.assertIsNone(result['cpus'])
        self.assertEqual(result['env'], {'BASE':'task','MODULE':'yes'})
        self.assertEqual(result['shm_size'], '4g')
        self.assertEqual(runtime.resolve({'gpus':'all'})['gpu'], {'mode':'all'})
        self.assertEqual(runtime.resolve({'gpus':''})['gpu'], {'mode':'none'})

    def mount(self, source=None, target='/data'):
        return {'mounts':[{'source':str(source or self.data),'target':target,'read_only':True}]}

    def test_paths_allowlist_and_overlap(self):
        good = runtime.resolve({}, self.mount())
        self.assertTrue(good['mounts'][0]['read_only'])
        outside = self.base/'outside'; outside.mkdir()
        link = self.data/'escape'; link.symlink_to(outside)
        for override in (self.mount(outside), self.mount(link), self.mount()):
            with self.assertRaises(ValueError): runtime.resolve({}, override)
        link.unlink()
        for target in ('/', '//workspace', '/workspace', '/workspace/sub', '/mlops-run', '/proc','/etc','/usr','/var','/var/run/docker.sock','/x/../workspace'):
            with self.subTest(target=target), self.assertRaises(ValueError): runtime.resolve({}, self.mount(target=target))
        pair = self.mount();pair['mounts'].append({'source':str(self.data),'target':'/data/child'})
        with self.assertRaises(ValueError): runtime.resolve({}, pair)

    def test_sockets_and_nested_symlinks(self):
        nested=self.data/'nested';nested.mkdir()
        alias=self.data/'alias';alias.symlink_to(nested)
        sock=socket.socket(socket.AF_UNIX)
        try:
            sock.bind(str(nested/'docker.sock'))
            with self.assertRaises(ValueError): runtime.resolve({}, self.mount())
        finally:sock.close()

    def test_required_code_mount_rejects_system_and_socket(self):
        for root in ('/','/run','/var','/etc'):
            with self.subTest(root=root), self.assertRaises(ValueError): runtime.validate_code_mount(Path(root))
        sock=socket.socket(socket.AF_UNIX)
        try:
            sock.bind(str(self.base/'docker.sock'))
            with self.assertRaises(ValueError): runtime.validate_code_mount(self.base)
        finally:sock.close()

    def test_reject_privileges_and_bad_fields(self):
        invalid=[{'privileged':True},{'docker_args':['--privileged']},{'gpu':{'mode':'device','devices':[]}},
                 {'gpu':{'mode':'device','devices':['0','0']}},{'gpu':{'mode':'all','devices':['0']}},
                 {'cpus':0},{'cpus':True},{'memory':'-8g'},{'shm_size':'0g'},{'env':{'MLOPS_RUN_ID':'evil'}},
                 {'env':{'NVIDIA_VISIBLE_DEVICES':'all'}},{'env':{'BAD=KEY':'x'}},{'env':{'A':4}},
                 {'network':'--host'},{'workdir':'relative'},{'mounts':[{'source':str(self.data),'target':'/data','read_only':'false'}]}]
        for override in invalid:
            with self.subTest(override=override), self.assertRaises(ValueError): runtime.resolve({}, override)

    def test_argv_resources_env_and_required_mounts(self):
        repo=self.base/'code';repo.mkdir();(repo/'run.py').write_text('pass')
        resolved=runtime.resolve({}, {**self.mount(), 'cpus':4,'memory':'8g','network':'none','workdir':'/tmp','gpu':{'mode':'device','devices':['0','1']},'env':{'MLFLOW_TRACKING_URI':'http://mlflow:5000','LITERAL':'$(touch /tmp/NEVER); "quoted"'}})
        desc={'repository':str(repo),'entrypoint':'run.py',**runtime.legacy_view(resolved)}
        argv=containers.create_command(desc,'sha256:fixed',self.base/'job','test')
        for flag, value in [('--cpus','4'),('--memory','8g'),('--workdir','/tmp'),('--network','none'),('--gpus','"device=0,1"')]:
            self.assertEqual(argv[argv.index(flag)+1],value)
        self.assertIn('LITERAL=$(touch /tmp/NEVER); "quoted"',argv)
        self.assertIn('MLFLOW_TRACKING_URI=http://mlflow:5000',argv)
        self.assertIn('type=bind,src='+str(repo)+',dst=/workspace',argv)
        self.assertIn('/mlops-run/config.json',argv)
        self.assertIn('sha256:fixed',argv)
        self.assertTrue(any(x.endswith('dst=/data,readonly') for x in argv))
        desc['gpus']='';self.assertNotIn('--gpus',containers.create_command(desc,'sha256:fixed',self.base/'job','test'))


class RuntimeIntegrationTests(unittest.TestCase):
    def test_gpu_docker_create_inspect_without_start(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);(base/'run.py').write_text('pass')
            for mode, devices in [('all',None),('device',['0','1'])]:
                resolved=runtime.resolve({'image':'ghcr.io/mlflow/mlflow:v3.18.0','runtime':{
                    'gpu':{'mode':mode,**({'devices':devices} if devices else {})},'network':'none',
                    'cpus':1.5,'memory':'256m','shm_size':'64m'}})
                desc={'repository':str(base),'entrypoint':'run.py',**runtime.legacy_view(resolved)}
                command=containers.create_command(desc,desc['image'],base,'test-'+uuid.uuid4().hex)
                result=subprocess.run(command,capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stderr)
                container=result.stdout.strip()
                try:
                    info=json.loads(containers.docker('inspect',container))[0]
                    self.assertFalse(info['State']['Running'])
                    host=info['HostConfig'];request=host['DeviceRequests'][0]
                    self.assertEqual(request['Count'],-1 if mode=='all' else 0)
                    self.assertEqual(request['DeviceIDs'],devices)
                    self.assertEqual(host['NanoCpus'],1500000000)
                    self.assertEqual(host['Memory'],256*1024*1024)
                    self.assertEqual(host['ShmSize'],64*1024*1024)
                finally:containers.docker('rm',container)

    def test_cli_preview_execution_and_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);repo=base/'repo';repo.mkdir();data=base/'data';data.mkdir()
            (data/'input.txt').write_text('input')
            (repo/'run.py').write_text('import json,os,sys\nfrom pathlib import Path\nassert Path("/test-data/input.txt").read_text()=="input"\nassert os.getcwd()=="/tmp"\nassert os.environ["LITERAL"]=="$(touch /tmp/NEVER);ok"\nassert os.environ["MLFLOW_TRACKING_URI"]=="http://mlflow:5000"\nPath(os.environ["MLOPS_RESULT_FILE"]).write_text(json.dumps({"ok":True}))\nprint("runtime integration passed")\n')
            (repo/'job.json').write_text('{"runtime":{"tracking":true}}')
            state=base/'state';state.mkdir()
            definition={'id':'asr-test','title':'Runtime test','repository':str(repo),'entrypoint':'run.py','config':'job.json','schema':'','image':'ghcr.io/mlflow/mlflow:v3.18.0','gpus':'','network':'bridge','shm_size':'1g','mounts':[]}
            (state/'modules.json').write_text(json.dumps({'asr-test':definition}))
            policy=base/'policy.json';policy.write_text(json.dumps({'defaults':{},'mount_allowlist':[str(data)]}))
            override={'gpu':{'mode':'none'},'cpus':1,'memory':'256m','shm_size':'64m','network':'none','workdir':'/tmp','mounts':[{'source':str(data),'target':'/test-data','read_only':True}],'env':{'LITERAL':'$(touch /tmp/NEVER);ok','MLFLOW_TRACKING_URI':'http://mlflow:5000'}}
            config=base/'runtime.json';config.write_text(json.dumps(override))
            env={**os.environ,'MLOPS_STATE_ROOT':str(state),'MLOPS_RUNTIME_POLICY':str(policy)}
            command=[sys.executable,str(ROOT/'runner/cli.py'),'asr-test',str(repo/'job.json'),'--runtime',str(config)]
            dry=subprocess.run(command+['--dry-run'],env=env,capture_output=True,text=True)
            self.assertEqual(dry.returncode,0,dry.stderr)
            preview=json.loads(dry.stdout);self.assertTrue(preview['config']['runtime']['tracking'])
            self.assertFalse((state/'jobs').exists())
            done=subprocess.run(command,env=env,capture_output=True,text=True,timeout=45)
            self.assertEqual(done.returncode,0,done.stderr+done.stdout)
            run_id=json.loads(done.stdout)['run_id'];job=state/'jobs'/run_id
            actual=json.loads((job/'container-command.json').read_text())['argv']
            self.assertEqual([x.replace('PREVIEW_RUN_ID',run_id) for x in preview['docker_argv']],actual)
            self.assertEqual(json.loads((job/'resolved-runtime.json').read_text()),preview['resolved_runtime'])
            self.assertEqual(json.loads((job/'request.json').read_text())['resolved_runtime'],preview['resolved_runtime'])
            status=json.loads((job/'status.json').read_text());self.assertTrue(status['result']['ok']);self.assertTrue(status['container_removed'])

if __name__=='__main__':unittest.main(verbosity=2)
