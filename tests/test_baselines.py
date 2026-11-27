import unittest

import numpy as np

from scripts.run_baselines import (calculate_metrics, estimator, load_records,
                                   split_definitions, training_indices_after_duplicate_collapse,
                                   unique_text_test_view)


class BaselineTests(unittest.TestCase):
    def test_target_metric_uses_deceptive_as_positive(self):
        metrics = calculate_metrics([0, 0, 1, 1], [0, 1, 0, 1], [0.1, 0.7, 0.4, 0.8])
        self.assertEqual(metrics["confusion_matrix_true_rows_pred_columns_0_1"], [[1, 1], [1, 1]])
        self.assertEqual(metrics["precision"], 0.5)
        self.assertEqual(metrics["recall"], 0.5)
        self.assertAlmostEqual(metrics["roc_auc"], 0.75)

    def test_roc_auc_is_undefined_for_single_class(self):
        metrics = calculate_metrics([0, 0], [0, 1], [0.2, 0.9])
        self.assertIsNone(metrics["roc_auc"])

    def test_pipeline_fits_vocabulary_on_training_only(self):
        model = estimator("logistic_regression", "word")
        model.fit(["familiar wording", "known terms"], [0, 1])
        vocabulary = model.named_steps["tfidf"].vocabulary_
        self.assertNotIn("unseenheldouttoken", vocabulary)
        model.predict(["unseenheldouttoken"])
        self.assertNotIn("unseenheldouttoken", vocabulary)

    def test_invalid_feature_schema_fails(self):
        with self.assertRaises(ValueError):
            estimator("logistic_regression", "metadata")

    def test_grouped_splits_never_overlap_hotels_or_reviews(self):
        records = []
        for hotel_i in range(5):
            for label in (0, 1):
                records.append({"review_id": f"{hotel_i}-{label}", "hotel": f"h{hotel_i}",
                                "original_fold": f"fold{hotel_i+1}", "subgroup": "fixture",
                                "target": label})
        splits = split_definitions(records)
        for _, train, test in splits["hotel_group_kfold"]:
            self.assertFalse({records[i]["hotel"] for i in train} & {records[i]["hotel"] for i in test})
            self.assertFalse({records[i]["review_id"] for i in train} & {records[i]["review_id"] for i in test})

    def test_training_duplicate_sensitivity_retains_first_stable_id(self):
        records = [
            {"review_id": "z.txt", "text_sha256": "same"},
            {"review_id": "a.txt", "text_sha256": "same"},
            {"review_id": "b.txt", "text_sha256": "other"},
        ]
        kept, removed, groups = training_indices_after_duplicate_collapse(records, np.array([0, 1, 2]))
        self.assertEqual(kept.tolist(), [1, 2])
        self.assertEqual((removed, groups), (1, 1))
        self.assertEqual(len(records), 3)  # Source records are left untouched.

    def test_unique_text_test_view_collapses_and_breaks_ties_to_deceptive(self):
        records = [
            {"text_sha256": "same"}, {"text_sha256": "same"},
            {"text_sha256": "unique"},
        ]
        y_true = np.array([0, 0, 1])
        pred = np.array([0, 1, 1])
        y, predicted, scores, unique_count = unique_text_test_view(
            records, np.array([0, 1, 2]), y_true, pred, np.array([0.2, 0.8, 0.9]))
        self.assertEqual((y, predicted, unique_count), ([0, 1], [1, 1], 2))
        self.assertEqual(scores, [0.5, 0.9])

    def test_original_fold_membership_and_audited_duplicate_groups(self):
        records = load_records()
        splits = split_definitions(records)
        self.assertEqual(len(splits["original_benchmark"]), 5)
        duplicate_groups = {}
        for row in records:
            duplicate_groups.setdefault(row["text_sha256"], []).append(row)
        groups = [members for members in duplicate_groups.values() if len(members) > 1]
        self.assertEqual(len(groups), 4)
        self.assertTrue(all(len(group) == 2 for group in groups))
        self.assertTrue(all(len({(r["subgroup"], r["hotel"], r["original_fold"]) for r in group}) == 1
                            for group in groups))


if __name__ == "__main__":
    unittest.main()
