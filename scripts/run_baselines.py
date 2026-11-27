"""Reproducible traditional ML baselines for the audited review corpus."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/raw/op_spam_v1.4.zip"
AUDIT = ROOT / "artifacts/dataset_audit/audit.json"
OUTPUT = ROOT / "artifacts/experiments/baselines"
EXPECTED_SHA256 = "e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa"
SEED = 1729
TARGET = {"truthful": 0, "deceptive": 1}
GROUPS = {
    ("positive_polarity", "deceptive_from_MTurk"): ("positive_deceptive", "deceptive"),
    ("positive_polarity", "truthful_from_TripAdvisor"): ("positive_truthful", "truthful"),
    ("negative_polarity", "deceptive_from_MTurk"): ("negative_deceptive", "deceptive"),
    ("negative_polarity", "truthful_from_Web"): ("negative_truthful", "truthful"),
}


def load_records(archive: Path = ARCHIVE, audit_path: Path = AUDIT) -> list[dict]:
    """Extract review text in memory after validating archive against M01 records."""
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    expected = audit["archive"]["sha256"]
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if actual != expected or actual != EXPECTED_SHA256:
        raise ValueError(f"Source archive checksum mismatch: {actual}")
    if not audit["summary"]["passed"]:
        raise ValueError("Milestone 01 audit is not passing")
    records = []
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            parts = info.filename.split("/")
            if len(parts) != 5 or not parts[-1].endswith(".txt"):
                continue
            group = GROUPS.get((parts[1], parts[2]))
            if group is None:
                continue
            subgroup, label = group
            stem = Path(parts[-1]).stem
            prefix, hotel, number = stem.split("_")
            if prefix not in ("t", "d") or (prefix == "t") != (label == "truthful"):
                raise ValueError(f"Label encoding disagrees with audited path: {info.filename}")
            fold = parts[3]
            review_id = info.filename.removeprefix("op_spam_v1.4/")
            records.append({
                "review_id": review_id, "hotel": hotel, "original_fold": fold,
                "subgroup": subgroup,
                "sentiment": "positive" if parts[1] == "positive_polarity" else "negative",
                "target": TARGET[label], "text": zf.read(info).decode("utf-8"),
                "text_sha256": hashlib.sha256(zf.read(info)).hexdigest(),
            })
    if len(records) != audit["archive"]["review_file_count"]:
        raise ValueError(f"Expected 1600 audited reviews, got {len(records)}")
    if len({r["review_id"] for r in records}) != len(records):
        raise ValueError("Review identifiers are not unique")
    return sorted(records, key=lambda r: r["review_id"])


def split_definitions(records: list[dict]) -> dict[str, list[tuple[str, np.ndarray, np.ndarray]]]:
    ids = np.array([r["review_id"] for r in records])
    folds = np.array([r["original_fold"] for r in records])
    hotels = np.array([r["hotel"] for r in records])
    subgroup = np.array([r["subgroup"] for r in records])
    observed_folds = sorted(set(folds))
    if len(records) == 1600:
        if len(observed_folds) != 5:
            raise ValueError(f"Expected five audited original folds, got {observed_folds}")
        for fold in observed_folds:
            fold_rows = np.flatnonzero(folds == fold)
            fold_hotels = set(hotels[fold_rows])
            if len(fold_rows) != 320 or len(fold_hotels) != 4:
                raise ValueError(f"Unexpected audited fold design for {fold}")
            if any(Counter(subgroup[fold_rows])[g] != 80 for g in set(subgroup)):
                raise ValueError(f"Unexpected subgroup balance in {fold}")
            for group in set(subgroup):
                if set(hotels[fold_rows[subgroup[fold_rows] == group]]) != fold_hotels:
                    raise ValueError(f"Hotel membership differs by subgroup in {fold}")
    original = [(f"{fold}", np.flatnonzero(folds != fold), np.flatnonzero(folds == fold))
                for fold in sorted(set(folds))]
    group_cv = GroupKFold(n_splits=5)
    grouped = [(f"group_fold{i+1}", train, test)
               for i, (train, test) in enumerate(group_cv.split(ids, groups=hotels))]
    for track in (original, grouped):
        seen = Counter()
        for name, train, test in track:
            assert not (set(ids[train]) & set(ids[test]))
            assert not (set(hotels[train]) & set(hotels[test]))
            seen.update(ids[test].tolist())
        assert set(seen) == set(ids) and all(n == 1 for n in seen.values())
    return {"original_benchmark": original, "hotel_group_kfold": grouped}


def estimator(model: str, feature: str) -> Pipeline:
    if feature == "none":
        vectorizer = None
    elif feature == "word":
        vectorizer = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1,
                                     max_df=1.0, sublinear_tf=True, norm="l2",
                                     lowercase=True, strip_accents="unicode",
                                     token_pattern=r"(?u)\b\w\w+\b", max_features=None,
                                     dtype=np.float64)
    elif feature == "char":
        vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(3, 5), min_df=1,
                                     max_df=1.0, sublinear_tf=True, norm="l2",
                                     lowercase=True, max_features=None, dtype=np.float64)
    else:
        raise ValueError(f"Invalid feature representation: {feature}")
    if model == "dummy_most_frequent":
        clf = DummyClassifier(strategy="most_frequent")
    elif model == "dummy_stratified":
        clf = DummyClassifier(strategy="stratified", random_state=SEED)
    elif model == "logistic_regression":
        clf = LogisticRegression(C=1.0, max_iter=2000, solver="liblinear", random_state=SEED)
    elif model == "multinomial_nb":
        clf = MultinomialNB(alpha=1.0)
    elif model == "linear_svm":
        clf = LinearSVC(C=1.0, random_state=SEED, max_iter=10000)
    else:
        raise ValueError(model)
    steps = [("tfidf", vectorizer), ("classifier", clf)] if vectorizer is not None else [("classifier", clf)]
    return Pipeline(steps)


def calculate_metrics(y_true: Iterable[int], y_pred: Iterable[int], scores=None) -> dict:
    y_true, y_pred = np.asarray(list(y_true)), np.asarray(list(y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    result = {
        "n": int(len(y_true)), "class_counts": {"truthful": int((y_true == 0).sum()), "deceptive": int((y_true == 1).sum())},
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "truthful_precision": float(precision_score(y_true, y_pred, pos_label=0, zero_division=0)),
        "truthful_recall": float(recall_score(y_true, y_pred, pos_label=0, zero_division=0)),
        "truthful_f1": float(f1_score(y_true, y_pred, pos_label=0, zero_division=0)),
        "deceptive_precision": float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "deceptive_recall": float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "deceptive_f1": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "confusion_matrix_true_rows_pred_columns_0_1": cm.tolist(),
    }
    result["roc_auc"] = (float(roc_auc_score(y_true, scores)) if scores is not None and len(set(y_true)) == 2 else None)
    return result


def training_indices_after_duplicate_collapse(records: list[dict], train: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Keep the lexicographically first stable ID for each identical text in training."""
    groups = defaultdict(list)
    for idx in train:
        groups[records[idx]["text_sha256"]].append(int(idx))
    removed = {idx for members in groups.values() if len(members) > 1
               for idx in members if idx != min(members, key=lambda j: records[j]["review_id"])}
    kept = np.array([int(idx) for idx in train if int(idx) not in removed], dtype=int)
    affected = sum(len(members) > 1 for members in groups.values())
    return kept, len(removed), affected


def unique_text_test_view(records: list[dict], test: np.ndarray, y_true: np.ndarray,
                          predictions: np.ndarray, scores=None) -> tuple[list[int], list[int], list[float] | None, int]:
    """Collapse exact test text; majority label with deceptive tie-break, mean score."""
    groups = defaultdict(list)
    for position, idx in enumerate(test):
        groups[records[int(idx)]["text_sha256"]].append(position)
    y_unique, pred_unique, score_unique = [], [], [] if scores is not None else None
    conflicting = 0
    for positions in groups.values():
        labs = [int(predictions[p]) for p in positions]
        conflicting += len(set(labs)) > 1
        pred_unique.append(1 if sum(labs) * 2 >= len(labs) else 0)
        y_unique.append(int(y_true[int(test[positions[0]])]))
        if score_unique is not None:
            score_unique.append(float(np.mean([scores[p] for p in positions])))
    return y_unique, pred_unique, score_unique, len(groups)


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(output: Path = OUTPUT) -> dict:
    records = load_records()
    splits = split_definitions(records)
    output.mkdir(parents=True, exist_ok=True)
    models = ["dummy_most_frequent", "dummy_stratified", "logistic_regression", "multinomial_nb", "linear_svm"]
    jobs = [(m, "none") for m in models[:2]] + [(m, f) for m in models[2:] for f in ("word", "char")]
    prediction_rows, split_rows, fold_metrics, duplicate_rows, subgroup_rows, hotel_rows, error_rows = [], [], [], [], [], [], []
    split_signature = {}
    texts = np.array([r["text"] for r in records], dtype=object)
    y = np.array([r["target"] for r in records], dtype=int)
    for track, track_splits in splits.items():
        for fold_id, train, test in track_splits:
            train_ids = {records[i]["review_id"] for i in train}
            test_ids = {records[i]["review_id"] for i in test}
            split_signature[(track, fold_id)] = tuple(sorted(test_ids))
            for i in train:
                r = records[i]
                split_rows.append({"track": track, "fold": fold_id, "review_id": r["review_id"], "hotel": r["hotel"], "original_fold": r["original_fold"], "membership": "train"})
            for i in test:
                r = records[i]
                split_rows.append({"track": track, "fold": fold_id, "review_id": r["review_id"], "hotel": r["hotel"], "original_fold": r["original_fold"], "membership": "test"})
            for model, feature in jobs:
                model_id = model + ("" if feature == "none" else f"_{feature}")
                def fit_predict(train_indices):
                    pipeline = estimator(model, feature)
                    pipeline.fit(texts[train_indices], y[train_indices])
                    pred = pipeline.predict(texts[test]).astype(int)
                    clf = pipeline.named_steps["classifier"]
                    if hasattr(clf, "predict_proba"):
                        score = pipeline.predict_proba(texts[test])[:, 1]
                        score_source = "predict_proba"
                    elif hasattr(clf, "decision_function"):
                        score = pipeline.decision_function(texts[test])
                        score_source = "decision_function"
                    else:
                        score, score_source = None, None
                    return pred, score, score_source

                pred, scores, score_source = fit_predict(train)
                rows = []
                for position, idx in enumerate(test):
                    r = records[idx]
                    row = {"review_id": r["review_id"], "hotel": r["hotel"], "true_label": int(y[idx]), "predicted_label": int(pred[position]), "decision_score": None if scores is None else float(scores[position]), "score_source": score_source, "model": model_id, "feature": feature, "track": track, "fold": fold_id, "subgroup": r["subgroup"], "sentiment": r["sentiment"], "text_sha256": r["text_sha256"]}
                    prediction_rows.append(row); rows.append(row)
                    if row["true_label"] != row["predicted_label"]:
                        error_rows.append({"review_id": row["review_id"], "hotel": row["hotel"], "true_label": row["true_label"], "predicted_label": row["predicted_label"], "error_type": "false_negative" if row["true_label"] else "false_positive", "model": model_id, "feature": feature, "track": track, "fold": fold_id, "subgroup": r["subgroup"]})
                metric = calculate_metrics(y[test], pred, scores)
                fold_metrics.append({"model": model_id, "feature": feature, "track": track, "fold": fold_id, **metric})
                # Training duplicate sensitivity, retaining lexicographically first ID per identical text.
                reduced_train, removed_count, affected_train_groups = training_indices_after_duplicate_collapse(records, train)
                if removed_count:
                    sens_pred, sens_scores, _ = fit_predict(reduced_train)
                    duplicate_rows.append({"model": model_id, "feature": feature, "track": track, "fold": fold_id, "analysis": "training_one_per_duplicate_hash", "training_reviews_removed": removed_count, "duplicate_groups_affected": affected_train_groups, "metrics": json.dumps(calculate_metrics(y[test], sens_pred, sens_scores), sort_keys=True)})
                # Evaluation sensitivity: unique exact text, majority predicted label, tie -> deceptive.
                unique_true, unique_pred, unique_scores, unique_count = unique_text_test_view(records, test, y, pred, scores)
                if unique_count < len(test):
                    duplicate_rows.append({"model": model_id, "feature": feature, "track": track, "fold": fold_id, "analysis": "evaluation_unique_exact_text", "training_reviews_removed": 0, "duplicate_groups_affected": len(test) - unique_count, "metrics": json.dumps(calculate_metrics(unique_true, unique_pred, unique_scores), sort_keys=True)})
                for subgroup in sorted({records[i]["subgroup"] for i in test}):
                    positions = [p for p, idx in enumerate(test) if records[idx]["subgroup"] == subgroup]
                    subgroup_rows.append({"model": model_id, "feature": feature, "track": track, "fold": fold_id, "subgroup": subgroup, **calculate_metrics(y[test[positions]], pred[positions], scores[positions] if scores is not None else None)})
                for hotel in sorted({records[i]["hotel"] for i in test}):
                    positions = [p for p, idx in enumerate(test) if records[idx]["hotel"] == hotel]
                    hotel_rows.append({"model": model_id, "feature": feature, "track": track, "fold": fold_id, "hotel": hotel, **calculate_metrics(y[test[positions]], pred[positions], scores[positions] if scores is not None else None)})
    # Explicitly expose whether the two protocols happen to have the same held-out boundaries.
    group_to_test = {k: v for (t, k), v in split_signature.items() if t == "hotel_group_kfold"}
    benchmark_tests = {v for (t, _), v in split_signature.items() if t == "original_benchmark"}
    group_tests = set(group_to_test.values())
    same_partitions = benchmark_tests == group_tests
    config = {
        "dataset_sha256": EXPECTED_SHA256, "audit_path": "artifacts/dataset_audit/audit.json",
        "audit_passed": True, "review_count": len(records), "target_mapping": TARGET,
        "positive_class": "deceptive (1)", "seed": SEED, "python": sys.version,
        "platform": platform.platform(), "numpy": np.__version__, "scikit_learn": sklearn.__version__,
        "experiment_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "models": jobs, "word_tfidf": {"ngram_range": [1,2], "min_df": 1, "max_df": 1.0, "max_features": None, "sublinear_tf": True, "norm": "l2", "lowercase": True, "strip_accents": "unicode", "token_pattern": r"(?u)\b\w\w+\b", "analyzer": "word"},
        "char_tfidf": {"ngram_range": [3,5], "min_df": 1, "max_df": 1.0, "max_features": None, "sublinear_tf": True, "norm": "l2", "lowercase": True, "analyzer": "char"},
        "logistic_regression": {"C": 1.0, "solver": "liblinear", "max_iter": 2000}, "multinomial_nb": {"alpha": 1.0}, "linear_svm": {"C": 1.0, "max_iter": 10000},
        "dummy": {"strategies": ["most_frequent", "stratified"], "seed": SEED},
        "evaluation": {"original": "archive fold held out; 4 of 20 hotels test each fold", "hotel_group": "GroupKFold(n_splits=5), hotels wholly grouped", "identical_test_boundaries": same_partitions},
        "command": ".venv\\Scripts\\python.exe scripts/run_baselines.py", "raw_review_text_saved": False,
    }
    (output / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    _write_csv(output / "split_manifest.csv", split_rows)
    _write_csv(output / "predictions.csv", prediction_rows)
    _write_csv(output / "fold_metrics.csv", fold_metrics)
    _write_csv(output / "duplicate_sensitivity.csv", duplicate_rows)
    _write_csv(output / "subgroup_metrics.csv", subgroup_rows)
    _write_csv(output / "hotel_metrics.csv", hotel_rows)
    _write_csv(output / "errors.csv", error_rows)
    aggregate = []
    by_model_track = defaultdict(list)
    for row in fold_metrics: by_model_track[(row["model"], row["feature"], row["track"])].append(row)
    for key, rows in by_model_track.items():
        result = {"model": key[0], "feature": key[1], "track": key[2], "folds": len(rows), "n": sum(r["n"] for r in rows)}
        for metric_name in ("accuracy", "precision", "recall", "f1", "macro_f1", "roc_auc"):
            vals = [r[metric_name] for r in rows if r[metric_name] is not None]
            result[f"{metric_name}_mean"] = float(np.mean(vals)) if vals else None
            result[f"{metric_name}_std_fold"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else (0.0 if vals else None)
        oof = [r for r in prediction_rows if (r["model"], r["feature"], r["track"]) == key]
        oof_scores = [r["decision_score"] for r in oof]
        pooled = calculate_metrics([r["true_label"] for r in oof], [r["predicted_label"] for r in oof], oof_scores if all(v is not None for v in oof_scores) else None)
        for metric_name in ("accuracy", "precision", "recall", "f1", "macro_f1", "roc_auc"):
            result[f"{metric_name}_pooled_oof"] = pooled[metric_name]
        aggregate.append(result)
    (output / "aggregate_metrics.json").write_text(json.dumps(aggregate, indent=2), encoding="utf-8")
    return {"config": config, "aggregate": aggregate, "fold_metrics": fold_metrics,
            "duplicate_sensitivity": duplicate_rows, "subgroup_metrics": subgroup_rows,
            "hotel_metrics": hotel_rows, "prediction_count": len(prediction_rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    summary = run(args.output)
    print(json.dumps({"output": str(args.output), "prediction_count": summary["prediction_count"], "aggregate_rows": len(summary["aggregate"]), "identical_test_boundaries": summary["config"]["evaluation"]["identical_test_boundaries"]}, indent=2))
