"""Small checks for the fixed zero-shot pilot without downloading model weights."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from qwen_zero_shot_pilot import matched_svm, parse_label, pilot_records
from run_baselines import load_records


class QwenPilotTests(unittest.TestCase):
    def test_strict_label_parser(self):
        self.assertEqual(parse_label("Deceptive."), 1)
        self.assertEqual(parse_label(" truthful "), 0)
        self.assertIsNone(parse_label("I think deceptive"))
        self.assertIsNone(parse_label("truthful or deceptive"))

    def test_fixed_sample_matches_saved_svm(self):
        selected = pilot_records(load_records())
        self.assertEqual(len(selected), 80)
        self.assertEqual(len({(r["hotel"], r["subgroup"]) for r in selected}), 80)
        self.assertEqual(len(matched_svm(selected)), 80)


if __name__ == "__main__":
    unittest.main()
