"""Check API submission ownership, bounded files and idempotent dispatch."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('web_server',Path(__file__).resolve().parents[1]/'web/server.py')
web=importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)


class WebTests(unittest.TestCase):
    def test_reject_path_traversal(self):
        with self.assertRaises(ValueError):
            web.submit({'request_id':'../outside','config':{}})

    def test_duplicate_submission_dispatches_once(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(web,'SUBMISSIONS',Path(temp)), patch.object(web,'normalize'), patch.object(web.subprocess,'Popen') as launch:
            request={'request_id':'unique-123','config':{'module':'yolo'}}
            first=web.submit(request)
            second=web.submit(request)
            self.assertEqual(first['submission_id'],second['submission_id'])
            self.assertEqual(launch.call_count,1)
            self.assertIsInstance(launch.call_args.args[0],list)
            with self.assertRaises(ValueError):
                web.submit({'request_id':'unique-123','config':{'module':'swift'}})

    def test_invalid_config_never_launches(self):
        with patch.object(web,'normalize',side_effect=ValueError('invalid')), patch.object(web.subprocess,'Popen') as launch:
            with self.assertRaises(ValueError):web.submit({'request_id':'invalid','config':{'module':'yolo'}})
            launch.assert_not_called()

    def test_bounded_log_tail(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'output.log'
            file.write_bytes(b'a'*100000+b'end')
            result=web.tail(file)
            self.assertEqual(len(result),65536)
            self.assertTrue(result.endswith('end'))

    def test_origin_host_restrictions(self):
        handler=object.__new__(web.Handler)
        for headers,expected in [({'Host':'127.0.0.1:18780'},True),({'Host':'evil.test:18780'},False),({'Host':'127.0.0.1:18780','Origin':'https://evil.test'},False),({'Host':'localhost:18780','Origin':'http://localhost:18780'},True)]:
            handler.headers=headers
            self.assertEqual(handler.trusted(),expected)


if __name__=='__main__':unittest.main()
