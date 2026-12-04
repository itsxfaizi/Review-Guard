# ReviewGuard model bundle

`pipeline.joblib` is the fitted character TF-IDF and Linear SVM model. `manifest.json` records its provenance, exact dependency versions and SHA-256. See [model terms](MODEL_TERMS.md) and the [model card](MODEL_CARD.md) before reuse. The original review corpus is not included.

The model is a Python joblib/pickle artifact. Loading an untrusted copy can execute code. Verify its SHA-256 against an independently trusted release record before loading it; the digest inside a replaceable manifest is not an authenticity guarantee. Use the dependency versions in the manifest.
