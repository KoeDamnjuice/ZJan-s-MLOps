import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

PLATFORM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLATFORM / 'runner'))
import generic


class RunControlsAndStaticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.repo = self.base / 'control-project'
        self.repo.mkdir()
        self.state = self.base / 'state'
        (self.repo / 'parameters.json').write_text(json.dumps({'sleep': 0, 'message': 'first'}))
        (self.repo / 'launch.py').write_text(
            'import json, os, sys, time\n'
            'from pathlib import Path\n'
            'cfg = json.loads(Path(sys.argv[1]).read_text())\n'
            'print("MSG:" + cfg["message"], flush=True)\n'
            'if cfg.get("sleep", 0) > 0:\n'
            '    time.sleep(cfg["sleep"])\n'
            'Path(os.environ["MLOPS_RESULT_FILE"]).write_text(json.dumps({"message": cfg["message"]}))\n'
        )
        self.definition = {
            'id': 'ctrl-mod',
            'title': '控制测试模块',
            'description': '',
            'repository': str(self.repo),
            'entrypoint': 'launch.py',
            'config': 'parameters.json',
            'schema': '',
            'runtime': {
                'image': 'ghcr.io/mlflow/mlflow:v3.18.0',
                'gpu': {'mode': 'none'},
                'network': 'none',
                'shm_size': '64m',
                'mounts': [],
            },
        }
        self.port = '18784'
        env = dict(os.environ, MLOPS_STATE_ROOT=str(self.state), MLOPS_PORT=self.port)
        self.proc = subprocess.Popen(
            [sys.executable, str(PLATFORM / 'web/server.py')],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            try:
                self.api('/api/catalog')
                break
            except OSError:
                time.sleep(0.1)

    def tearDown(self):
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.temp.cleanup()

    def api(self, route, body=None):
        headers = {'Content-Type': 'application/json', 'X-MLOps-Client': 'web'}
        req = urllib.request.Request(
            f'http://127.0.0.1:{self.port}{route}',
            data=None if body is None else json.dumps(body).encode(),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.load(resp)

    def test_static_assets_and_pixel_font(self):
        for route, expected_mime in (
            ('/', 'text/html'),
            ('/style.css', 'text/css'),
            ('/themes.css', 'text/css'),
            ('/minimal.css', 'text/css'),
            ('/app.js', 'text/javascript'),
            ('/i18n.js', 'text/javascript'),
            ('/pixel.woff2', 'font/woff2'),
        ):
            with urllib.request.urlopen(f'http://127.0.0.1:{self.port}{route}', timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(expected_mime, resp.headers.get('Content-Type', ''))
                self.assertIn("font-src 'self'", resp.headers.get('Content-Security-Policy', ''))
                self.assertGreater(len(resp.read()), 64)

    def test_stop_restart_and_delete_lifecycle(self):
        self.api('/api/modules', {'module': self.definition})

        # 1. Start a long-running task and verify delete/restart are blocked while running.
        self.api('/api/jobs', {
            'request_id': 'long-run',
            'config': {'module': 'ctrl-mod', 'parameters': {'sleep': 30, 'message': 'frozen-snap'}},
        })
        run_id = None
        for _ in range(100):
            jobs = self.api('/api/jobs')['jobs']
            if jobs and jobs[0]['state'] == 'running':
                run_id = jobs[0]['run_id']
                break
            time.sleep(0.15)
        self.assertIsNotNone(run_id, 'Job did not enter running state in time')

        for forbidden in ('delete', 'restart'):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.api(f'/api/jobs/{run_id}/{forbidden}', {'request_id': ' premature'})
            self.assertEqual(ctx.exception.code, 400)

        # 2. Stop the running task and confirm container is stopped & state becomes stopped.
        stop_res = self.api(f'/api/jobs/{run_id}/stop', {})
        self.assertEqual(stop_res['stopped'], run_id)
        stopped_detail = self.api(f'/api/jobs/{run_id}')
        self.assertEqual(stopped_detail['status']['state'], 'stopped')

        # 3. Mutate repo config on disk, update frozen script sleep via quick job, and test restart snapshot fidelity.
        self.api('/api/jobs', {
            'request_id': 'quick-orig',
            'config': {'module': 'ctrl-mod', 'parameters': {'sleep': 0, 'message': 'snapshot-preserved'}},
        })
        quick_run_id = None
        for _ in range(100):
            sub = self.api('/api/submissions/quick-orig')['status']
            if sub['state'] == 'succeeded':
                quick_run_id = sub['run_id']
                break
            time.sleep(0.1)
        self.assertIsNotNone(quick_run_id)

        # Change default parameters.json on disk; restart must still replay 'snapshot-preserved'.
        (self.repo / 'parameters.json').write_text(json.dumps({'sleep': 0, 'message': 'disk-mutated'}))
        restarted = self.api(f'/api/jobs/{quick_run_id}/restart', {'request_id': 'quick-restarted'})
        self.assertEqual(restarted['submission_id'], 'quick-restarted')
        for _ in range(100):
            sub = self.api('/api/submissions/quick-restarted')['status']
            if sub['state'] == 'succeeded':
                restarted_run_id = sub['run_id']
                break
            time.sleep(0.1)
        restarted_detail = self.api(f'/api/jobs/{restarted_run_id}')
        self.assertEqual(restarted_detail['status']['result']['message'], 'snapshot-preserved')
        self.assertEqual(restarted_detail['module'], 'ctrl-mod')
        self.assertEqual(restarted_detail['parameters']['message'], 'snapshot-preserved')

        # 3b. Restart with modified parameters and runtime overrides, and verify original snapshot stays intact.
        with self.assertRaises(urllib.error.HTTPError) as bad_ctx:
            self.api(f'/api/jobs/{quick_run_id}/restart', {'request_id': 'bad-params', 'parameters': ['not-an-object']})
        self.assertEqual(bad_ctx.exception.code, 400)

        edited = self.api(
            f'/api/jobs/{quick_run_id}/restart',
            {
                'request_id': 'quick-edited',
                'parameters': {'sleep': 0, 'message': 'user-modified-on-restart'},
                'runtime': {'gpu': {'mode': 'none'}, 'network': 'none', 'shm_size': '128m', 'env': {'RESTART_EDIT': '1'}},
            },
        )
        self.assertEqual(edited['submission_id'], 'quick-edited')
        edited_run_id = None
        for _ in range(100):
            sub = self.api('/api/submissions/quick-edited')['status']
            if sub['state'] == 'succeeded':
                edited_run_id = sub['run_id']
                break
            time.sleep(0.1)
        self.assertIsNotNone(edited_run_id)
        edited_detail = self.api(f'/api/jobs/{edited_run_id}')
        self.assertEqual(edited_detail['status']['result']['message'], 'user-modified-on-restart')
        self.assertEqual(edited_detail['resolved_runtime']['shm_size'], '128m')
        self.assertEqual(edited_detail['resolved_runtime']['env']['RESTART_EDIT'], '1')
        # Original job's saved parameters snapshot must remain untouched.
        self.assertEqual(self.api(f'/api/jobs/{quick_run_id}')['parameters']['message'], 'snapshot-preserved')

        # 4. Delete record: hidden from API, but log file on disk is preserved.
        log_file = self.state / 'jobs' / quick_run_id / 'output.log'
        self.assertTrue(log_file.is_file())
        del_res = self.api(f'/api/jobs/{quick_run_id}/delete', {})
        self.assertEqual(del_res['deleted'], quick_run_id)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.api(f'/api/jobs/{quick_run_id}')
        self.assertEqual(ctx.exception.code, 404)
        listed_ids = [j['run_id'] for j in self.api('/api/jobs')['jobs']]
        self.assertNotIn(quick_run_id, listed_ids)
        self.assertTrue(log_file.is_file(), 'Deletion must preserve underlying log artifacts')

    def test_gpu_monitor_live_and_dynamic_count(self):
        sys.path.insert(0, str(PLATFORM / 'web'))
        from gpu_monitor import parse_nvidia_smi_xml

        # 1. Verify live /api/gpus telemetry on host
        live = self.api('/api/gpus')
        self.assertTrue(live['available'])
        self.assertGreaterEqual(live['count'], 1)
        self.assertEqual(len(live['gpus']), live['count'])
        self.assertGreater(live['gpus'][0]['memory_total_mib'], 0)

        # 2. Verify dynamic N GPU count parsing (e.g., N=3 with active processes)
        def gpu_xml(i, used):
            return (
                f'<gpu id="0000:0{i}:00.0"><product_name>NVIDIA H20</product_name>'
                f'<product_architecture>Hopper</product_architecture><uuid>GPU-TEST-{i}</uuid>'
                f'<minor_number>{i}</minor_number><performance_state>P0</performance_state>'
                f'<fb_memory_usage><total>97871 MiB</total><reserved>515 MiB</reserved>'
                f'<used>{used} MiB</used><free>{97356 - used} MiB</free></fb_memory_usage>'
                f'<utilization><gpu_util>{i * 25} %</gpu_util><memory_util>10 %</memory_util></utilization>'
                f'<temperature><gpu_temp>{32 + i} C</gpu_temp><memory_temp>{38 + i} C</memory_temp></temperature>'
                f'<gpu_power_readings><instant_power_draw>{75 + i * 50}.5 W</instant_power_draw>'
                f'<current_power_limit>500.00 W</current_power_limit></gpu_power_readings>'
                f'<clocks><graphics_clock>1980 MHz</graphics_clock><sm_clock>1980 MHz</sm_clock><mem_clock>2619 MHz</mem_clock></clocks>'
                f'<processes><process_info><pid>{1000 + i}</pid><type>C</type><process_name>python3</process_name>'
                f'<used_memory>{used} MiB</used_memory></process_info></processes></gpu>'
            )

        xml3 = (
            '<?xml version="1.0"?><nvidia_smi_log><driver_version>580.159.03</driver_version>'
            '<cuda_version>13.0</cuda_version>'
            + gpu_xml(0, 10000) + gpu_xml(1, 48935) + gpu_xml(2, 85000)
            + '</nvidia_smi_log>'
        )
        parsed = parse_nvidia_smi_xml(xml3, 'RAW_SMI')
        self.assertEqual(parsed['count'], 3)
        self.assertEqual(len(parsed['gpus']), 3)
        self.assertEqual(len(parsed['processes']), 3)
        self.assertAlmostEqual(parsed['gpus'][1]['memory_percent'], round(48935 / 97871 * 100, 2))
        self.assertEqual(parsed['gpus'][2]['gpu_util'], 50)
        self.assertEqual(parsed['raw'], 'RAW_SMI')


if __name__ == '__main__':
    unittest.main(verbosity=2)
