# ReviewGuard

ReviewGuard is a free, noncommercial demonstration that estimates whether a review resembles examples labeled truthful or deceptive. It does not establish fraud or intent. The model was trained on historical English Chicago-hotel reviews; performance on product reviews, other languages and current review platforms is unverified.

Source code is available under the [MIT License](LICENSE). The [trained model](deployment/model/README.md) has separate [noncommercial CC BY-NC-SA 3.0 terms](deployment/model/MODEL_TERMS.md). The original review corpus is not included. Public model weights are not unrestricted open-source weights.

The model uses the [Deceptive Opinion Spam Corpus v1.4](https://myleott.com/op_spam_v1.4.zip) ([CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)). Please cite Myle Ott, Yejin Choi, Claire Cardie and Jeffrey T. Hancock, [“Finding Deceptive Opinion Spam by Any Stretch of the Imagination”](https://aclanthology.org/P11-1032/) (ACL 2011), and Myle Ott, Claire Cardie and Jeffrey T. Hancock, [“Negative Deceptive Opinion Spam”](https://aclanthology.org/N13-1053/) (NAACL 2013). The corpus authors and source review platforms do not endorse ReviewGuard.

See the [local API contract and run instructions](docs/API.md) and [milestone progress](PROGRESS.md).

See the [local frontend setup and verification](docs/FRONTEND.md).

For a model-backed Docker run that keeps the trained bundle local and outside the image, follow the [local deployment guide](docs/LOCAL_DEPLOYMENT.md).

The [corpus rights and attribution review](docs/RIGHTS_REVIEW.md) records Dr. Ott's reply, source credits, and the remaining third-party-review uncertainty for release planning.

## Live noncommercial demo

The [review page](https://review-guard-frontend.vercel.app) and [SVM API](https://review-guard-api.vercel.app/health) run on Vercel Hobby as a free, noncommercial demo. The [public repository](https://github.com/itsxfaizi/Review-Guard) includes the model under separate noncommercial terms. Render was dropped; no Render service was created. The live page completed a sample analysis on 2026-12-07. See [deployment evidence](docs/DEPLOYMENT.md) and [progress](PROGRESS.md) for the release record and limits.
