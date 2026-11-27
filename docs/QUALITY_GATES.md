# Quality gates

Each milestone has its own acceptance criteria, verification, evidence, and stopping condition in [PLAN.md](../PLAN.md). Passing a gate does not authorize the next milestone; explicit user approval is required before work begins there.

## Repository and documentation

- Keep documentation paths and internal links valid.
- Record completed work and evidence in `PROGRESS.md`; never report an unrun check as passing.
- Keep local data, model artifacts, environment files, credentials, and build output out of version control.

## Data and ML

- Verify corpus provenance, integrity, permitted use, labels, and split details before modeling.
- Keep original benchmark, hotel-group-held-out, and independent product-review results distinct.
- Prevent leakage: fit learned preprocessing and tune only using training data.
- Establish and report traditional baselines before DistilBERT; compare on matched splits/objectives.
- Record commands, configs, versions, seeds, metrics, class counts, and limitations. Never invent results.
- Treat proposed metrics as research targets, never as guaranteed product performance.

## API, product, and privacy

- Validate and bound user input; document success and error contracts.
- Do not persist or log raw review text. Review all logging and error paths for accidental disclosure.
- Show uncertainty and relevant limitations. Never claim definitive proof that a review is fake.
- Check accessible input, submission, loading, result, and error states.

## Security and release

- Do not commit secrets or credentials. Review dependency/configuration changes and exposed endpoints.
- Before deployment, assess actual model resource requirements, provider limits, data handling/retention, and rollback.
- Deploy only after Milestone 07 prerequisites and explicit deployment approval are met.

## Commands

No project commands are established yet: the repository had no application code or manifests at foundation setup. Add concrete commands with the relevant milestone and verify them in the environment where they will run. Do not claim checks pass solely because they are documented.
