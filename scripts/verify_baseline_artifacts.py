"""Independent stdlib-only checks over saved baseline predictions/manifests."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def verify(directory: Path) -> dict:
    with (directory / "predictions.csv").open(encoding="utf-8", newline="") as f:
        predictions = list(csv.DictReader(f))
    with (directory / "split_manifest.csv").open(encoding="utf-8", newline="") as f:
        manifest = list(csv.DictReader(f))
    with (directory / "fold_metrics.csv").open(encoding="utf-8", newline="") as f:
        fold_metrics = list(csv.DictReader(f))
    if not predictions or not manifest or not fold_metrics:
        raise ValueError("Expected prediction, split, and fold metric files")
    forbidden_columns = {"text", "review_text", "raw_text", "review_body"}
    for filename in ("predictions.csv", "split_manifest.csv", "fold_metrics.csv"):
        with (directory / filename).open(encoding="utf-8", newline="") as f:
            columns = set(next(csv.reader(f)))
        if columns & forbidden_columns:
            raise AssertionError(f"Raw review text column found in {filename}")
    errors = []
    # Verify train/test separation and complete test membership for each split.
    split_members = defaultdict(lambda: {"train": [], "test": []})
    for row in manifest:
        split_members[(row["track"], row["fold"])][row["membership"]].append(row)
    for split, memberships in split_members.items():
        train, test = memberships["train"], memberships["test"]
        if set(r["review_id"] for r in train) & set(r["review_id"] for r in test):
            errors.append(f"review overlap: {split}")
        if set(r["hotel"] for r in train) & set(r["hotel"] for r in test):
            errors.append(f"hotel overlap: {split}")
        if not test: errors.append(f"empty test set: {split}")
    by_model_fold = defaultdict(list)
    for row in predictions:
        by_model_fold[(row["model"], row["feature"], row["track"], row["fold"])].append(row)
    for metric_row in fold_metrics:
        key = (metric_row["model"], metric_row["feature"], metric_row["track"], metric_row["fold"])
        rows = by_model_fold[key]
        tp = sum(r["true_label"] == "1" and r["predicted_label"] == "1" for r in rows)
        tn = sum(r["true_label"] == "0" and r["predicted_label"] == "0" for r in rows)
        fp = sum(r["true_label"] == "0" and r["predicted_label"] == "1" for r in rows)
        fn = sum(r["true_label"] == "1" and r["predicted_label"] == "0" for r in rows)
        n = len(rows)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        scored = [(float(r["decision_score"]), r["true_label"] == "1") for r in rows if r["decision_score"] not in ("", "None")]
        auc = None
        if scored and {label for _, label in scored} == {False, True}:
            sorted_scores = sorted(scored, key=lambda pair: pair[0])
            rank_sum_positive = 0.0
            i = 0
            while i < len(sorted_scores):
                j = i + 1
                while j < len(sorted_scores) and sorted_scores[j][0] == sorted_scores[i][0]: j += 1
                average_rank = ((i + 1) + j) / 2.0  # Ranks are one-based; j is the last rank in this tie block.
                rank_sum_positive += average_rank * sum(label for _, label in sorted_scores[i:j])
                i = j
            n_pos = sum(label for _, label in scored)
            n_neg = len(scored) - n_pos
            auc = (rank_sum_positive - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
        macro = []
        for label in ("0", "1"):
            ltp = sum(r["true_label"] == label and r["predicted_label"] == label for r in rows)
            lfp = sum(r["true_label"] != label and r["predicted_label"] == label for r in rows)
            lfn = sum(r["true_label"] == label and r["predicted_label"] != label for r in rows)
            p = ltp / (ltp + lfp) if ltp + lfp else 0.0
            rec = ltp / (ltp + lfn) if ltp + lfn else 0.0
            macro.append(2*p*rec/(p+rec) if p+rec else 0.0)
        for name, computed in (("n", n), ("accuracy", (tp + tn) / n), ("precision", precision),
                               ("recall", recall), ("f1", f1), ("macro_f1", sum(macro)/2),
                               ("roc_auc", auc)):
            if metric_row[name] == "":
                if computed is not None: errors.append(f"unexpected ROC-AUC {key}: {computed}")
                continue
            expected = float(metric_row[name])
            if abs(float(computed) - expected) > 1e-12:
                errors.append(f"metric mismatch {key} {name}: {computed} != {expected}")
        if json.loads(metric_row["confusion_matrix_true_rows_pred_columns_0_1"]) != [[tn, fp], [fn, tp]]:
            errors.append(f"confusion matrix mismatch: {key}")
        # Scores are needed only for models with a ranking score.
        if n != int(metric_row["n"]): errors.append(f"prediction count mismatch: {key}")
    # Track every review exactly once among test predictions for each model/track.
    coverage = defaultdict(Counter)
    for row in predictions:
        coverage[(row["model"], row["track"])][row["review_id"]] += 1
    for key, counts in coverage.items():
        if any(count != 1 for count in counts.values()) or len(counts) != 1600:
            errors.append(f"test coverage mismatch: {key} has {len(counts)} unique IDs")
    if errors:
        raise AssertionError("; ".join(errors[:20]))
    return {"passed": True, "prediction_rows": len(predictions), "split_count": len(split_members),
            "model_track_pairs": len(coverage), "fold_metric_rows_independently_checked": len(fold_metrics)}


if __name__ == "__main__":
    result = verify(Path("artifacts/experiments/baselines"))
    print(json.dumps(result, indent=2))
