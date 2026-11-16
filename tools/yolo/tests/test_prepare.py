import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from prepare_data import convert


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.raw = self.root/'raw'
        self.raw.mkdir()
        self.classes = self.root/'classes.json'
        self.classes.write_text('["scratch"]')
        for i in range(12):
            Image.new('RGB', (100, 80), (i, 30, 70)).save(self.raw/f'{i}.png')
            d = dict(imagePath=f'{i}.png', imageWidth=100, imageHeight=80,
                     shapes=[dict(label='scratch', shape_type='rectangle', points=[[10, 20], [30, 60]])] if i else [])
            (self.raw/f'{i}.json').write_text(json.dumps(d))

    def run_convert(self, name):
        convert(self.raw, self.root/name, self.classes)
        return json.loads((self.root/name/'manifest.json').read_text())

    def test_reproducible_image_split_and_geometry(self):
        a, b = self.run_convert('one'), self.run_convert('two')
        self.assertEqual(a, b)
        self.assertEqual(a['schema'], 2)
        self.assertEqual(a['split_unit'], 'image')
        self.assertNotIn('groups_sha256', a)
        self.assertTrue(all('group' not in sample for sample in a['samples']))
        self.assertEqual(len({sample['annotation'] for sample in a['samples']}), 12)
        self.assertEqual({split: value['images'] for split, value in a['summary'].items()},
                         {'train': 10, 'val': 1, 'test': 1})
        labels = [p.read_text().strip() for p in (self.root/'one/labels').rglob('*.txt')]
        self.assertIn('', labels)
        self.assertIn('0 0.200000000 0.500000000 0.200000000 0.500000000', labels)
        with self.assertRaises(ValueError):
            self.run_convert('one')

    def test_cli_without_groups(self):
        script = Path(__file__).resolve().parents[1]/'scripts/prepare_data.py'
        subprocess.run([sys.executable, str(script), '--source', str(self.raw),
                        '--output', str(self.root/'cli'), '--classes', str(self.classes),
                        '--seed', '42', '--ratios', '0.5', '0.25', '0.25'],
                       check=True, capture_output=True, text=True)
        manifest = json.loads((self.root/'cli/manifest.json').read_text())
        self.assertEqual(manifest['seed'], 42)
        self.assertEqual({s: v['images'] for s, v in manifest['summary'].items()},
                         {'train': 6, 'val': 3, 'test': 3})

    def test_minimum_images_and_empty_source(self):
        small = self.root/'small'
        small.mkdir()
        with self.assertRaisesRegex(ValueError, 'At least 3'):
            convert(small, self.root/'empty-output', self.classes)
        for i in range(3):
            for ext in ('.json', '.png'):
                (small/f'{i}{ext}').write_bytes((self.raw/f'{i}{ext}').read_bytes())
            if i == 1:
                with self.assertRaisesRegex(ValueError, 'At least 3'):
                    convert(small, self.root/'two-output', self.classes)
        convert(small, self.root/'three-output', self.classes)
        manifest = json.loads((self.root/'three-output/manifest.json').read_text())
        self.assertEqual([v['images'] for v in manifest['summary'].values()], [1, 1, 1])

    def test_invalid_label_fails_without_output(self):
        f = self.raw/'1.json'
        d = json.loads(f.read_text())
        d['shapes'][0]['label'] = 'unknown'
        f.write_text(json.dumps(d))
        with self.assertRaises(ValueError):
            self.run_convert('bad')
        self.assertFalse((self.root/'bad').exists())

    def test_duplicate_content_rejected(self):
        (self.raw/'1.png').write_bytes((self.raw/'2.png').read_bytes())
        with self.assertRaises(ValueError):
            self.run_convert('bad')

    def test_polygon_and_bounds(self):
        f = self.raw/'1.json'
        d = json.loads(f.read_text())
        d['shapes'][0].update(shape_type='polygon', points=[[10, 20], [30, 20], [20, 60]])
        f.write_text(json.dumps(d))
        self.run_convert('polygon')
        d['shapes'][0]['points'][0][0] = -1
        f.write_text(json.dumps(d))
        with self.assertRaises(ValueError):
            self.run_convert('bad')


if __name__ == '__main__':
    unittest.main()
