import unittest

import torch

from scripts.distilbert_pipeline import LABELS, ReviewDataset, predict


class TinyTokenizer:
    def __call__(self, text, **kwargs):
        ids = torch.tensor([[1, 2, 0]])
        return {"input_ids": ids, "attention_mask": (ids != 0).long()}


class TinyModel:
    def __call__(self, **kwargs):
        return type("Output", (), {"logits": torch.tensor([[0.0, 1.0]])})()


class PipelineTests(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(LABELS, {"truthful": 0, "deceptive": 1})

    def test_dataset_attention_and_padding(self):
        item = ReviewDataset([{"text":"hello", "target":1, "review_id":"id"}], TinyTokenizer(), 3)[0]
        self.assertEqual(item["input_ids"].shape, (3,))
        self.assertEqual(item["attention_mask"].tolist(), [1,1,0])
        self.assertEqual(item["review_id"], "id")

    def test_empty_invalid_input(self):
        with self.assertRaises(ValueError): predict("  ", TinyModel(), TinyTokenizer())

    def test_inference_schema_and_finite_scores(self):
        result = predict("review", TinyModel(), TinyTokenizer())
        self.assertEqual(result["predicted_class"], "deceptive")
        self.assertEqual(len(result["raw_logits"]), 2)
        self.assertTrue(all(torch.isfinite(torch.tensor(v)) for v in result["softmax_scores"].values()))


if __name__ == "__main__": unittest.main()
