# ReviewGuard

ReviewGuard is a free, noncommercial demonstration that estimates whether a review resembles examples labeled truthful or deceptive. It does not establish fraud or intent. The model was trained on historical English Chicago-hotel reviews; performance on product reviews, other languages and current review platforms is unverified.

Source code is available under the [MIT License](LICENSE). The [trained model](deployment/model/README.md) has separate [noncommercial CC BY-NC-SA 3.0 terms](deployment/model/MODEL_TERMS.md). The original review corpus is not included. Public model weights are not unrestricted open-source weights.

The model uses the [Deceptive Opinion Spam Corpus v1.4](https://myleott.com/op_spam_v1.4.zip) ([CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)). Please cite Myle Ott, Yejin Choi, Claire Cardie and Jeffrey T. Hancock, [“Finding Deceptive Opinion Spam by Any Stretch of the Imagination”](https://aclanthology.org/P11-1032/) (ACL 2011), and Myle Ott, Claire Cardie and Jeffrey T. Hancock, [“Negative Deceptive Opinion Spam”](https://aclanthology.org/N13-1053/) (NAACL 2013). The corpus authors and source review platforms do not endorse ReviewGuard.

See the [local API contract and run instructions](docs/API.md) and [milestone progress](PROGRESS.md).

See the [local frontend setup and verification](docs/FRONTEND.md).

For a model-backed Docker run that keeps the trained bundle local and outside the image, follow the [local deployment guide](docs/LOCAL_DEPLOYMENT.md).

The [corpus rights and attribution review](docs/RIGHTS_REVIEW.md) records Dr. Ott's reply, source credits, and the remaining third-party-review uncertainty for release planning.

## Deployment preparation status

The user selected Vercel Hobby for the frontend and Render Free for the FastAPI backend as configuration candidates only. No provider account, integration, upload, or deployment was activated. Dr. Ott replied positively to the specified free, noncommercial model uses; remaining rights and attribution review is recorded in [progress](PROGRESS.md). Render Free is documented for non-production use; account eligibility and hosted behavior remain unverified. Local constrained checks and production browser/API tests passed. Readiness wait is bounded to 120 seconds, inference to six seconds, with manual cancellation/retry and preserved input. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for evidence, current official sources and release blockers.
