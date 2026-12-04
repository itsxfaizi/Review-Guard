# ML methodology

## Research sequence

Do not skip stages or train the transformer before establishing traditional baselines.

1. **Dataset acquisition and audit:** use the original [Deceptive Opinion Spam Corpus v1.4](https://myleott.com/op_spam_v1.4.zip). Verify archive identity, integrity, provenance, file layout, labels, folds, hotel groups, sentiment groups, duplicates, and permitted use before training. Do not substitute an unverified Kaggle dataset.
2. **Traditional ML baselines:** DummyClassifier; TF-IDF with Logistic Regression, Multinomial Naive Bayes, and Linear SVM; evaluate word and character n-grams.
3. **Transformer:** fine-tune DistilBERT using PyTorch and Hugging Face Transformers only after the baselines are established; compare on matched evaluation objectives and metrics.

## Primary references

- Ott, Choi, Cardie, and Hancock (2011), “Finding Deceptive Opinion Spam by Any Stretch of the Imagination,” ACL 2011, pp. 309–319. [ACL Anthology record and paper](https://aclanthology.org/P11-1032/).
- Ott, Cardie, and Hancock (2013), “Negative Deceptive Opinion Spam,” NAACL-HLT 2013, pp. 497–501. [ACL Anthology record and paper](https://aclanthology.org/N13-1053/).

Use these primary papers when documenting the corpus and study design. The 2013 work extends the research to negative deceptive hotel reviews; verify exactly which files and folds are present in v1.4 during the audit rather than assuming archive structure.

## Three distinct evaluation objectives

Report these separately; success on one does not establish success on another.

1. **Original benchmark folds:** reproduce the corpus’s documented folds and protocol after verifying them. Report the protocol and any deviations.
2. **Hotel-group-held-out:** keep all reviews for a hotel on one side of each split. This tests generalization to held-out hotels and guards against hotel-level leakage.
3. **Independent product-review evaluation:** evaluate on a separately sourced, documented product-review dataset with understood labels and permitted use. This probes a different domain; hotel results must not be presented as evidence of e-commerce generalization.

Fit vocabulary, IDF, feature selection, calibration, and other learned preprocessing only on training partitions. Keep hyperparameter selection inside training data. Record split construction, class balance, seeds, metrics, and uncertainty/variance. Avoid using independent evaluation data to tune the model.

## Metrics and targets

Report precision, recall, F1, confusion matrix, and relevant class/split counts for each objective. Proposed initial research targets are **F1 0.80+**, **precision 0.80+**, and **recall 0.75+**. These are targets, not guaranteed results, acceptance promises, or permission for marketing claims. State class balance, threshold choice, and evaluation domain alongside metrics.

## Limits

The corpus concerns hotel reviews and constructed deceptive examples. Dataset performance does not establish that a model can prove deception or generalize to current reviews, other domains, or real-world fraud prevalence. Report limitations and avoid definitive product claims.

## Milestone 02 implementation protocol

The authoritative source is `data/raw/op_spam_v1.4.zip`. Before loading it, `scripts/run_baselines.py` verifies its SHA-256 against both the acquisition/audit artefact and the Milestone 01 recorded digest. Reviews are decoded in memory; no review text is written to experiment files. The archive, audit and licence provenance are documented in [DATA_AUDIT.md](DATA_AUDIT.md). The corpus is identified by the [ACL 2011 paper](https://aclanthology.org/P11-1032/) and extended to negative deceptive reviews by the [NAACL 2013 paper](https://aclanthology.org/N13-1053/).

### Target and metadata

Prediction target is veracity: truthful is encoded as `0`, deceptive as `1` (the positive class for precision, recall, F1 and ROC-AUC). Sentiment is derived from the audited polarity path and remains evaluation metadata. Subgroup, hotel, original fold, stable archive path/review ID, and text hash are also metadata. The estimator receives only a sequence of review text strings and target labels; metadata is used only for split construction and analysis.

### Original benchmark and hotel-group track

The archive and audit contain five original folds, each holding 80 examples per subgroup (320 reviews total) and the same four hotel IDs across all subgroups. This agrees with the papers' five-fold procedure, where each round tests four hotels and trains on the other sixteen. The original benchmark uses those exact fold names and assignments. The separate hotel generalisation track uses `GroupKFold(n_splits=5)` over the audited hotel identifiers. It is not assumed to produce the same membership: generated manifests are compared and the configuration explicitly records whether boundaries match. Both protocols assert that train/test review IDs and hotel IDs are disjoint and that each review appears in exactly one test fold. Neither protocol is a random review-level split. Since the source design already groups hotels, these protocols assess related hotel-held-out objectives and must not be described as independent domains or independent external validation.

### Features and model configurations

Every text model is a scikit-learn `Pipeline`, so TF-IDF vocabulary and IDF are learned only from that fold's training text. Word TF-IDF uses lowercase Unicode-accent-stripped word tokens, the default scikit-learn token pattern `(?u)\b\w\w+\b` (thus skipping one-character tokens), unigrams and bigrams, `min_df=1`, `max_df=1.0`, no feature-count cap, sublinear term frequency, and L2 normalization. Character TF-IDF uses lowercase raw characters, 3–5 grams, the same document-frequency, feature-cap, sublinear-TF, and normalization settings. No hyperparameter search is used. All models share the same outer folds. Logistic Regression uses L2 regularization, `C=1`, `liblinear`, and 2,000 maximum iterations. Multinomial Naive Bayes uses additive `alpha=1`. Linear SVM uses `LinearSVC(C=1, max_iter=10000)`. Dummy references use most-frequent and seeded stratified strategies. Seed is 1729. Naive Bayes receives non-negative TF-IDF values.

No model selection or threshold tuning is performed against held-out folds. The default classifier decision boundary is retained. ROC-AUC uses probabilities for Logistic Regression / Naive Bayes and the decision function for Linear SVM; it is omitted for Dummy classifiers without continuous ranking scores and marked undefined for one-class test subsets.

### Metrics and analysis

Per-fold accuracy, deceptive-class precision/recall/F1, macro F1, both class-specific precision/recall/F1, ROC-AUC when available, counts, class distribution, and a fixed-label confusion matrix are saved. Aggregate figures are the unweighted mean and sample standard deviation across outer folds; sample counts are reported separately. Subgroup metrics cover all four audited subgroups. Hotel metrics are saved for each held-out hotel, alongside traceable false-positive and false-negative review IDs without text.

The papers use the same five-fold four-hotels-held-out structure, but the ACL 2011 experiment reports nested model selection and micro-averaged precision/recall/F-score, and the NAACL 2013 SVM tunes its cost parameter by nested CV. This milestone intentionally reports fixed-configuration results without an inner search; it therefore reproduces the audited outer split design, not the full historical training/scoring procedure. Fold-wise means and sample standard deviations are used for the project comparison, and the per-review predictions permit independent pooled recomputation. Published scores are not treated as directly comparable targets.

### Duplicate sensitivity

Primary results retain every source record. In training sensitivity, each exact-text SHA-256 group appearing more than once in a training fold retains only the lexicographically smallest stable archive review ID; remaining occurrences are excluded only in that diagnostic refit. The test partition stays unchanged. In evaluation sensitivity, test predictions are grouped by exact decoded-text SHA-256. Each distinct text contributes once; if predictions conflict, the grouped predicted label is the majority, with ties assigned deceptive, and continuous ranking scores are averaged. The true label is taken from the first member; the audit establishes these exact groups are same-label and do not cross subgroup/hotel/fold boundaries. Per-review primary metrics are never replaced. Training sensitivity and evaluation deduplication are reported separately with their sample/group counts.

### Reproducibility, outputs, and limits

Run `.venv\Scripts\python.exe scripts/run_baselines.py` from the repository root in PowerShell. The experiment configuration records archive digest, seed, Python/platform and NumPy/scikit-learn versions, model/vectorizer settings, timestamp, target mapping, and evaluation definitions. Outputs under ignored `artifacts/experiments/baselines/` include the configuration, train/test split manifest, per-review predictions (no raw text), fold and aggregate metrics, duplicate sensitivity, subgroup and hotel metrics, and ID-only error table. The tests verify target encoding, training-only vocabulary, invalid feature rejection, metric behavior, duplicate handling, audited fold membership and grouped-split separation. Exact floating-point reproducibility can vary by library/build/platform; fixed seeds and boundaries are recorded.

Corpus source and collection are confounded with labels: truthful positive reviews originate from TripAdvisor, deceptive items were elicited via Mechanical Turk; the negative truthful/deceptive samples likewise differ in source and elicitation. Negative truthful labels are not gold-standard. The source is a small historical Chicago hotel corpus. Baseline scores therefore describe this corpus and its held-out hotel design only; they do not establish detection of real-world fraud or generalisation to other platforms, products, languages, or contemporary reviews. The audited CC BY-NC-SA 3.0 licence leaves training, model artifact, and public service use unresolved. Experiments remain local; do not publish dataset, model artifacts, or a service without that uncertainty being resolved.

### Milestone 03 evaluation infrastructure status

The current evaluation utilities support ID-only inference records, raw score metrics, subgroup/hotel/error summaries, validation-only temperature scaling and threshold selection, and matched SVM ID/label enforcement. Calibration metadata records validation review IDs, checkpoint revision, configuration hash, validation Brier/ECE, and threshold. The standalone verifier reconstructs source labels/metadata/text hashes and checks split/prediction integrity and metric reproduction without importing the training pipeline. These utilities are not results: no full fold predictions or calibrated test metrics have been generated. Full training remains explicitly gated.

### Milestone 03 end-to-end integration

`execute_fold` now connects the existing fold trainer to validation-only prediction, temperature/threshold locking, untouched test inference, provenance and ID-only prediction output, fold/subgroup/hotel/error metrics, and independent fold verification. Completion is recorded only after verification. Resume re-verifies all required files; valid completed folds are skipped. Incomplete or corrupted fold directories are retained with a timestamped suffix before restart. The repeatable aggregate command writes separate track results and matched Character Linear SVM comparisons only after all ten folds pass verification.

Integration was exercised with controlled fixtures rather than the trained smoke checkpoint on test data. This verifies orchestration and artifact contracts, not predictive quality. No full training or actual trained-model test inference has occurred. The benchmark remains one English hotel-review corpus; the two tracks are not independent external validation sets. Pakistani, international, product, Urdu-script and Roman Urdu generalization is unverified.

### Milestone 03 Linux evaluation protocol

For each fold, fit a scalar temperature on validation logits and select the threshold that maximizes deceptive-class validation F1. Ties favor the higher threshold. Lock both values before running test inference. Accuracy, precision, recall, F1, confusion matrices, subgroup and hotel metrics, and the ID-only error report use the calibrated probability at or above the locked threshold as the deceptive-class decision. The prediction file also preserves the raw argmax label for audit. ROC-AUC uses raw deceptive-class scores, and the matched character Linear SVM keeps its saved labels and decision scores. Calibration estimates concern this corpus. They do not estimate real-world fraud prevalence.

The completed run uses the preserved Windows-trained checkpoint for original benchmark fold 1 and Linux CPU training for the other nine folds. All ten folds were evaluated on Linux and independently verified. The local comparison is generated by `.venv/bin/python scripts/distilbert_experiment.py --aggregate` under `artifacts/experiments/distilbert/reports/`. See [PROGRESS.md](../PROGRESS.md) for measured resource use and matched results.
