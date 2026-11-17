from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'mlflow'))
from yolo_tracking import metrics


class MetricTests(unittest.TestCase):
    def test_yolo_names_and_nonfinite_values(self):
        self.assertEqual(metrics({'metrics/mAP50(B)': 0.5, 'train/box_loss': 1.0,
                                  'bad': float('nan'), 'text': 'skip'}),
                         {'metrics/mAP50B': 0.5, 'train/box_loss': 1.0})


if __name__ == '__main__':
    unittest.main()
