# Agent guide

ReviewGuard AI is a focused public utility for estimating whether a review resembles deceptive-review examples. It must never claim to prove a review is fake.

## Read first

- [Product scope and user journey](docs/PRODUCT_SPEC.md)
- [System boundaries and open decisions](docs/ARCHITECTURE.md)
- [Dataset and evaluation methodology](docs/ML_METHODOLOGY.md)
- [Quality gates](docs/QUALITY_GATES.md)
- [Milestone plan and approval gates](PLAN.md)
- [Evidence-based progress](PROGRESS.md)
- [Decision record index](docs/decisions/README.md)

## Working rules

- Inspect before changing; prefer small, reviewable changes and reuse verified work.
- Do not install dependencies, download datasets or model weights, access credentials, or deploy without explicit approval.
- Never invent test results, metrics, data provenance, or completed work. Record evidence in `PROGRESS.md`.
- Preserve the approved architecture and evaluation objectives. Record material changes as decision records.
- Work one milestone at a time. Stop at its gate; do not begin the next milestone without explicit approval.
- Keep user review text private; follow the privacy rules in the product and architecture documents.
