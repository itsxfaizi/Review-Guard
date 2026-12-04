# ReviewGuard Milestone 06 handoff

## Goal and status

Milestone 06 audited the local FastAPI service and production Next.js frontend for security, privacy, resilience, performance, accessibility and reproducibility. The implementation fixes and available verification are complete enough to continue local project work. Native WebKit verification, broader Python audit coverage, packet-level privacy capture and spoken Orca announcements remain documented follow-ups. The user chose to defer those checks for now. Dataset/model licensing review is also deferred for the planned open-source release; this is a recorded release follow-up, not a conclusion about rights or a legal determination.

Proceed only with the next milestone after explicit approval. The plan’s Milestone 07 is free deployment and release. Approval to plan or prepare does not imply approval to choose a provider, use credentials, or deploy. See [PLAN.md](../PLAN.md), [PROGRESS.md](../PROGRESS.md), and the [readiness audit](READINESS_AUDIT.md).

## Approach taken

- Captured the environment and pre-change checks before M06 changes. Inspected app source, API traffic, browser storage, logs, artifact configuration, production build and lockfiles. Preserved corpus and experiment artifacts.
- Reviewed API boundaries and resource controls: input/body caps, deadlines, bounded inference and request work, timeout accounting, rate limiter behavior, readiness and sanitized errors, CORS and response headers.
- Audited frontend and backend behavior with synthetic text. Checked that submitted text is not persisted or written to app logs and is not reflected in responses. The app sends review text only to the configured local API.
- Ran package audits, Gitleaks and targeted Bandit. Avoided dependency upgrades. Installed audit helpers only in ignored temporary paths.
- Exercised controlled overload, timeout, rate-limit recovery and paced request runs. Kept existing API limits because collected evidence did not support changing them.
- Ran production frontend tests with real model-loaded FastAPI, axe-core, Chromium and Firefox. Fixed a reproduced keyboard focus loss during loading, retained the existing synchronous duplicate-submission guard, and verified error/result announcements structurally. Manually checked the page with the in-app browser. Automated actual Chromium tab zoom at 200% and 400% passed keyboard and overflow checks.
- Attempted Playwright WebKit on Fedora. Its Ubuntu fallback lacked compatible host libraries. Also attempted native WebKitGTK/Epiphany WebDriver, but no usable browser automation session was established. No OS libraries or settings were changed.

## M06 files changed or added

The M06 implementation/evidence changes are present in the shared working tree. The checkout also contains earlier M03–M05 uncommitted work; do not treat the entire working tree as M06 or discard it.

| File | Purpose |
|---|---|
| [reviewguard/api.py](../reviewguard/api.py) | API hardening and response behavior. |
| [frontend/next.config.ts](../frontend/next.config.ts) | Frontend security headers and production config. |
| [frontend/app/page.tsx](../frontend/app/page.tsx) | Preserves submit focus during loading; error/result live-region behavior. |
| [frontend/tests/frontend.spec.ts](../frontend/tests/frontend.spec.ts) | Production browser, focus, privacy, layout and optional axe checks. |
| [scripts/smoke_api.py](../scripts/smoke_api.py) | Stepped-concurrency, recovery and paced HTTP evidence. |
| [tests/test_api.py](../tests/test_api.py) | API regression checks. |
| [docs/READINESS_AUDIT.md](READINESS_AUDIT.md) | Detailed methods, findings, measurements, residuals and exact host commands. |
| [PROGRESS.md](../PROGRESS.md) | Milestone evidence and current gate record. |

Temporary audit reports, browser downloads, isolated installs, screenshots and model/runtime outputs belong under ignored `artifacts/` paths. They are not source files and must remain out of Git.

## Verification evidence

- Backend test suite, frontend API tests, TypeScript, lint and production build passed in the recorded environment.
- Dataset audit, baseline artifact verifier, DistilBERT artifact verifier and serving bundle verifier passed.
- Model-loaded Uvicorn checks passed native sklearn/HTTP label parity and margin agreement within `1e-12`.
- pnpm audit reported zero advisories across 431 dependencies. pip-audit reported zero advisories across 50 packages but skipped the research-only CPU PyTorch wheel. Bandit reported 46 low, 3 medium and no high findings. Gitleaks found no leaks in scanned Git history or source snapshot.
- Chromium and Firefox each passed five production browser tests against the real API with axe-core. No critical or serious axe issues were observed in the tested states. Automated Chromium zoom checks at 200% and 400% passed. The in-app browser confirmed keyboard result and retained Analyze focus. Orca audio output was not checked by user choice.
- A 129.52-second paced loopback run returned 49 successful and 211 expected rate-limited requests, with RSS rising 120 KiB. Two rate-window recovery checks succeeded for all 60 subsequent analyses, with a 124 KiB RSS rise. These are bounded local samples, not production-capacity guarantees.
- WebKit browser assertions were not run. Firefox CLS was unavailable. Packet-level capture and longer-term stability remain unverified.

Full outputs, timing detail, qualifications and rerun commands are in [READINESS_AUDIT.md](READINESS_AUDIT.md). Do not upgrade any pending item to passed without new evidence.

## Product and release limits

- The model was evaluated on an English hotel-review corpus. Results do not establish generalization to Pakistani or international populations, product reviews, Urdu or Roman Urdu.
- A LinearSVC decision margin is not a fraud probability. The interface must not claim that a review is definitively fake.
- Dataset and model licensing is unresolved. The user intends to open-source the project and has chosen to defer this review. Document it prominently and revisit before public distribution or service release; this handoff makes no legal claim.
- No deployment, provider selection, credential handling or upload was performed as part of M06.

## Next step

Wait for explicit Milestone 07 approval. Before any provider selection or deployment, compare current free options against measured memory, storage, latency, sleep/availability, request and data-retention constraints. Keep deployment and release actions gated on their own explicit approval. No M07 work has started.
