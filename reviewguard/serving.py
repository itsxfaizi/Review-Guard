"""Load the approved trusted local character LinearSVC bundle."""
import hashlib
import io
import json
import logging
import os
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "artifacts/serving/linear-svm-char-v1"
MODEL = "linear_svm_char"
LABELS = ("truthful", "deceptive")
TOLERANCE = 1e-12


def runtime_versions():
    return {"python": platform.python_version(), **{
        name: version(name) for name in ("scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl", "narwhals")
    }}


def load_pipeline(directory: Path):
    import joblib
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import Pipeline
    from sklearn.svm import LinearSVC
    from sklearn.utils.validation import check_is_fitted

    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["schema_version"] != 1 or manifest["model"] != MODEL
            or manifest["versions"] != runtime_versions()
            or manifest["class_order"] != [0, 1] or manifest["labels"] != list(LABELS)
            or manifest["calibration"] is not None):
        raise ValueError("Incompatible serving manifest")
    payload = (directory / "pipeline.joblib").read_bytes()
    if hashlib.sha256(payload).hexdigest() != manifest["pipeline_sha256"]:
        raise ValueError("Serving pipeline checksum mismatch")
    # Joblib can execute code. The directory and manifest must both be trusted.
    pipeline = joblib.load(io.BytesIO(payload))
    if type(pipeline) is not Pipeline or list(pipeline.named_steps) != ["tfidf", "classifier"]:
        raise ValueError("Unexpected serving pipeline structure")
    vectorizer, classifier = (step for _, step in pipeline.steps)
    if type(vectorizer) is not TfidfVectorizer or type(classifier) is not LinearSVC:
        raise ValueError("Unexpected serving estimator")
    check_is_fitted(vectorizer)
    check_is_fitted(classifier)
    if (classifier.classes_.tolist() != [0, 1]
            or len(vectorizer.vocabulary_) != len(vectorizer.idf_)
            or len(vectorizer.vocabulary_) != classifier.n_features_in_):
        raise ValueError("Incompatible fitted pipeline")
    return pipeline


def load_model():
    start = perf_counter()
    pipeline = load_pipeline(Path(os.environ.get("REVIEWGUARD_BUNDLE", BUNDLE)))
    logging.getLogger("uvicorn.error").info("ReviewGuard model loaded in %.3f ms", (perf_counter() - start) * 1000)

    def predict(text: str):
        # Binary LinearSVC.predict uses the same strict zero boundary.
        margin = float(pipeline.decision_function([text])[0])
        return LABELS[int(margin > 0)], margin

    return predict
