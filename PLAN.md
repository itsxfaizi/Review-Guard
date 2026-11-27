# Implementation plan

This plan preserves eight separately verifiable milestones. Approval to work on a milestone does not approve later milestones. At each stopping condition, record evidence in [PROGRESS.md](PROGRESS.md) and wait for explicit approval before proceeding.

## 00. Repository foundation and engineering harness

- **Scope:** Repository guidance, product and architecture documentation, ML methodology, quality gates, decision-record process, and ignore rules. No application code.
- **Prerequisites:** Approval for Milestone 00.
- **Tasks:** Create the agreed documentation; establish the milestone plan and evidence-based progress log; add ignore rules for local environments, secrets, datasets, and model artifacts.
- **Acceptance:** All requested docs exist, internal links resolve, all eight milestones and gates are documented, constraints and open questions are explicit, and no dependencies or application features are introduced.
- **Verification:** Inspect every created file; check Markdown links and referenced paths; cross-check milestones, evaluation objectives, targets, and constraints across docs; inspect the complete change set.
- **Evidence:** File list, link-check result, consistency review, and change review in `PROGRESS.md`.
- **Stop:** Stop after Milestone 00. Do not acquire data or begin Milestone 01 without explicit approval.

## 01. Dataset acquisition and audit

- **Status:** Complete; awaiting review. Milestone 02 remains gated on explicit approval.
- **Scope:** Acquire and audit the original Deceptive Opinion Spam Corpus v1.4 from <https://myleott.com/op_spam_v1.4.zip>; establish provenance, archive integrity, file layout, labels, hotel/sentiment groups, duplicates, and documented folds. Record permitted use and citation details.
- **Prerequisites:** Milestone 00 accepted; explicit approval to begin Milestone 01; usable Python environment. No substitute dataset without a documented decision and approval.
- **Tasks:** Obtain the original archive; record source and checksum; inspect the archive without committing data; write a reproducible audit; document uncertainties against the ACL 2011 and NAACL 2013 primary references.
- **Acceptance:** Dataset identity and structure are established, labels and split metadata are understood, audit is reproducible, and data-use constraints are recorded.
- **Verification:** Run the audit against the obtained corpus and reconcile counts/structure with source materials; check repository status to ensure data is not accidentally tracked.
- **Evidence:** Source URL, checksum, audit script and output, data-use notes, and paper citations.
- **Stop:** Stop if source, integrity, provenance, labels, fold definitions, or permitted use cannot be established.

## 02. Traditional ML baselines

- **Scope:** DummyClassifier; word- and character-level TF-IDF n-grams with Logistic Regression, Multinomial Naive Bayes, and Linear SVM.
- **Prerequisites:** Milestone 01 accepted; explicit approval; audited data available locally; Python environment approved and usable.
- **Tasks:** Define reproducible pipelines; fit preprocessing only on training partitions; tune only within training data; evaluate original benchmark folds; report metrics, confusion matrices, and split details.
- **Acceptance:** Every specified baseline runs reproducibly and is reported against the agreed objective without leakage.
- **Verification:** Run documented baseline commands and confirm split and preprocessing boundaries from code/configuration.
- **Evidence:** Versioned configurations, run commands, metrics, confusion matrices, seeds, and environment details; no fabricated or selectively omitted results.
- **Stop:** Do not start transformer training until baseline results and methodology are reviewed and explicitly approved.

## 03. DistilBERT training and evaluation

- **Scope:** Fine-tune DistilBERT with PyTorch and Hugging Face Transformers; compare with Milestone 02 baselines.
- **Prerequisites:** Milestone 02 accepted and explicit approval; model training resources and artifact handling reviewed.
- **Tasks:** Specify tokenization/truncation, seeds, training configuration, and resource use; train and evaluate on the same distinct evaluation objectives where data permits; report variability and limitations.
- **Acceptance:** A reproducible comparison exists and resource requirements are measured; no hotel-to-product generalization claim is inferred from hotel-only results.
- **Verification:** Run documented training/evaluation commands and compare metrics under matching splits and metrics.
- **Evidence:** Configuration, run metadata, evaluation outputs, resource measurements, and model artifact location (weights remain ignored unless explicitly approved for tracking).
- **Stop:** Stop if comparison is not methodologically valid or resource needs are not understood.

## 04. FastAPI inference service

- **Scope:** Backend validation and inference with a documented request/response contract.
- **Prerequisites:** Model choice reviewed after Milestone 03; explicit approval; approved runtime and artifact handling.
- **Tasks:** Define schema, input limits, validation and error behavior; load the chosen model; expose inference and health behavior; avoid storing input text.
- **Acceptance:** Contract is documented and implemented; valid and invalid requests behave as specified; logs do not expose raw review text.
- **Verification:** Run documented API checks, including boundary and error cases.
- **Evidence:** Contract, example requests/responses, check results, and privacy/logging review.
- **Stop:** Stop before frontend integration if inference artifact, limits, or API behavior is unstable.

## 05. Public-facing frontend

- **Scope:** Next.js/TypeScript public review-entry and result flow.
- **Prerequisites:** Milestone 04 contract accepted; explicit approval.
- **Tasks:** Implement accessible input, submission, loading, error, and result states; explain uncertainty and model limits; call the API through the documented contract.
- **Acceptance:** The user can submit review text and understand the estimate and its limitations; no chatbot or unrelated dashboard features.
- **Verification:** Run documented frontend checks and manually walk through success, validation, loading, and error states.
- **Evidence:** Build/check output and a recorded walkthrough or screenshots.
- **Stop:** Stop before hardening if the end-to-end flow or wording needs review.

## 06. Integration, quality, and security

- **Scope:** Cross-component integration, privacy, input boundaries, accessibility, dependency/configuration hygiene, and security review.
- **Prerequisites:** Milestones 04 and 05 accepted; explicit approval.
- **Tasks:** Exercise end-to-end behavior; inspect data flow and logs; review limits, error paths, secrets, dependency risks, and accessibility; resolve findings.
- **Acceptance:** Quality gates pass, no unresolved high-impact privacy/security issue remains, and limitations are visible to users.
- **Verification:** Run documented automated checks and manual reviews from [QUALITY_GATES.md](docs/QUALITY_GATES.md).
- **Evidence:** Check results, findings, resolutions, and final review notes.
- **Stop:** Stop for unresolved high-impact issues; do not deploy.

## 07. Free deployment and release

- **Scope:** Evaluate free deployment options against measured model resources and current free-tier limits; prepare and release the approved product.
- **Prerequisites:** Milestone 06 accepted; explicit approval for provider selection and deployment; credentials supplied through an approved secret mechanism.
- **Tasks:** Compare options using measured memory, storage, latency, sleep/availability, request, and data-retention limits; document the choice; prepare rollback and release notes; deploy only after explicit deployment approval.
- **Acceptance:** The selected option meets documented constraints, release checks pass, privacy behavior is understood, and public claims match evidence.
- **Verification:** Check deployed UI/API, limits, privacy behavior, and rollback path using documented smoke checks.
- **Evidence:** Provider comparison and date, approved configuration, smoke-check results, and release notes.
- **Stop:** Stop if no viable free option meets constraints or any deployment/credential approval is absent.
