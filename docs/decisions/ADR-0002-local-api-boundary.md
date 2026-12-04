# ADR-0002 Local API boundary

- **Status** Serving decision approved for local use.
- **Date** 2026-11-30

## Context

A local FastAPI worker needs a bounded analysis contract for the approved character LinearSVC. The project requires in-memory handling of review text.

## Decision

Use the versioned JSON contract and streamed body bounds in the [API documentation](../API.md). Lifespan owns the predictor and its single inference slot. Keep the slot occupied until the job returns, including after an HTTP timeout. Make health report model readiness. Use process-local rate counters keyed by socket peer, with proxy headers disabled in the local command. Load the approved CPU scikit-learn pipeline from the trusted Git-ignored bundle. The final fit uses all 1,600 audited reviews with the baseline recipe. Verify the manifest, compatible runtime and pipeline SHA-256 before loading the joblib bytes. Return unavailable when loading fails. Expose the signed decision margin with the baseline class order and no probability.

## Consequences

The local fit does not provide independent evaluation. Joblib deserialization requires a trusted artifact and manifest. One worker provides one inference slot and one client rate table. Restarting clears limiter state. The recorded resource measurements inform the local defaults. See [serving evidence](../SERVING_EVIDENCE.md).
