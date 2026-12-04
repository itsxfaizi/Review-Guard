import unittest

from pydantic import ValidationError

from reviewguard.contracts import MAX_TEXT, Analysis, AnalyzeRequest, measure


class ContractTests(unittest.TestCase):
    def test_strict_input_and_text_boundaries(self):
        for value in (b'{', b'null', b'[]', b'{}', b'{"text":42}', b'{"text":true}',
                      b'{"text":[]}', b'{"text":""}', b'{"text":" \\t"}',
                      b'{"text":"ok","extra":0}', b'{"text":"\xff"}', b'{"text":"\\ud800"}'):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                AnalyzeRequest.model_validate_json(value)
        text = "🙂" * MAX_TEXT
        self.assertEqual(AnalyzeRequest(text=text).text, text)
        with self.assertRaises(ValidationError):
            AnalyzeRequest(text=text + "🙂")

    def test_measurements_and_finite_response(self):
        # Space, e, combining accent, !, tab, emoji, !, !, non-breaking space.
        measurements = measure(" e\u0301!\t🙂!!\u00a0")
        self.assertEqual(measurements.model_dump(), {
            "characters": 9, "whitespace_delimited_tokens": 2, "exclamation_marks": 3,
        })
        self.assertEqual(measure("！？").model_dump(), {
            "characters": 2, "whitespace_delimited_tokens": 1, "exclamation_marks": 0,
        })
        for score in (float("inf"), float("-inf"), float("nan"), "1.5"):
            with self.subTest(score=score), self.assertRaises(ValidationError):
                Analysis(label="truthful", score=score, measurements=measurements, limitation="fixture")
