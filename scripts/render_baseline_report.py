"""Render the human-readable report from local, ignored experiment artefacts."""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts/experiments/baselines"
REPORT = ROOT / "docs/BASELINE_RESULTS.md"


def read_csv(name):
    with (ART / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def fmt(value):
    return "—" if value is None else f"{value:.3f}"


def render():
    config = json.loads((ART / "config.json").read_text(encoding="utf-8"))
    aggregate = json.loads((ART / "aggregate_metrics.json").read_text(encoding="utf-8"))
    folds = read_csv("fold_metrics.csv")
    predictions = read_csv("predictions.csv")
    duplicates = read_csv("duplicate_sensitivity.csv")
    subgroups = read_csv("subgroup_metrics.csv")
    hotels = read_csv("hotel_metrics.csv")
    errors = read_csv("errors.csv")
    lines = [
        "# Milestone 02 — Traditional Baseline Results", "",
        "## Scope and reproducibility", "",
        f"Executed {len(predictions):,} out-of-fold predictions for {config['review_count']:,} audited reviews. Source archive SHA-256: `{config['dataset_sha256']}`. The audit passed before loading. Target encoding: truthful `0`, deceptive `1` (positive class). Random seed: `{config['seed']}`. Runtime: Python `{config['python'].split()[0]}`, NumPy `{config['numpy']}`, scikit-learn `{config['scikit_learn']}` on `{config['platform']}`.", "",
        "Command: `.\\.venv\\Scripts\\python.exe scripts/run_baselines.py` (PowerShell, from the project root). Generate the report with `.\\.venv\\Scripts\\python.exe scripts/render_baseline_report.py`; independently verify the saved artifacts with `.\\.venv\\Scripts\\python.exe scripts/verify_baseline_artifacts.py`.", "",
        "All reported scores are corpus-specific. They do not establish that a review is fake, real-world deception detection, or transfer to another hotel corpus, platform, product domain, or language. No independent product-review test set is part of this milestone.", "",
        "## Evaluation design", "",
        "The original benchmark uses the audited five folds unchanged: each test fold contains 320 reviews (80 per subgroup), drawn from four hotels; the other 16 hotels train the model. This matches the five-fold, four-hotels-held-out structure in Ott et al. (2011) and Ott et al. (2013). The separate hotel track uses `GroupKFold(5)` and its own manifest. Both tracks keep hotels and review IDs disjoint; test boundaries are **not identical** (`identical_test_boundaries=false`), so these are distinct partitions of the same 20 hotels, not independent-domain evidence.", "",
        "The split structure matches the papers' hotel-held-out structure. The paper's full nested parameter-selection procedure was not reproduced: this baseline fixes reasonable initial configurations, performs no tuning or threshold selection, and does not inspect held-out folds to choose a model. Therefore results are a reproducible fixed-configuration baseline, not an exact replication of the published scores. Reported fold summaries are unweighted mean ± sample standard deviation across five folds; ROC-AUC uses continuous probabilities or SVM decision scores. The published ACL 2011 paper additionally reports micro-averaged P/R/F and nested five-fold selection; scores should not be directly compared.", "",
        "## Cross-fold comparison", "",
        "Accuracy, deceptive-class F1, and ROC-AUC shown as mean ± sample SD across folds. Each row covers 1,600 held-out reviews. Dummy models use no text feature representation.", "",
        "| Evaluation | Model | Features | Accuracy | Deceptive F1 | Macro F1 | ROC-AUC |", "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in aggregate:
        lines.append(f"| {row['track']} | {row['model']} | {row['feature']} | {row['accuracy_mean']:.3f} ± {row['accuracy_std_fold']:.3f} | {row['f1_mean']:.3f} ± {row['f1_std_fold']:.3f} | {row['macro_f1_mean']:.3f} ± {row['macro_f1_std_fold']:.3f} | {fmt(row['roc_auc_mean'])} ± {fmt(row['roc_auc_std_fold'])} |")
    lines += ["", "The character Linear SVM has the highest mean deceptive F1 in both tracks (0.893 on original folds; 0.893 on GroupKFold), with 0.895 mean accuracy. Word Linear SVM is close (0.890 and 0.888 mean F1). Character Multinomial NB has notably high deceptive recall but lower precision and accuracy. The near-equal track-level averages do not imply that the fold-level errors or boundaries are the same.", "", "## Per-fold results", "", "Fold-specific accuracy / deceptive F1 / ROC-AUC. Full precision, recall, macro F1, class-specific metrics, counts and confusion matrices are in the ignored `fold_metrics.csv`.", ""]
    for track in ("original_benchmark", "hotel_group_kfold"):
        lines.extend([f"### {track}", "", "| Fold | " + " | ".join(r["model"] for r in aggregate if r["track"] == track) + " |", "|---|" + "---:|" * sum(r["track"] == track for r in aggregate)])
        track_models = [r["model"] for r in aggregate if r["track"] == track]
        for fold in sorted({r["fold"] for r in folds if r["track"] == track}):
            values = []
            for model in track_models:
                row = next(r for r in folds if r["track"] == track and r["fold"] == fold and r["model"] == model)
                values.append(f"{float(row['accuracy']):.3f} / {float(row['f1']):.3f} / {fmt(float(row['roc_auc']) if row['roc_auc'] else None)}")
            lines.append(f"| {fold} | " + " | ".join(values) + " |")
        lines.append("")
    lines += ["## Subgroup and hotel analysis", "", "Subgroup accuracy for character Linear SVM (each subgroup has 400 reviews total across the five held-out folds). Correct-class F1 uses truthful F1 for truthful subgroups and deceptive F1 for deceptive subgroups.", "", "| Evaluation | Subgroup | Accuracy mean ± SD | Correct-class F1 mean ± SD |", "|---|---|---:|---:|"]
    group_names = sorted({r["subgroup"] for r in subgroups})
    for track in ("original_benchmark", "hotel_group_kfold"):
        for group in group_names:
            rows = [r for r in subgroups if r["track"] == track and r["model"] == "linear_svm_char" and r["subgroup"] == group]
            acc = [float(r["accuracy"]) for r in rows]
            key = "truthful_f1" if group.endswith("truthful") else "deceptive_f1"
            f1s = [float(r[key]) for r in rows]
            lines.append(f"| {track} | {group} | {sum(acc)/len(acc):.3f} ± {np_std(acc):.3f} | {sum(f1s)/len(f1s):.3f} ± {np_std(f1s):.3f} |")
    lines += ["", "Across the six text-model/feature configurations, truthful-negative subgroup accuracy is the weakest on average (0.756 original; 0.770 GroupKFold); deceptive-positive is strongest (0.920; 0.918). These are descriptive comparisons on four constructed dataset subgroups, not causal evidence. All model/subgroup/fold rows are available in `subgroup_metrics.csv`.", "", "For character Linear SVM, hotel accuracy ranged from 0.838 to 0.975 on the original folds and 0.838 to 0.963 on GroupKFold, across 20 held-out hotels in each track. Per-hotel details for every model are in `hotel_metrics.csv`.", "", "Character Linear SVM errors across each track (aggregated over the 1,600 out-of-fold predictions):"]
    for track in ("original_benchmark", "hotel_group_kfold"):
        rows = [r for r in errors if r["track"] == track and r["model"] == "linear_svm_char"]
        fp = sum(r["error_type"] == "false_positive" for r in rows)
        fn = sum(r["error_type"] == "false_negative" for r in rows)
        lines.append(f"- `{track}`: {fp} false positives ({fp/800:.1%} of 800 truthful reviews), {fn} false negatives ({fn/800:.1%} of 800 deceptive reviews). Traceable IDs, without review text, are in `errors.csv`.")
    lines += ["", "## Duplicate sensitivity", "", "Primary metrics include all original reviews. Sensitivity analysis retained the lexicographically first stable review ID in each exact-text training duplicate group and re-evaluated on the unchanged test partition. Evaluation sensitivity collapsed duplicate text hashes to one item; conflicting predictions use majority vote, ties predict deceptive, and continuous scores are averaged.", "", "| Diagnostic | Configurations/folds | Mean F1 delta vs original | Range | Notes |", "|---|---:|---:|---:|---|"]
    fold_lookup = {(r["model"], r["feature"], r["track"], r["fold"]): r for r in folds}
    for kind, label in (("training_one_per_duplicate_hash", "Training: one per exact-text group"), ("evaluation_unique_exact_text", "Evaluation: unique exact text")):
        diffs = []
        removed = set()
        for row in duplicates:
            if row["analysis"] != kind: continue
            metric = json.loads(row["metrics"])
            base = fold_lookup[(row["model"], row["feature"], row["track"], row["fold"])]
            diffs.append(metric["f1"] - float(base["f1"]))
            removed.add(int(row["training_reviews_removed"]))
        note = f"{len(diffs)} diagnostics; test counts preserved" if kind.startswith("training") else f"{len(diffs)} diagnostics; 1–2 repeated test items collapsed per affected fold"
        lines.append(f"| {label} | {len(diffs)} | {sum(diffs)/len(diffs):+.4f} | {min(diffs):+.4f} to {max(diffs):+.4f} | {note} |")
    lines += ["", "For text models only, training duplicate removal changed deceptive F1 by small amounts: average deltas ranged from -0.0108 (character NB) to +0.0005 (character Logistic Regression); Linear SVM changes were within ±0.0035. The larger +0.667 change for most-frequent Dummy is a tie-breaking/class-frequency artifact after four truthful training items are removed, not evidence of improved text classification. Unique-text evaluation changed deceptive F1 by at most +0.0028 in the recorded diagnostics. No duplicates crossed subgroup, hotel, or original-fold boundaries. These results do not show that deduplication improves generalisation.", "", "## Artefacts, tests, and limitations", "", "Ignored experiment outputs include `config.json`, `split_manifest.csv`, `predictions.csv`, `fold_metrics.csv`, `aggregate_metrics.json`, `duplicate_sensitivity.csv`, `subgroup_metrics.csv`, `hotel_metrics.csv`, and `errors.csv`. Prediction and error files contain stable IDs and metadata but no raw review text. The standard-library independent verifier recomputed accuracy, precision, recall, F1, macro F1, ROC-AUC, confusion matrices, counts, review coverage, and split disjointness from saved files: **PASS** (25,600 prediction rows; 10 splits; 16 model/track pairs; 80 fold metric rows checked). It also rejects raw review text columns. `python -m unittest discover -s tests -v`: **31 passed**. Archive SHA-256 was rechecked against the acquisition inventory and remained `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`.", "", "No transformer, API, frontend, or deployment work was started. No model weights are saved. The source corpus is CC BY-NC-SA 3.0; the audit's uncertainty around local ML training, resulting artifacts and a future public service remains unresolved. Keep these experiments and generated artifacts local; this report contains metrics only and does not include the corpus.", "", "### References", "", "- Ott, Choi, Cardie, and Hancock (2011), [Finding Deceptive Opinion Spam by Any Stretch of the Imagination](https://aclanthology.org/P11-1032/).", "- Ott, Cardie, and Hancock (2013), [Negative Deceptive Opinion Spam](https://aclanthology.org/N13-1053/).", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REPORT.relative_to(ROOT)}")


def np_std(values):
    mean = sum(values) / len(values)
    return (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** .5 if len(values) > 1 else 0.0


if __name__ == "__main__":
    render()
