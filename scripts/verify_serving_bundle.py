"""Verify serving provenance and profile direct native inference."""
import json
from time import perf_counter

import numpy as np

from fit_serving_bundle import recipe, sha256
from run_baselines import ARCHIVE, EXPECTED_SHA256, OUTPUT, ROOT, estimator
from reviewguard.serving import BUNDLE, load_pipeline


def main():
    start = perf_counter()
    pipeline = load_pipeline(BUNDLE)
    load_ms = (perf_counter() - start) * 1000
    manifest = json.loads((BUNDLE / "manifest.json").read_text())
    assert manifest["dataset_sha256"] == sha256(ARCHIVE) == EXPECTED_SHA256
    assert manifest["baseline_config_sha256"] == sha256(OUTPUT / "config.json")
    assert manifest["recipe_source_sha256"] == sha256(ROOT / "scripts/run_baselines.py")
    assert manifest["recipe"] == recipe(pipeline) == recipe(estimator("linear_svm", "char"))
    assert manifest["training_reviews"] == 1600
    assert manifest["training_class_counts"] == {"truthful": 800, "deceptive": 800}
    assert manifest["vocabulary_size"] == pipeline["classifier"].n_features_in_
    assert sha256(BUNDLE / "MODEL_CARD.md") == sha256(ROOT / "docs/MODEL_CARD.md")
    print(f"Bundle verified. Native load {load_ms:.3f} ms. Bundle bytes "
          f"{sum(path.stat().st_size for path in BUNDLE.iterdir())}.")
    for size in (100, 10000):
        text = ("At check-in the clerk noted our reservation. The room overlooked a busy street. 🙂 " * size)[:size]
        pipeline.decision_function([text])  # Warm the estimator before timing.
        timings = []
        for _ in range(100):
            start = perf_counter()
            score = float(pipeline.decision_function([text])[0])
            timings.append((perf_counter() - start) * 1000)
        assert np.isfinite(score) and int(pipeline.predict([text])[0]) == int(score > 0)
        median, p95, maximum = np.percentile(timings, [50, 95, 100])
        print(f"{size} code points; n=100; median/p95/max {median:.3f}/{p95:.3f}/{maximum:.3f} ms.")


if __name__ == "__main__":
    main()
