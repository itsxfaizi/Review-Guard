# ADR-0001: Minimal frontend/backend separation

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

ReviewGuard AI needs a public text-entry interface and server-side ML inference. The approved project constraints call for a minimal architecture without a database, authentication, paid LLM API, or unnecessary services.

## Decision

Use Next.js with TypeScript and Tailwind CSS for the public interface. Use Python and FastAPI for request validation and inference. Run the model on the backend and have the browser call the API through a documented contract. Use PyTorch/Hugging Face Transformers for the approved DistilBERT stage and scikit-learn for traditional baselines.

Do not select a hosting provider or deployment topology until model resource requirements and free-tier limits have been evaluated.

## Consequences

- Frontend and inference responsibilities have a clear boundary.
- The API contract must be specified before integration.
- Hosting, API routing, CORS/proxy, model artifact handling, and resource choices remain open for evidence-based decisions at later milestones.
- The decision does not authorize implementation beyond the currently approved milestone.
