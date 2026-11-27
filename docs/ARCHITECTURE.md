# Architecture

## Approved system boundary

The intended minimal system has two application components:

- **Next.js / TypeScript / Tailwind CSS:** public-facing interface, input experience, result presentation, and API client.
- **Python / FastAPI:** request validation, inference endpoint, and backend model loading/inference.

The browser communicates with FastAPI using a documented request/response contract. The model runs on the backend and is not shipped to the browser. Model research uses PyTorch, Hugging Face Transformers, and scikit-learn as appropriate to the approved methodology.

Do not add a database, authentication, queues, scraping, paid LLM API, or additional infrastructure without a demonstrated need and a recorded decision. Hosting provider and deployment topology remain open until model resource needs and free-tier limits are measured.

## Responsibilities and data flow

1. The interface accepts review text and handles user-visible validation and states.
2. The API validates request shape and limits, runs inference, and returns a documented estimate.
3. The interface presents the estimate with uncertainty and limitations.

Review text should be processed in memory and not persisted. API logs and errors must not include raw review text. Define request size, empty-input, timeout, and error behavior before implementing the service. The exact schema and limits are unresolved.

## Privacy and security principles

- Minimize collection; no account or database is planned.
- Do not log raw submitted text or place it in analytics/error payloads.
- Keep credentials and local environment values out of source control.
- Validate input and bound resource use at the API boundary.
- Evaluate provider logs, retention, and free-tier limits before deployment.

## Unresolved decisions

These are intentionally open; resolve them with evidence at the relevant milestone and record material choices as ADRs.

- API request/response schema, maximum text length, error format, and timeout.
- Whether results show a class label, calibrated probability, or both; explanation wording and uncertainty presentation.
- Model artifact format, versioning, loading strategy, and storage location.
- Frontend-to-API routing, origins, and CORS/proxy arrangement.
- Whether any operational metadata is necessary and its retention period.
- Independent product-review dataset provenance, permissions, and suitability.
- Deployment provider and topology after resource and free-tier evaluation.

## Decision record

See [ADR-0001: Minimal frontend/backend separation](decisions/ADR-0001-minimal-frontend-backend.md) and the [decision index](decisions/README.md).
