# Progress

## Public release and live Vercel demo (2026-12-07)

**Status:** The owner approved public SVM weights under noncommercial terms and a free demo, then canceled the Render path. The public [repository](https://github.com/itsxfaizi/Review-Guard), [frontend](https://review-guard-frontend.vercel.app), and [API health endpoint](https://review-guard-api.vercel.app/health) are live. No Render service was created.

- Released the character TF-IDF/Linear SVM model in `deployment/model/` with separate CC BY-NC-SA 3.0 model terms, corpus and paper credits, and no original dataset. Repository code remains MIT. The researcher's positive reply covered the described free, noncommercial uses; the [rights review](docs/RIGHTS_REVIEW.md) retains the third-party-review uncertainty.
- Deployed the API as a Vercel Python Function with a root `app.py`, Python 3.13.18 and hash-locked root dependencies. The initial Vercel build rejected a `requirements.txt` include directive; commit `d8dad48` supplied the full lock contents and deployed successfully. Live `/health` returned `{"ready":true}`. A live analysis POST returned HTTP 200, a truthful label and signed margin `-0.5087177427232219`, with CORS allowing the exact frontend origin.
- Changed the frontend's public API origin variable to `NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN` in commit `cdcbfbd`; local typecheck and production build passed. Vercel's production deployment for that commit showed **Ready**. The live page analyzed the same 57-character hotel-review sample and displayed “Resembles truthful examples.” No hosted load, uptime, or cross-browser claim follows from this smoke test.
- Recorded the Vercel-only hosting choice in [ADR-0003](docs/decisions/ADR-0003-vercel-demo-hosting.md). Older preparation sections below are historical and should not be read as the current release status.

## Public model and nonproduction deployment preparation (2026-12-04)

**Status:** The owner requested public noncommercial SVM weights and selected Vercel Hobby plus Render Free for a demo. Local release preparation is in progress; no public repository, model upload or hosted service is claimed yet.

- Prepared a separate MIT code licence and CC BY-NC-SA 3.0 model terms scoped to rights the project can grant. Added corpus/paper attribution to the README and frontend, and model terms/card next to the verified 1,977,635-byte pipeline. No original review data is included. The corpus rights assessment records residual third-party rights uncertainty and the owner's release choice.
- Verified the public pipeline SHA-256 remains `ee0557b5fa96eaa87af9b7524d2702669cbc10a70a67da0301ecf1ec6fdd6a28` and the fitted vocabulary is character 3–5 grams with 146,409 entries and no deliberately packaged raw review text. `deployment/model/pipeline.joblib` is now eligible for explicit Git staging; other datasets, research artifacts and Qwen weights remain ignored.
- The current Python suite passed 51 tests with two skips. The original serving verifier passed; the baseline verifier checked 25,600 prediction rows and 80 fold metric rows; the DistilBERT manifest verifier passed for 16,000 rows and ten folds. The public model copy loaded successfully. Frontend TypeScript, ESLint, eight API tests and a production build passed on the host; the first invocation used a fallback pnpm/Node toolchain, so the pinned pnpm 12.23.0 and Node 22.23.1 were checked separately for TypeScript and ESLint. Hosted checks remain pending.
- Built `Dockerfile.render` locally with the public model package and expected pipeline digest; the image build and model load succeeded. A local run constrained to 512 MiB and 0.1 CPU returned ready and a synthetic analysis 200; measured cgroup `memory.peak` was 288,886,784 bytes and warm `docker stats` was 165.6 MiB. These are local checks, not hosted evidence. The container was removed. Five mocked production browser tests passed; two real-API browser tests were skipped in this run. Targeted staged-source and Git-history credential-pattern scans found zero matches, and `git diff --cached --check` passed after removing a trailing blank line.


## Qwen zero-shot pilot preparation (2026-12-04)

**Status:** Local-only fixed-prompt comparison completed after explicit approval to download the pinned weights. This zero-shot candidate is not suitable to replace the SVM on the measured sample or to serve through the existing 512 MiB host candidate.

- Three Luna read-only reviews checked current model choices, exact saved evaluation artifacts and local resource fit. Selected official Apache-2.0 Qwen2.5-0.5B-Instruct as the smallest conventional instruct candidate for the initial host experiment. The pinned FP16 weight is about 988 MB, so this is not a Render Free deployment candidate as-is.
- Added [frozen Qwen pilot protocol](docs/QWEN_PILOT.md), local-only inference script and two unit checks. The fixed 80-review sample covers each of 20 hotels × four corpus subgroups once; saved character SVM out-of-fold predictions are matched by ID and label. Review text and generated responses are excluded from output artifacts. No application serving path changed.
- `.venv/bin/python -m unittest tests.test_qwen_zero_shot_pilot -v` passed 2 tests; Python compilation and `git diff --check` passed. The existing `.venv` contains CPU PyTorch and Transformers; no new dependency was installed.
- Following the user's explicit approval, downloaded only the pinned Qwen snapshot into ignored `artifacts/models/`; its 988,097,824-byte weight SHA-256 matched `fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe`. The eight-review smoke ran successfully, but its first eight sorted records were all deceptive and were not used for quality selection.
- The frozen full 80-review run produced 80 valid labels on a balanced 40/40 sample. Qwen accuracy/F1 was 0.4125/0.4946 versus matched SVM 0.8875/0.8861. Independent recomputation from ID-only output matched the script. Qwen confusion matrix was `[[10,30],[17,23]]`; SVM was `[[36,4],[5,35]]`. The run took 2:13.87 wall time with four CPU threads; maximum process RSS was 3,413,428 KiB. Per-review host inference median/p95/max was 1.472/2.829/5.056 s. See [pilot evidence and limits](docs/QWEN_PILOT.md). No serving code, provider configuration or public model distribution changed.


## Milestone 07-A — researcher reply recorded (2026-12-04)

**Status:** The corpus researcher replied positively to the described free, noncommercial ReviewGuard use. Release and deployment remain gated by the remaining rights and provider review and by separate user approval.

- The user supplied their 2026-11-30 email to Dr. Myle Ott asking about (1) free public inference with the trained character TF-IDF/Linear SVM classifier, (2) transfer of that model to a hosting provider or private registry, and (3) distribution of the trained model with an open-source project. The email stated that the original dataset would not be redistributed or the service monetized, and that publications and dataset sources would be credited.
- Dr. Ott replied on 2026-12-03: “Sure, that seems fine. Good luck with the project.” This is direct written assent from the contacted researcher to the use as described. The reply does not specify licensing terms, speak for every rights holder of the web-sourced review texts, or address a broader commercial use. Preserve the email as the source evidence; this progress note is a summary, not a substitute for the message.
- Review remaining rights and attribution obligations before public model distribution or serving. Provider/account eligibility, Render Free's non-production restriction, hosted behavior and the deferred M06 checks remain as documented. No model transfer, registry push, account activation, deployment or release was performed in this update.
- Completed a source-based [rights and attribution review](docs/RIGHTS_REVIEW.md). It recommends a private-model, free, noncommercial demo path only after documented acceptance of residual third-party-review uncertainty and separate approvals; it defers public model download and rules out corpus redistribution under the current proposal. Visible source credit is specified for implementation before release. This is a planning conclusion, not a legal clearance.

## Milestone 06 — production readiness audit (2026-11-30)

**Status:** Engineering gate open with documented follow-ups. Initial source, dependency inventory and artifact checks completed. Host production build, Chromium and Firefox integration, and pnpm audit passed. Native WebKit, expanded Python audit coverage, packet-level privacy capture and manual Orca speech remain documented follow-ups. Licensing review is deferred for the planned open-source release and is not an M06 engineering gate in this record.

- Recorded the environment, baseline tests, build asset size and artifact digests. Dataset audit, baseline and DistilBERT manifest verification and serving checks passed.
- Disabled CDN-backed interactive API docs, added browser and API response headers, and added regression checks. Extended the local smoke for stepped concurrency and browser checks for optional axe, LCP and CLS. Existing model artifacts and limits were preserved.
- The host pnpm audit returned zero advisories across 431 reported dependencies. All five host Chromium tests passed in 11.8 seconds. Lab LCP was 40 ms mobile and 44 ms desktop, with CLS 0 and 0.00001256. All four host smoke runs passed at concurrency 1, 2, 4 and 8. At concurrency 1, p95 was 5.029 ms for 100 code points and 5.765 ms for 10,000. Post-run RSS ranged from 170,132 to 170,268 KiB. Every burst returned only expected success and busy responses. Host pip-audit found zero advisories for 50 packages and skipped the research-only CPU PyTorch wheel. Bandit reported 46 low and three medium findings, with no high findings. Gitleaks found no leaks in scanned history and working source. Chromium with axe-core passed all five tests and reported no critical or serious violations in the two tested result states. An isolated offline frozen-lockfile install passed with all 359 packages reused and an identical lock hash. Added a host check for live 429 recovery across two rate windows with RSS sampling. The host recovery check passed across two real rate windows. Both returned 429 with Retry-After, and all 60 subsequent maximum-size analyses succeeded on the same worker. RSS rose 124 KiB over 120.53 seconds. The isolated production build passed on the host and the generated files were verified. The paced host run passed with 49 successful and 211 expected rate-limited responses in 129.52 seconds. RSS rose 120 KiB. Chromium and Firefox each passed five production tests with axe. LCP was 84–134 ms, click-to-two-frames was 13–22.8 ms, and static transfer was 142,379 bytes per viewport. Chromium CLS stayed below 0.000013. Firefox did not expose CLS entries. Playwright WebKit was blocked by missing host libraries; native Fedora WebKitGTK was present but its WebDriver session could not be established. Licensing review is deferred for the planned open-source release. Orca speech was explicitly deferred by the user. Other residual verification limits are listed in [readiness evidence and host commands](docs/READINESS_AUDIT.md).
- Reproduced keyboard focus loss during loading from the in-app browser report. The submit control now retains focus while its request guard prevents duplicates, and the alert owns failure announcements. Chromium and Firefox each passed all five updated production tests with axe. Actual Chromium tab zoom at 200% and 400% passed automated keyboard and horizontal overflow checks. A follow-up manual attempt was blocked by unavailable Firefox desktop and host audio access. The reloaded in-app Chrome walkthrough confirmed that Analyze retained focus after keyboard submission. Loading focus passed controlled delayed-response automation. Orca speech and manual Firefox zoom remain unverified.

- The user chose to skip the manual Orca listening check. Spoken announcements remain unverified. Other pending evidence remains listed in the readiness audit.

## Milestone 05 — ReviewGuard frontend (2026-11-30)

**Status:** Milestone 05 passed. The frontend, production build and real-API browser verification are complete.

- Added a responsive Next.js, TypeScript and Tailwind frontend connected directly to the configured FastAPI origin. It handles review validation, submission, retry, errors and cautious result display. Review text stays in browser memory and is sent only to the configured API.
- The host installed dependencies with pnpm 12.23.0, generated the lockfile and installed Playwright Chromium. Corrected the Fetch mock types from the first host typecheck. TypeScript, ESLint with zero warnings and all four API client tests then passed. Playwright discovered five tests, including real-API privacy and mobile and desktop screenshot checks.
- The host production build passed. The first browser run failed on three ambiguous alert selectors and two unavailable API responses. Scoped alert checks to the form and configured Playwright to start a dedicated model-loaded API with readiness on port 8001. The corrected host run passed all five Chromium tests in 11.7 seconds. Both viewports returned real analysis results from the approved bundle. Keyboard and focus, validation, timeout, retry, duplicate prevention, overflow and browser privacy checks passed. Inspected the full-page idle and result-panel screenshots at 390 px and 1,440 px. Evidence is under ignored `artifacts/frontend-smoke/`. The backend, corpus and experiment artifacts were preserved. See [frontend setup and host verification](docs/FRONTEND.md). Work stopped at Milestone 05 pending explicit Milestone 06 approval.

## Milestone 04 — local inference API (2026-11-30)

**Status:** Milestone 04 passed. The approved local serving bundle is fitted, verified and wired, and the model-loaded host HTTP smoke passed.

- Verified the original corpus digest and saved baseline recipe, then fitted the approved character TF-IDF and LinearSVC on all 1,600 audited reviews without tuning. The ignored v1 bundle holds the pipeline, manifest and model card. The full-corpus fit is for serving. The existing fold measurements remain the evaluation evidence.
- The baseline verifier passed for 25,600 predictions and 80 fold metric rows. The DistilBERT manifest and all ten fold verifications passed. The serving verifier checked the fitted pipeline, recipe, provenance and checksums. The dataset and experiment artifacts were preserved.
- All 55 unittest cases passed, including exact native-to-HTTP label parity, margins within absolute tolerance 1e-12 and one load per worker, plus unavailable-artifact and API guardrail checks. The sandboxed runner used a temporary polling selector for asyncio wakeups. An initial parity fixture set contained only negative margins. The corrected synthetic set covers both signs and passed.
- The native verifier measured a 335.828 ms load and an 8.982 ms p95 for 10,000 code points across 100 warm calls. The bundle is 1,982,215 bytes. The earlier API-only Uvicorn smoke passed with 385.4 ms cold startup and 48,348 KiB warm RSS. The host model-loaded smoke passed native-to-HTTP parity, readiness, OpenAPI, errors, chunked body limits and live privacy. It measured 1,679.5 ms cold startup, 1,287.966 ms for the worker model load and 170,260 KiB warm RSS. Warm HTTP median/p95/max was 2.980/6.915/11.227 ms for 100 code points and 9.994/12.922/15.436 ms for 10,000. Four concurrent maximum-size requests returned two successes and two busy responses in 27.560 ms. Existing limits were retained.
- The [API contract](docs/API.md), [serving evidence](docs/SERVING_EVIDENCE.md), [model card](docs/MODEL_CARD.md) and [serving ADR](docs/decisions/ADR-0002-local-api-boundary.md) record the contract, provenance and limits. Stop at Milestone 04.

## Milestone 03 — Linux experiment resumed (2026-11-29)

**Status:** Complete as of 2026-11-30. All ten folds have independently verified test predictions and the matched comparison is complete. The immutable source for original benchmark fold 1 was the preserved Windows checkpoint. The remaining nine folds were trained on Linux CPU.

- Offline `.venv/bin/python -u scripts/distilbert_experiment.py --resume` skipped verified fold 1 and completed the remaining nine folds in 4:57:45. GNU time reported peak RSS of 2,204,156 KiB. The ignored run log is `artifacts/experiments/distilbert/linux-full.IkGt9K3J.log`.
- `.venv/bin/python scripts/distilbert_experiment.py --aggregate` generated the comparison JSON and Markdown, and `.venv/bin/python scripts/verify_distilbert_artifacts.py` passed. A separate Python check re-ran the fold verifier on all ten saved artifact sets, matched all 3,200 held-out predictions to SVM IDs and labels, and reproduced confusion matrices, accuracy, precision, recall, F1 and aggregate means and sample standard deviations from saved artifacts.
- Mean deceptive-class F1 ± sample SD for DistilBERT and character Linear SVM was 0.8527 ± 0.0319 versus 0.8934 ± 0.0130 on the original benchmark, and 0.8731 ± 0.0194 versus 0.8929 ± 0.0193 on the hotel-group track. The two tracks draw from the same corpus. These results support a comparison within that corpus. Product-domain generalization and the documented licence uncertainty remain unresolved.

- The CPU wheel passed `python -m zipfile -t`. The installed environment reported PyTorch 2.15.0+cpu, no CUDA runtime, Transformers 5.24.1 and NumPy 2.5.5. Copied the original corpus, audit, split and baseline artifacts, and cached pinned model into ignored paths. The archived Windows checkout was left untouched. The new pre-registration preserves the audited manifest and baseline prediction digests and makes the validation-threshold classification rule explicit.
- `.venv/bin/python -m unittest discover -s tests` passed all 45 tests. The baseline verifier passed for 25,600 prediction rows and 80 fold metric rows. The DistilBERT manifest verifier passed for 16,000 rows and ten folds. The dry run identified one complete fold and nine training tasks.
- `scripts/distilbert_pipeline.py --smoke --device cpu` ran offline with four training reviews and four validation reviews. It took 7.41 seconds and peaked at 1,729,588 KiB RSS. The saved checkpoint produced four validation predictions. A separate four-review 256-token resource probe took 9.62 seconds including startup and peaked at 1,728,004 KiB RSS. Neither probe measured model quality or full-fold runtime.
- The archived fold 1 checkpoint reproduced the 320 saved validation logits on Linux within a maximum absolute difference of 0.000002306. Refitting from the saved validation logits reproduced temperature, threshold, Brier score and ECE. A copy of that checkpoint evaluated 320 held-out reviews in 68.47 seconds including validation, test and verification. The fold-scoped verifier passed, independently recomputing calibration and test metrics and checking the checkpoint hash.
- Original benchmark fold 1 DistilBERT accuracy, F1 and ROC-AUC were 0.8531, 0.8597 and 0.9275. Matched character SVM values were 0.8813, 0.8834 and 0.9497. The models matched the same 320 IDs and labels. Results from this fold cannot establish a track-wide comparison. The corpus licence uncertainty remains open.

## Milestone 03 — Linux environment stop gate (2026-11-29)

**Status:** Incomplete; stopped before smoke training or test evaluation. The current checkout has no local `data/` or `artifacts/`. The original Windows checkout at `Documents/dell D/Projects/Review Guard` contains the corpus, baseline and DistilBERT artifacts and the paused fold; its archive SHA-256 is `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`, matching the recorded digest. Its fold 1 contains a checkpoint, three-epoch history, validation predictions and calibration, but no test predictions or metrics. These files have not been independently verified in this environment and were not modified.

The recorded environment is Windows Python 3.12.10 with PyTorch 2.15.0+cpu, Transformers 5.24.1 and NumPy 2.5.5. Its virtual environment is Windows-only; the available Linux interpreters checked lack usable PyTorch, Transformers, scikit-learn and safetensors. System Python also lacks NumPy. No dependencies or data were installed or downloaded. `nvidia-smi` was unavailable; 217 GiB disk and approximately 7.6 GiB available RAM were reported. Hardware suitability for the full experiment remains unestablished.

`python -m unittest discover -s tests -v` ran 23 audit tests successfully but failed to import three baseline/DistilBERT test modules due to missing NumPy or PyTorch. `python scripts/verify_distilbert_artifacts.py --help` failed on missing NumPy; no verifier pass is claimed. The independent reviews found that reported metrics use argmax while the validation-selected threshold is only saved, and that the verifier does not adequately validate calibration values, prediction group metadata, complete split coverage, or all reporting artifacts. These findings remain unresolved and must be addressed and tested before resuming. The corpus licence uncertainty remains unresolved.

The training review also found that incomplete folds are archived and restarted rather than resumed from the saved optimizer/scheduler state, and verification does not bind predictions to a checkpoint hash. These issues remain unresolved; preserve the existing fold before any restart.

The requested gate prohibits fetching or installing missing dependencies without explicit approval. A compatible local environment and access to the preserved artifacts are needed to validate the paused fold, resolve and test the evaluation issues, run smoke training, and determine whether a full experiment is feasible. No Milestone 03 completion or matched model comparison is claimed.

**Installation follow-up:** The user approved installing dependencies. Created an ignored Linux Python 3.13 virtual environment and attempted `uv pip install --python .venv/bin/python 'torch==2.15.0' 'transformers==5.24.1' 'numpy==2.5.5' 'scikit-learn==1.9.1' 'safetensors==0.8.0'`. The attempt failed after three retries because DNS resolution for `pypi.org` was unavailable; no packages were installed. No local matching Linux wheels were found in the inspected cache. The experiment remains blocked pending access to compatible dependencies or an existing compatible environment.

**Linux portability:** Changed the fold training subprocess to use the active Python interpreter instead of the Windows-only `.venv/Scripts/python.exe` path. `python -m py_compile scripts/distilbert_experiment.py` and `git diff --check` passed; runtime training remains untested. An offline `uv pip install` also failed because PyTorch is not cached. The existing PowerShell launcher and historical Windows paths describe the old environment; the preserved artifacts still need validation in a working Linux environment.

**Read-only Linux recheck:** `sha256sum` matched the archive digest above, and `python -m zipfile -t` passed. A standard-library CSV/ZIP check passed for 1,600 source reviews and 16,000 manifest rows across ten folds. Each fold had 960 training, 320 validation and 320 test records, with no shared review IDs, hotels or exact-text hashes between partitions. Each track tested every corpus ID once. All 3,200 test IDs and labels matched the saved character SVM predictions, and the 320 paused fold 1 validation prediction IDs and labels matched the validation partition. This check did not validate checkpoint contents, logits or calibration.

The recheck exposed a second comparison defect. The saved baseline identifies the character model as `linear_svm_char`, while `compare_svm` filters for `linear_svm`. The pinned pretrained model and tokenizer files are present in the migrated checkout. The Linux virtual environment still lacks NumPy, PyTorch, Transformers, scikit-learn, tokenizers and safetensors, and `getent hosts pypi.org` returned no address. Re-running `.venv/bin/python -m unittest discover -s tests` passed 23 audit tests and failed three imports. `.venv/bin/python scripts/verify_distilbert_artifacts.py --help` also failed at the NumPy import. No training or inference ran and the migrated artifacts were unchanged.

**Dependency retry and SVM comparison fix:** The same `uv pip install` command failed again after three retries resolving `pypi.org`. The character SVM comparison now selects the stored `linear_svm_char` model ID, and its regression fixture covers matching and mismatched IDs. `.venv/bin/python -m py_compile scripts/distilbert_experiment.py tests/test_distilbert_experiment.py` and `git diff --check` passed. `.venv/bin/python -m unittest discover -s tests -p test_distilbert_experiment.py` stopped at the NumPy import. The regression test needs a compatible Linux environment to run.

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
## Milestone 07-A — free deployment preparation (2026-11-30)

**Status: selected-provider configurations prepared; deployment/release gate pending.** The user selected Vercel Hobby for frontend and Render Free for API preparation only. No provider accounts, credentials, deployments, uploads or integrations were used or activated. Full comparison, checked URLs/date, unknowns, inactive candidate instructions and detailed blockers are in [deployment preparation](docs/DEPLOYMENT.md).

- Hugging Face's current Spaces overview says CPU Basic compute costs $0/hour but Docker/Gradio Spaces require PRO for personal accounts or Team/Enterprise for organizations. This fails the no-paid-subscription eligibility constraint. Vercel Hobby is restricted to personal/non-commercial use. Render Free fits the measured local memory envelope but Render says Free services are not for production, so the selected pair remains an inactive evaluation candidate, not a production-compatible recommendation. Account eligibility is unverified.
- Inspected local bundle at 1,982,215 bytes; API dependency target at 18 MiB; frontend static assets at 584,429 bytes/11 files; frontend `.next` at 73,785,612 bytes and `.pnpm` install tree at 449,989,405 bytes. Initial model-in-image candidate was 430,570,315 bytes. The later code-only image is 422,632,197 bytes, with a 498-byte Docker build context and no model files in the image. These are local sizes, not provider upload limits. Original serving evidence is 170,260 KiB warm RSS (~166.3 MiB), 1,679.5 ms cold startup, and 12.922 ms warm maximum-input HTTP p95. Initial constrained candidate peaked at 135,798,784 bytes; code-only image with local model mount reached ready in 3.671 s and showed 126.7 MiB in `docker stats` after readiness. Timings are local, not hosted.
- Added inactive Docker and Render Blueprint examples, non-root one-worker startup, configurable port and health check, Node pin, secret-free `.env.example` and local model mount instructions. Docker image excludes `deployment/model/`; it can run with no model (sanitized 503/unready) or a read-only local bundle mount (ready and analysis 200). No upload or external model distribution occurred. The browser probes only GET `/health` after a user action, with exponential backoff and a 75-second bound; only `ready:true` permits one POST. It preserves input at timeout and never retries analysis automatically. Exact production CORS awaits a real domain.
- Existing serving integrity compares model bytes to a digest inside a replaceable manifest; an independent immutable-revision and SHA-256 record is required before external retrieval. The local-only container uses the existing ignored fitted bundle as a read-only bind mount. It remains private and outside the image.
- Frontend frozen-lockfile install passed with pnpm 12.23.0; TypeScript, ESLint, six API tests and production build passed using Node 22.23.1 with package engine 22.x. A simulated wake browser check returned two unready responses then ready, preserved input and made exactly one POST. A 390 px real local-container browser pass returned a result, made exactly one POST and had no horizontal overflow. Isolated Python 3.13.18 hash-locked install passed offline from cache. Full backend suite passed 56 tests; dataset audit passed with zero errors/warnings; serving, baseline and DistilBERT verifiers passed. First backend test attempt had five failures from a temporary import-time bundle-path edit; that edit was reverted and the full rerun passed.
- Docker default bridge networking could not resolve PyPI; a local-only `--network=host` build succeeded with pinned Python and the hash-locked 21-package serving environment. BuildKit export confirmed context contents. The initial model-in-image candidate used UID/GID 10001, stripped package test/data trees and bytecode, contained no PyTorch or Transformers, and measured 430,570,315 bytes. Under 512 MiB/1 CPU/read-only root/16 MiB tmpfs, its startup and readiness passed; cgroup peak was 135,798,784 bytes. Five native/container parity fixtures matched labels and margins exactly; two-second body deadline returned sanitized 408; a four-request burst returned two 200 and two expected busy 503 responses, and follow-up recovered. Corrupt model remained unavailable with sanitized 503. Hosted behavior remains unverified.
- M06 deferred checks carry forward: native WebKit exact app E2E, broader Python audit/CPU PyTorch advisory, packet capture, manual Orca announcements, manual Firefox zoom, continuous-load stability, plus documented limitations. Deferred means unverified. English hotel corpus only; external generalization unverified; decision margin is not fraud probability; dataset/model licensing unresolved and blocks public release.
- **Gate not passed:** account/provider eligibility and a production-compatible genuinely free option are not established; Render explicitly disclaims production use; hosted performance/logging/availability/quota behavior is unknown; no real production domain for exact CORS; no licensing clearance. No model-bearing image or model artifact has been transferred or published. Deployment/release requires separate approval and licensing review.

### Local-only Docker model mount follow-up (2026-11-30)

- Changed the Docker image to contain only runtime dependencies and application source. `.dockerignore` excludes `deployment/model/`; `.gitignore` excludes local model files and metadata except its README. The model is mounted read-only at runtime; no model binary is part of the image or build context.
- Rebuilt locally as `reviewguard-api:local-code-only`: image size 422,632,197 bytes, build context 498 bytes, UID/GID 10001. Image filesystem inspection found no model files. Under 512 MiB, one CPU, read-only root and 16 MiB tmpfs, an unmounted model returned sanitized 503 `model_unavailable`; the read-only local bundle mount returned readiness 200 and analysis 200. Restart-to-ready was 3.671 seconds; model-load log 2,345.336 ms; `docker stats` after readiness reported 126.7 MiB (no peak-RSS claim for this run).
- Five native/container fixtures (both labels, Unicode, 700-character and maximum 10,000-character inputs) had exact label parity and score deltas 0.0. The serving bundle verifier passed and the full backend suite passed 56 tests. Docker resources and containers were removed after checks; the image remains in the local Docker daemon. No provider or external distribution was involved.
- Added [local deployment guide](docs/LOCAL_DEPLOYMENT.md) and links from README and API docs. Render/Hugging Face candidates remain inactive and do not yet include an approved remote model retrieval/mount mechanism. Public model rights and release remain unresolved.

### M07-A close preparation gaps (2026-11-30)

- **Licensing inquiry status:** The user reports the permission/clarification email to the corpus researcher has been sent. No response or permission is recorded yet. Keep public model release, registry transfer, remote serving, and dataset redistribution blocked pending review of a written reply and any remaining rights-holder questions. A researcher reply is evidence of that person's position, not automatically a determination of rights in every review item.
- Rechecked current official Vercel documentation. Node 22.x is supported (Node 26.x is current default); the package-manager table now includes pnpm 12. Vercel's October 2026 build changelog references pnpm 12.3.4; Corepack can select `package.json#packageManager`. Kept Node `22.x`, local `.node-version` `22.23.1`, pnpm `12.23.0` and the existing lock unchanged. Frozen offline install passed with resolution skipped; current lock hash is `ac76f2398f04c3a64b4304bcb782f81c455e03364a8d8a3df13adf8c017d7265`. TypeScript, ESLint, eight API tests and the production build passed. Exact Corepack/provider build remains unverified because Corepack is unavailable locally.
- Increased bounded readiness wait from 75 to 120 seconds after a constrained startup sample near 61 seconds; kept per-probe timeout at five seconds, bounded backoff, and separate six-second inference timeout. UI now distinguishes waking from analyzing and allows cancel; cancellation preserves input and makes no analysis POST if still waking. Browser tests passed delayed readiness (two not-ready results then ready), cancel/no POST/manual retry, one POST after ready, input preservation and duplicate guard. The API unit suite tests readiness timeout bound; production browser E2E tests inference timeout.
- Repeated local model image run under 512 MiB, 0.1 CPU, read-only root and 16 MiB `/tmp`: ready in 57.168 s; cgroup peak 139,444,224 bytes (~133.0 MiB); warm RSS 127 MiB. Four native/HTTP fixtures including Unicode and a maximum-size input matched exact labels and margins (delta zero). Ten maximum-input requests returned 200; local median/p95/max 100.302/192.534/196.079 ms. These are local only, with ~63 seconds inside the current readiness bound in this single run, not hosted performance evidence.
- The exact model-bearing image is 430,551,989 bytes, `linux/amd64`, UID/GID 10001, and has only `pipeline.joblib` and `manifest.json` in its model directory. Pipeline SHA-256 matched `ee0557b5fa96eaa87af9b7524d2702669cbc10a70a67da0301ecf1ec6fdd6a28`; Python/scikit-learn/numpy/scipy/joblib/threadpoolctl/narwhals versions matched the manifest; PyTorch and Transformers were absent. Production browser suite passed 7/7 including two real API/image browser checks at 390 px and 1440 px. The image remains local; no registry push, export, upload or deployment occurred.
- Updated [deployment guide](docs/DEPLOYMENT.md) with the current Vercel source record, lifecycle behavior and a secure private, digest-pinned model-image transfer procedure for later authorized use. That procedure was not executed. Render Free is still explicitly non-production; account eligibility and hosted behavior are unverified; licensing remains unresolved. Deferred M06 checks remain unverified. Stop pending separate release and deployment approval.
