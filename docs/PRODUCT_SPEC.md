# Product specification

## Purpose

ReviewGuard AI is a free, public-facing utility that analyzes user-submitted review text for patterns associated with deceptive reviews. It is a focused tool, not a chatbot, analytics dashboard, or review-scraping platform.

The output is a model estimate, not a factual determination. The product must never claim it can definitively prove that a review is fake, identify the author, or establish intent.

## Goals

- Let a user submit review text and receive a clear, qualified model result.
- Explain that model performance depends on its training/evaluation data and may not generalize across domains.
- Keep the experience focused, accessible, and free to use.
- Minimize collection and retention of submitted text.

## Non-goals

- Chat, accounts, authentication, user profiles, or a database.
- Review scraping, reviewer tracking, business rankings, or analytics dashboards.
- Paid LLM APIs or infrastructure without a demonstrated need and explicit decision.
- Definitive fraud judgments, author identification, or guarantees about e-commerce performance based on hotel-review experiments.

## Intended user journey

1. A user opens the public tool and sees its purpose and limitations.
2. The user enters review text and submits it.
3. The interface validates input and sends it to the documented backend API.
4. The user sees the model estimate, a plain-language explanation of uncertainty, and an error/retry path if analysis fails.

Whether to expose a probability, label, or additional explanation remains unresolved; see [open decisions](ARCHITECTURE.md#unresolved-decisions).

## Data handling and privacy

Review text is user-provided content and should be treated as sensitive. The intended design avoids persistence. The backend processes text for inference and must not log raw text. Document any operational metadata collected and its retention before implementation. Hosting-specific retention behavior must be evaluated before release.

## Success and acceptance

The user can complete the short submit-and-view flow, understand that the result is uncertain, and see no claim of definitive proof. Research metrics and model limitations must be reported separately from product language. Product acceptance gates are in [QUALITY_GATES.md](QUALITY_GATES.md).
