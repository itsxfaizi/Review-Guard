# Progress

## Milestone 00 — Repository foundation and engineering harness

**Status:** Complete.

### Completed

- Created the repository guide, eight-milestone plan, product specification, architecture and ML methodology, quality gates, decision index, and initial architecture ADR.
- Added ignore rules for Python and Node environments/caches, build outputs, datasets, experiment artifacts, model weights/checkpoints, environment files, secrets, and credentials.
- Preserved three distinct evaluation objectives and the traditional-ML-before-DistilBERT research sequence.

### Verification evidence

- Confirmed all requested Milestone 00 files exist.
- Checked relative Markdown links, target paths, and heading anchors in the created documentation; all resolve.
- Cross-checked milestone order and approval gates, evaluation objectives, targets, product constraints, and architecture boundaries across documents; no contradictions found.
- Reviewed the complete contents of all 10 created files. The directory has no Git metadata, so there is no Git diff to inspect; no Git repository was initialized, as instructed.
- Confirmed no application source files or dependency manifests are present.
- No application code, dependencies, data, model weights, deployment configuration, Git repository, or commits were created.

### Environment observations (read-only)

- At initial inspection, the workspace was empty and was not a Git repository.
- Windows 11 Pro, 64-bit; Node.js, npm, pnpm, Git, and Docker CLI version commands responded.
- Python commands initially resolved to Windows Store aliases; after explicit approval, Python 3.12.10 was installed for Milestone 01 using winget. No Python packages were installed.
- Docker CLI could not connect to its engine.
- No package manifests, dependency files, or existing test commands were present.

## Milestone 01 — Dataset acquisition and audit

**Status:** Complete; awaiting user review. At this entry's date, Milestone 02 had not started; the later explicit authorization and work are recorded below.

### Completed

- Acquired only the original corpus from `https://myleott.com/op_spam_v1.4.zip`; final URL matched the requested URL. HTTP status 200. Retrieval timestamp and response headers are recorded in the ignored acquisition inventory.
- Acquisition runtime: PowerShell 7.6.9 / .NET 10.0.14. Audit runtime: Python 3.12.10; no Python packages were installed.
- Archive size: 1,172,634 bytes; SHA-256: `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`.
- Preserved the original ZIP unchanged at `data/raw/op_spam_v1.4.zip`; no extraction or redistribution was performed.
- Added a Python standard-library acquisition/audit CLI and synthetic `unittest` coverage. It rejects unsafe ZIP entries, validates provenance/checksum/inventory, audits structure and text, and writes JSON plus `docs/DATA_AUDIT.md`.
- Audited all 1,629 archive entries: 27 directory entries, 1,602 files, including 1,600 reviews and README/LICENSE.
- Verified 400 reviews in each of the four subgroups; 20 reviews per hotel per subgroup across 20 hotels. Combined totals are 800 truthful and 800 deceptive; 800 positive and 800 negative.
- Verified five folds of 80 reviews per subgroup. Each fold contains the same four hotel IDs across all four subgroups, matching the papers' hotel-held-out 4-of-20 design.
- All 1,600 review files decoded as UTF-8. Empty, whitespace-only, and control-character counts were zero. Character lengths: min 151, mean 806.391, max 4,159.
- Found four exact duplicate text groups (all within the negative truthful subgroup) and four groups under the documented whitespace/case/Unicode normalization. No records were removed. Near-duplicates were not computed.
- Read the archive README and LICENSE. The README states CC BY-NC-SA 3.0 Unported and asks users to cite the associated paper. Commercial-use suitability for the future public service remains unresolved; no raw data is redistributed.
- Reviewed both original ACL papers and documented the source/methodology differences and source-label confounding risk in `docs/DATA_AUDIT.md`.

### Verification evidence

- `python -m py_compile scripts/audit_dataset.py tests/test_audit_dataset.py` — passed.
- `python -m unittest discover -s tests -v` — 21 tests passed, including synthetic valid/invalid structures, labels, paths, folds, text integrity, duplicates, acquisition reuse/provenance checks, and deterministic output.
- `python scripts/audit_dataset.py acquire --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json` — passed by verifying and reusing the existing matching archive; it did not download again.
- `python scripts/audit_dataset.py audit --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json --output artifacts/dataset_audit --report docs/DATA_AUDIT.md` — **PASS, 0 errors, 0 warnings**.
- `artifacts/dataset_audit/audit.json` is the machine-readable result and is ignored by Git rules along with the raw archive and acquisition inventory. No model training, evaluation, or application features were added.
- The repository still has no `.git` metadata, so no Git diff or staged/committed-file check is available. `.gitignore` excludes `data/` and `artifacts/`; no Git repository was initialized.

### Remaining caveat and gate

The archive's non-commercial licence may constrain use in a future public service; confirm suitability before any such use. Independent product-review data remains a later, separate evaluation objective.

Milestone 01 is ready for review. **Do not begin Milestone 02 without explicit user approval.**

## Milestone 01 follow-up — duplicate boundaries and licence review

**Status:** Follow-up complete; awaiting user review. At this entry's date, Milestone 02 had not started; the later explicit authorization and work are recorded below.

### Additional findings

- Extended duplicate-group audit metadata with hotel and fold membership plus explicit boundary-crossing flags. The four original exact duplicate groups each contain two `negative_truthful` reviews; all duplicate members share hotel and original fold (two pairs in omni/fold3, one in affinia/fold2, one in monaco/fold1). No group crosses subgroup, hotel, or fold boundaries. Full stable archive paths and hashes are in `docs/DATA_AUDIT.md` and machine-readable detail in the ignored `artifacts/dataset_audit/audit.json`.
- Documented implications for benchmark and hotel-held-out evaluation, including leakage risk under random review splits and the possible weighting/double-counting effect. Original reviews remain intact.
- Reviewed the complete bundled CC BY-NC-SA 3.0 Unported license. Documented its explicit grant, non-commercial restriction, attribution and share-alike clauses, and the unresolved status of ML training, model artifacts, prediction services, and the contemplated use. No legal conclusion or rightsholder contact was made.

### Verification evidence

- Archive SHA-256 before and after: `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa` (unchanged).
- `python -B -m py_compile scripts/audit_dataset.py tests/test_audit_dataset.py` — passed.
- `python -B -m unittest discover -s tests -v` — **23 passed**: the original 21 cases plus two duplicate hotel/fold boundary tests.
- Re-ran the audit against the existing archive and acquisition inventory — **PASS, 0 errors, 0 warnings**; no download or extraction.
- No original review was modified. No model training, application development, dependency installation, or deployment work occurred in this follow-up. Git diff remains unavailable because the workspace is not a Git repository; no repository was initialized.

### Remaining uncertainty and gate

Legal interpretation of training, weights, embeddings, prediction services, commercial status, and rights coverage requires counsel and/or rights-holder clarification. The rights holder was not contacted. The user subsequently explicitly approved Milestone 02; work and evidence follow.

## Milestone 02 — Traditional ML baselines

**Status:** Complete; stopped at the Milestone 02 gate. No Milestone 03 work started.

### Completed

- User explicitly approved Milestone 02 in the pasted milestone request. Reused the original corpus and passing Milestone 01 audit; verified source ZIP SHA-256 `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa` against the acquisition inventory and hard-coded expected digest before reading review text.
- Added `scripts/run_baselines.py`: truthful=0, deceptive=1; review text is the sole model input. Saved audited metadata only for grouping and analysis. Added fixed word/character TF-IDF pipelines for Logistic Regression, Multinomial Naive Bayes and Linear SVM, plus most-frequent and seeded stratified Dummy classifiers.
- Preserved all five original folds and added separate `GroupKFold(5)` hotel-held-out partitions. The two tracks both exclude held-out hotels from training, but have different fold boundaries. Every one of 10 splits has disjoint train/test review IDs and hotel IDs, and each review occurs in exactly one test fold per track. Each original test fold has 320 examples, 80 per subgroup, across four hotels.
- Saved 25,600 held-out predictions, 10 train/test manifests, 80 fold-metric rows, aggregate metrics, duplicate-sensitivity outputs, subgroup and hotel metrics, and ID-only errors under ignored `artifacts/experiments/baselines/`. No raw review text or model weights were saved.
- Added duplicate diagnostics: exact-text training groups retain the lexicographically first stable ID; evaluation sensitivity collapses each text hash to one vote, majority predicted label with deceptive tie break, and mean score. Original-corpus results retain every review.
- Added an independent standard-library artifact verifier and a results-report renderer. Published the actual fold, subgroup, hotel, error and duplicate findings in `docs/BASELINE_RESULTS.md`; updated `docs/ML_METHODOLOGY.md` with feature settings, targets, split design, metrics, safeguards, limitations and reproduction commands.
- The original papers use nested model selection (including SVM cost tuning); this milestone deliberately used fixed initial configurations without nested tuning or threshold selection. This deviation is documented; the audited outer folds are preserved, but this is not an exact replication of published model selection or scores. No published score comparison is claimed.

### Verification evidence

- Local environment was absent from standard PATH and initially had no scikit-learn/NumPy. With user approval, created ignored project-local `.venv` and installed scikit-learn with dependencies; no system Python configuration was changed. Runtime: Python 3.12.10, scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0, narwhals 2.29.0, threadpoolctl 3.8.0, cloudpickle 3.1.3.
- `.venv\Scripts\python.exe -m py_compile scripts/run_baselines.py scripts/verify_baseline_artifacts.py scripts/render_baseline_report.py tests/test_baselines.py` — passed.
- `.venv\Scripts\python.exe -m unittest discover -s tests -v` — **31 passed**, including the 23 existing audit cases and new tests for target metrics, vocabulary fit boundary, invalid feature representation, grouped hotel/review disjointness, audited source duplicate groups, deterministic training duplicate collapse, and unique-text evaluation aggregation.
- `.venv\Scripts\python.exe scripts/run_baselines.py` — completed: 25,600 predictions, 16 model/track aggregates, and distinct hotel-group test boundaries.
- `.venv\Scripts\python.exe scripts/verify_baseline_artifacts.py` — **PASS**: independently recomputed accuracy, precision, recall, F1, macro F1 and counts from saved predictions for 80 model/fold rows; verified 10 split manifests, hotel/review disjointness, complete 1,600-review OOF coverage for all 16 model/track combinations, and absence of raw text columns.
- Re-loaded the verified archive and rechecked all five original folds plus five GroupKFold splits. Source archive SHA-256 remains unchanged. `.gitignore` excludes `data/`, `artifacts/`, and `.venv/`; repository has no `.git` metadata, so Git status/tracking cannot be checked.

### Results and limits

- Highest average deceptive F1 in both tracks: character Linear SVM, 0.893 ± 0.013 on original folds and 0.893 ± 0.019 on GroupKFold; average accuracy 0.895 in both. Word Linear SVM: F1 0.890 ± 0.023 and 0.888 ± 0.011 respectively. Full results and fold variability are in `docs/BASELINE_RESULTS.md`.
- Across six text configurations, negative-truthful subgroup accuracy was lowest on average (0.756 original; 0.770 GroupKFold). Character Linear SVM hotel accuracy ranged 0.838–0.975 and 0.838–0.963 respectively across 20 hotels.
- Duplicate sensitivity did not materially change text-model results in most cases. Training deduplication caused mean deceptive-F1 shifts between -0.0108 (character NB) and +0.0005 (character Logistic Regression); unique-text evaluation shifts were at most +0.0028. The larger dummy-model change reflects a class-frequency tie-break after removing truthful duplicates, not text-learning improvement.
- Licence questions about local training, model artifacts and a future public prediction service remain unresolved. Work stayed local. The baseline does not show generalization outside this corpus, and no independent product-review dataset was used.
- No transformer, application/API, frontend, database, authentication, or deployment functionality was introduced. Stop here; Milestone 03 requires explicit approval.

## Milestone 03 — evaluation infrastructure follow-up

- Added isolated test prediction helpers, subgroup/hotel/error summaries, metric aggregation inputs, validation-only temperature scaling and F1 threshold selection with calibration provenance. Prediction rows contain IDs/metadata, labels, logits, uncalibrated softmax scores and an empty calibrated field until calibration is locked; raw text is excluded.
- Strengthened `scripts/verify_distilbert_artifacts.py` to independently reconstruct source metadata and duplicate hashes from the archive; validate prediction coverage, labels, logits/softmax consistency, and saved per-fold metrics; reject calibration provenance that includes test IDs. It imports only the existing dataset path mapping, not the trainer/controller.
- Fold completion now requires a completion status, revision, validation loss, history, and a parseable safetensors checkpoint. Incomplete folds restart at fold level; valid completed folds are skipped with `--resume`; corrupt completed outputs cause a refusal.
- Verification: 42 project tests passed; baseline verifier passed; DistilBERT manifest verifier passed (16,000 rows, 10 folds, 0 errors); Python compilation passed. Dry-run enumerated 10 tasks; all are currently incomplete/train. Full experiment and model-based test inference remain unrun.
- No baseline artifacts, source archive, model downloads, or training outputs were changed in this follow-up. Remaining gate: end-to-end orchestration does not yet emit prediction/metric artifacts automatically after each fold, and aggregate comparison report generation requires a dedicated command before full experiment readiness.

### Milestone 03 end-to-end integration verification

- Connected fold training to validation-only calibration/threshold fitting, then test prediction, metrics and independent fold verification. Fold completion requires all provenance, history, checkpoint, validation/test predictions, calibration and reporting artifacts to pass verification.
- Resume skips only verified complete folds. Incomplete or corrupt outputs are preserved with timestamped names before restart. Repeatable aggregate JSON/Markdown generation keeps original benchmark and hotel-held-out tracks separate and matches saved character-SVM test IDs and labels.
- Fixture tests cover fold workflow, resume, aggregate repeatability, calibration isolation and corrupted artifact rejection. The actual smoke checkpoint was not run on test records; fixtures are not predictive-performance evidence.
- Verification through `scripts/milestone03_env.ps1`: full suite **44 passed**; baseline verifier passed; DistilBERT split verifier passed (16,000 rows, 10 folds, zero errors); compilation passed; dry-run listed all ten expected folds as incomplete/train. No full training or actual test-set model evaluation occurred. Baseline artifacts remain unchanged.

- Execution pause requested: fold1 training completed and its checkpoint/history were preserved; validation predictions and calibration artifact were present. Experiment controller processes were stopped before a verified test prediction, metrics, or fold completion artifact was recorded. Fold1 remains incomplete; no aggregate or benchmark conclusion exists. Resume only after explicit user instruction.
