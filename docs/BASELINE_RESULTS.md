# Milestone 02 — Traditional Baseline Results

## Scope and reproducibility

Executed 25,600 out-of-fold predictions for 1,600 audited reviews. Source archive SHA-256: `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`. The audit passed before loading. Target encoding: truthful `0`, deceptive `1` (positive class). Random seed: `1729`. Runtime: Python `3.12.10`, NumPy `2.5.5`, scikit-learn `1.9.1` on `Windows-11-10.0.26200-SP0`.

Command: `.\.venv\Scripts\python.exe scripts/run_baselines.py` (PowerShell, from the project root). Generate the report with `.\.venv\Scripts\python.exe scripts/render_baseline_report.py`; independently verify the saved artifacts with `.\.venv\Scripts\python.exe scripts/verify_baseline_artifacts.py`.

All reported scores are corpus-specific. They do not establish that a review is fake, real-world deception detection, or transfer to another hotel corpus, platform, product domain, or language. No independent product-review test set is part of this milestone.

## Evaluation design

The original benchmark uses the audited five folds unchanged: each test fold contains 320 reviews (80 per subgroup), drawn from four hotels; the other 16 hotels train the model. This matches the five-fold, four-hotels-held-out structure in Ott et al. (2011) and Ott et al. (2013). The separate hotel track uses `GroupKFold(5)` and its own manifest. Both tracks keep hotels and review IDs disjoint; test boundaries are **not identical** (`identical_test_boundaries=false`), so these are distinct partitions of the same 20 hotels, not independent-domain evidence.

The split structure matches the papers' hotel-held-out structure. The paper's full nested parameter-selection procedure was not reproduced: this baseline fixes reasonable initial configurations, performs no tuning or threshold selection, and does not inspect held-out folds to choose a model. Therefore results are a reproducible fixed-configuration baseline, not an exact replication of the published scores. Reported fold summaries are unweighted mean ± sample standard deviation across five folds; ROC-AUC uses continuous probabilities or SVM decision scores. The published ACL 2011 paper additionally reports micro-averaged P/R/F and nested five-fold selection; scores should not be directly compared.

## Cross-fold comparison

Accuracy, deceptive-class F1, and ROC-AUC shown as mean ± sample SD across folds. Each row covers 1,600 held-out reviews. Dummy models use no text feature representation.

| Evaluation | Model | Features | Accuracy | Deceptive F1 | Macro F1 | ROC-AUC |
|---|---|---|---:|---:|---:|---:|
| original_benchmark | dummy_most_frequent | none | 0.500 ± 0.000 | 0.000 ± 0.000 | 0.333 ± 0.000 | 0.500 ± 0.000 |
| original_benchmark | dummy_stratified | none | 0.506 ± 0.000 | 0.506 ± 0.000 | 0.506 ± 0.000 | 0.506 ± 0.000 |
| original_benchmark | logistic_regression_word | word | 0.879 ± 0.026 | 0.881 ± 0.024 | 0.879 ± 0.026 | 0.948 ± 0.017 |
| original_benchmark | logistic_regression_char | char | 0.881 ± 0.020 | 0.878 ± 0.022 | 0.880 ± 0.020 | 0.953 ± 0.012 |
| original_benchmark | multinomial_nb_word | word | 0.839 ± 0.022 | 0.857 ± 0.017 | 0.837 ± 0.023 | 0.951 ± 0.018 |
| original_benchmark | multinomial_nb_char | char | 0.751 ± 0.028 | 0.799 ± 0.017 | 0.735 ± 0.033 | 0.951 ± 0.015 |
| original_benchmark | linear_svm_word | word | 0.890 ± 0.024 | 0.890 ± 0.023 | 0.890 ± 0.024 | 0.954 ± 0.014 |
| original_benchmark | linear_svm_char | char | 0.895 ± 0.013 | 0.893 ± 0.013 | 0.895 ± 0.013 | 0.960 ± 0.010 |
| hotel_group_kfold | dummy_most_frequent | none | 0.500 ± 0.000 | 0.000 ± 0.000 | 0.333 ± 0.000 | 0.500 ± 0.000 |
| hotel_group_kfold | dummy_stratified | none | 0.506 ± 0.000 | 0.506 ± 0.000 | 0.506 ± 0.000 | 0.506 ± 0.000 |
| hotel_group_kfold | logistic_regression_word | word | 0.883 ± 0.011 | 0.884 ± 0.011 | 0.883 ± 0.011 | 0.951 ± 0.007 |
| hotel_group_kfold | logistic_regression_char | char | 0.884 ± 0.028 | 0.881 ± 0.031 | 0.884 ± 0.028 | 0.955 ± 0.012 |
| hotel_group_kfold | multinomial_nb_word | word | 0.846 ± 0.023 | 0.861 ± 0.018 | 0.844 ± 0.024 | 0.954 ± 0.008 |
| hotel_group_kfold | multinomial_nb_char | char | 0.760 ± 0.023 | 0.805 ± 0.015 | 0.746 ± 0.028 | 0.954 ± 0.011 |
| hotel_group_kfold | linear_svm_word | word | 0.887 ± 0.011 | 0.888 ± 0.011 | 0.887 ± 0.011 | 0.956 ± 0.007 |
| hotel_group_kfold | linear_svm_char | char | 0.895 ± 0.017 | 0.893 ± 0.019 | 0.895 ± 0.018 | 0.962 ± 0.011 |

The character Linear SVM has the highest mean deceptive F1 in both tracks (0.893 on original folds; 0.893 on GroupKFold), with 0.895 mean accuracy. Word Linear SVM is close (0.890 and 0.888 mean F1). Character Multinomial NB has notably high deceptive recall but lower precision and accuracy. The near-equal track-level averages do not imply that the fold-level errors or boundaries are the same.

## Per-fold results

Fold-specific accuracy / deceptive F1 / ROC-AUC. Full precision, recall, macro F1, class-specific metrics, counts and confusion matrices are in the ignored `fold_metrics.csv`.

### original_benchmark

| Fold | dummy_most_frequent | dummy_stratified | logistic_regression_word | logistic_regression_char | multinomial_nb_word | multinomial_nb_char | linear_svm_word | linear_svm_char |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fold1 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.834 / 0.840 / 0.921 | 0.878 / 0.880 / 0.939 | 0.809 / 0.833 / 0.921 | 0.725 / 0.782 / 0.932 | 0.850 / 0.853 / 0.933 | 0.881 / 0.883 / 0.950 |
| fold2 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.881 / 0.882 / 0.948 | 0.872 / 0.866 / 0.956 | 0.844 / 0.862 / 0.952 | 0.753 / 0.801 / 0.954 | 0.894 / 0.892 / 0.951 | 0.897 / 0.893 / 0.964 |
| fold3 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.884 / 0.885 / 0.951 | 0.887 / 0.887 / 0.960 | 0.847 / 0.861 / 0.960 | 0.728 / 0.785 / 0.958 | 0.891 / 0.891 / 0.957 | 0.906 / 0.905 / 0.967 |
| fold4 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.891 / 0.892 / 0.954 | 0.856 / 0.850 / 0.942 | 0.828 / 0.848 / 0.953 | 0.753 / 0.799 / 0.942 | 0.903 / 0.902 / 0.959 | 0.881 / 0.878 / 0.950 |
| fold5 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.903 / 0.904 / 0.967 | 0.909 / 0.907 / 0.968 | 0.869 / 0.879 / 0.969 | 0.794 / 0.826 / 0.970 | 0.912 / 0.912 / 0.969 | 0.909 / 0.908 / 0.971 |

### hotel_group_kfold

| Fold | dummy_most_frequent | dummy_stratified | logistic_regression_word | logistic_regression_char | multinomial_nb_word | multinomial_nb_char | linear_svm_word | linear_svm_char |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| group_fold1 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.875 / 0.877 / 0.942 | 0.859 / 0.853 / 0.947 | 0.825 / 0.844 / 0.955 | 0.741 / 0.792 / 0.947 | 0.887 / 0.887 / 0.949 | 0.881 / 0.877 / 0.959 |
| group_fold2 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.878 / 0.877 / 0.950 | 0.856 / 0.852 / 0.940 | 0.841 / 0.857 / 0.946 | 0.750 / 0.798 / 0.940 | 0.884 / 0.884 / 0.951 | 0.872 / 0.868 / 0.945 |
| group_fold3 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.875 / 0.879 / 0.951 | 0.891 / 0.890 / 0.959 | 0.831 / 0.850 / 0.949 | 0.769 / 0.810 / 0.951 | 0.872 / 0.875 / 0.961 | 0.906 / 0.907 / 0.972 |
| group_fold4 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.900 / 0.903 / 0.962 | 0.925 / 0.926 / 0.969 | 0.847 / 0.865 / 0.966 | 0.744 / 0.796 / 0.967 | 0.903 / 0.906 / 0.966 | 0.912 / 0.913 / 0.970 |
| group_fold5 | 0.500 / 0.000 / 0.500 | 0.506 / 0.506 / 0.506 | 0.887 / 0.886 / 0.951 | 0.891 / 0.886 / 0.961 | 0.884 / 0.891 / 0.953 | 0.797 / 0.828 / 0.962 | 0.891 / 0.889 / 0.953 | 0.903 / 0.899 / 0.966 |

## Subgroup and hotel analysis

Subgroup accuracy for character Linear SVM (each subgroup has 400 reviews total across the five held-out folds). Correct-class F1 uses truthful F1 for truthful subgroups and deceptive F1 for deceptive subgroups.

| Evaluation | Subgroup | Accuracy mean ± SD | Correct-class F1 mean ± SD |
|---|---|---:|---:|
| original_benchmark | negative_deceptive | 0.870 ± 0.031 | 0.930 ± 0.018 |
| original_benchmark | negative_truthful | 0.895 ± 0.042 | 0.944 ± 0.024 |
| original_benchmark | positive_deceptive | 0.890 ± 0.032 | 0.942 ± 0.018 |
| original_benchmark | positive_truthful | 0.925 ± 0.018 | 0.961 ± 0.010 |
| hotel_group_kfold | negative_deceptive | 0.870 ± 0.052 | 0.930 ± 0.030 |
| hotel_group_kfold | negative_truthful | 0.905 ± 0.046 | 0.950 ± 0.025 |
| hotel_group_kfold | positive_deceptive | 0.885 ± 0.034 | 0.939 ± 0.019 |
| hotel_group_kfold | positive_truthful | 0.920 ± 0.027 | 0.958 ± 0.015 |

Across the six text-model/feature configurations, truthful-negative subgroup accuracy is the weakest on average (0.756 original; 0.770 GroupKFold); deceptive-positive is strongest (0.920; 0.918). These are descriptive comparisons on four constructed dataset subgroups, not causal evidence. All model/subgroup/fold rows are available in `subgroup_metrics.csv`.

For character Linear SVM, hotel accuracy ranged from 0.838 to 0.975 on the original folds and 0.838 to 0.963 on GroupKFold, across 20 held-out hotels in each track. Per-hotel details for every model are in `hotel_metrics.csv`.

Character Linear SVM errors across each track (aggregated over the 1,600 out-of-fold predictions):
- `original_benchmark`: 72 false positives (9.0% of 800 truthful reviews), 96 false negatives (12.0% of 800 deceptive reviews). Traceable IDs, without review text, are in `errors.csv`.
- `hotel_group_kfold`: 70 false positives (8.8% of 800 truthful reviews), 98 false negatives (12.2% of 800 deceptive reviews). Traceable IDs, without review text, are in `errors.csv`.

## Duplicate sensitivity

Primary metrics include all original reviews. Sensitivity analysis retained the lexicographically first stable review ID in each exact-text training duplicate group and re-evaluated on the unchanged test partition. Evaluation sensitivity collapsed duplicate text hashes to one item; conflicting predictions use majority vote, ties predict deceptive, and continuous scores are averaged.

| Diagnostic | Configurations/folds | Mean F1 delta vs original | Range | Notes |
|---|---:|---:|---:|---|
| Training: one per exact-text group | 80 | +0.0809 | -0.0203 to +0.6667 | 80 diagnostics; test counts preserved |
| Evaluation: unique exact text | 48 | +0.0007 | +0.0000 to +0.0028 | 48 diagnostics; 1–2 repeated test items collapsed per affected fold |

For text models only, training duplicate removal changed deceptive F1 by small amounts: average deltas ranged from -0.0108 (character NB) to +0.0005 (character Logistic Regression); Linear SVM changes were within ±0.0035. The larger +0.667 change for most-frequent Dummy is a tie-breaking/class-frequency artifact after four truthful training items are removed, not evidence of improved text classification. Unique-text evaluation changed deceptive F1 by at most +0.0028 in the recorded diagnostics. No duplicates crossed subgroup, hotel, or original-fold boundaries. These results do not show that deduplication improves generalisation.

## Artefacts, tests, and limitations

Ignored experiment outputs include `config.json`, `split_manifest.csv`, `predictions.csv`, `fold_metrics.csv`, `aggregate_metrics.json`, `duplicate_sensitivity.csv`, `subgroup_metrics.csv`, `hotel_metrics.csv`, and `errors.csv`. Prediction and error files contain stable IDs and metadata but no raw review text. The standard-library independent verifier recomputed accuracy, precision, recall, F1, macro F1, ROC-AUC, confusion matrices, counts, review coverage, and split disjointness from saved files: **PASS** (25,600 prediction rows; 10 splits; 16 model/track pairs; 80 fold metric rows checked). It also rejects raw review text columns. `python -m unittest discover -s tests -v`: **31 passed**. Archive SHA-256 was rechecked against the acquisition inventory and remained `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`.

No transformer, API, frontend, or deployment work was started. No model weights are saved. The source corpus is CC BY-NC-SA 3.0; the audit's uncertainty around local ML training, resulting artifacts and a future public service remains unresolved. Keep these experiments and generated artifacts local; this report contains metrics only and does not include the corpus.

### References

- Ott, Choi, Cardie, and Hancock (2011), [Finding Deceptive Opinion Spam by Any Stretch of the Imagination](https://aclanthology.org/P11-1032/).
- Ott, Cardie, and Hancock (2013), [Negative Deceptive Opinion Spam](https://aclanthology.org/N13-1053/).
