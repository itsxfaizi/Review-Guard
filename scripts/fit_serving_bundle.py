"""Fit and export the explicitly approved full-corpus CPU pipeline once."""
import hashlib
import json
import platform
import shutil
import tempfile
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.exceptions import ConvergenceWarning

from run_baselines import EXPECTED_SHA256, OUTPUT, ROOT, SEED, TARGET, estimator, load_records
from reviewguard.serving import BUNDLE, LABELS, MODEL, runtime_versions


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def recipe(pipeline):
    return json.loads(json.dumps({
        name: step.get_params(deep=False) for name, step in pipeline.steps
    }, default=str))


def main():
    if BUNDLE.exists():
        raise FileExistsError("Serving bundle already exists. Preserve it before creating a new version.")
    baseline_path = OUTPUT / "config.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    pipeline = estimator("linear_svm", "char")
    params = recipe(pipeline)
    versions = runtime_versions()
    if (baseline["dataset_sha256"] != EXPECTED_SHA256 or baseline["target_mapping"] != TARGET
            or baseline["seed"] != SEED or ["linear_svm", "char"] not in baseline["models"]
            or baseline["scikit_learn"] != versions["scikit-learn"] or baseline["numpy"] != versions["numpy"]
            or any(params[step][key] != value
                   for step, config in (("tfidf", "char_tfidf"), ("classifier", "linear_svm"))
                   for key, value in baseline[config].items())):
        raise ValueError("Baseline recipe or version mismatch")
    records = load_records()
    if Counter(row["target"] for row in records) != {0: 800, 1: 800}:
        raise ValueError("Unexpected audited class counts")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        pipeline.fit([row["text"] for row in records], [row["target"] for row in records])
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUNDLE.parent) as directory:
        staging = Path(directory) / "bundle"
        staging.mkdir(mode=0o700)
        payload = staging / "pipeline.joblib"
        joblib.dump(pipeline, payload, compress=3)
        manifest = {
            "schema_version": 1, "model": MODEL, "class_order": [0, 1], "labels": list(LABELS),
            "score": "LinearSVC.decision_function; margin > 0 selects class 1", "calibration": None,
            "pipeline_sha256": sha256(payload), "dataset_sha256": EXPECTED_SHA256,
            "training_reviews": 1600, "training_class_counts": {"truthful": 800, "deceptive": 800},
            "baseline_config_sha256": sha256(baseline_path),
            "recipe_source_sha256": sha256(Path(__file__).with_name("run_baselines.py")),
            "approval": "M04 Finish model serving: character TF-IDF + LinearSVC, CPU, all 1600 audited reviews, trusted local bundle",
            "fitted_at_utc": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
            "versions": versions, "recipe": params, "vocabulary_size": int(pipeline["classifier"].n_features_in_),
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        shutil.copyfile(ROOT / "docs/MODEL_CARD.md", staging / "MODEL_CARD.md")
        staging.rename(BUNDLE)
    print(f"{BUNDLE}: {manifest['pipeline_sha256']}")


if __name__ == "__main__":
    main()
