# ReviewGuard character LinearSVC model card

## Artifact and intended use

Milestone 04 approved a local CPU scikit-learn character TF-IDF and LinearSVC pipeline. Bundle v1 lives under `artifacts/serving/linear-svm-char-v1/`. Its manifest records the corpus and pipeline digests, complete estimator parameters, training approval and dependency versions. See [serving evidence](SERVING_EVIDENCE.md) for the exact published local bundle digests.

Use it to estimate which training label a review resembles. The signed LinearSVC decision margin is unbounded. A strictly positive margin selects `deceptive` (1). A zero or negative margin selects `truthful` (0). There is no approved calibration, so the service returns the margin without a probability or confidence percentage. Text measurements describe the input independently of the model.

## Training and evaluation

The approved final fit uses all 1,600 audited English hotel reviews, 800 per label, with seed 1729. It reuses the baseline estimator unchanged. The fitted TF-IDF uses lowercase character 3–5 grams, sublinear term frequency, smoothed IDF and L2 normalization. The linear classifier uses C=1, squared hinge loss, L2 penalty and 10,000 maximum iterations. No tuning or added preprocessing was performed.

In the original benchmark and hotel-group holdouts, character LinearSVC averaged deceptive-class F1 of 0.8934 and 0.8929, ahead of DistilBERT's 0.8527 and 0.8731. Both tracks partition the same corpus. These cross-validation scores describe the recipe in those experiments. The full-corpus bundle has no independent held-out evaluation. See [baseline results](BASELINE_RESULTS.md) and [evaluation methodology](ML_METHODOLOGY.md).

## Limits and handling

The corpus contains historical English reviews from Chicago hotels, including constructed deceptive examples and web-sourced reviews labeled truthful. Collection differences may influence predictions. Review labels do not establish fraud or intent. Product reviews, Pakistani and other international populations, Urdu and Roman Urdu remain unverified. Public-use licensing is unresolved.

Only load a trusted local bundle. Joblib uses pickle and can execute code while loading. SHA-256 detects corruption relative to the trusted manifest. An attacker who can replace both files can replace their contents and digest. Fitted vocabulary can reveal training fragments, so keep the bundle local and out of Git.
