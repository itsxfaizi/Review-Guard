# ADR-0003 Vercel demo hosting

- **Status:** Accepted for the free, noncommercial demo.
- **Date:** 2026-12-07

## Context

The owner approved publishing the SVM model under noncommercial terms and deploying a free demo. The initial Vercel frontend plus Render API plan stopped when Render setup required a payment card; the owner said to forget Render. The public model package is small enough to include with the API source.

## Decision

Host the Next.js frontend and FastAPI SVM API as separate Git-connected Vercel Hobby projects. The frontend uses a public build-time API origin; the API permits only the exact frontend origin through CORS. Package the public model with the API and load it through the existing verified serving path. Keep the original corpus out of the repository and deployments.

## Alternatives considered

Render Free was the earlier API candidate. The owner canceled its setup. A larger Qwen model was evaluated locally and did not replace the SVM for this demo.

## Consequences

The deployed API runs in ephemeral functions. Process-local rate limits are not a global quota across instances, and a successful smoke test does not establish uptime, capacity or performance under load. The frontend's readiness probe and bounded inference request remain in place. The model is publicly downloadable under separate noncommercial terms; those terms do not grant unrestricted commercial reuse. The project remains a nonproduction demo, with residual third-party-review rights uncertainty documented in the rights review.
