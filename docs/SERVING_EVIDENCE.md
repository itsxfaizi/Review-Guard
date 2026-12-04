# Milestone 04 serving evidence

## Serving gate

Milestone 04 explicitly approved CPU scikit-learn character TF-IDF + LinearSVC, a final fit on all 1,600 audited reviews, and a trusted local Git-ignored bundle. The export reused the baseline estimator and checked it against the saved recipe and library versions before fitting. The final fit retained all audited records, with no tuning. The fold results below remain the evaluation evidence.

| Serving field | Resolution |
|---|---|
| Bundle | `artifacts/serving/linear-svm-char-v1/`, 1,982,215 bytes including manifest and model card |
| Pipeline SHA-256 | `ee0557b5fa96eaa87af9b7524d2702669cbc10a70a67da0301ecf1ec6fdd6a28` |
| Manifest SHA-256 | `692dff3ab7c265c919e2681ce882e5b4d0e3fa5fc410744a6c61a9ec91a00cee` |
| Model card SHA-256 | `816e3451ff0f63cbe374de560cfcc6785cdc4daeb5b0febfbf001bddcae15136` |
| Fitted preprocessing | Lowercase character 3–5-gram TF-IDF, smoothed IDF, sublinear TF and L2 normalization, 146,409 fitted features |
| Class order and score | `[0, 1]` maps to truthful, deceptive. Signed finite LinearSVC decision margin. Strictly positive selects deceptive, zero or negative selects truthful. |
| Model dependencies | CPython 3.13.18, scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0, threadpoolctl 3.8.0 and narwhals 2.29.0 |
| Calibration | None for this bundle. The API omits probability. |
| Provenance | Fit on 2026-11-30 UTC, seed 1729, 800 reviews per label. The manifest records full parameters and the baseline configuration and source digests. |

The worker verifies compatibility and SHA-256 before deserializing the checked bytes. Joblib uses pickle and can execute code. A digest in a replaceable manifest authenticates nothing on its own. Use a trusted local directory and manifest. See the [model card](MODEL_CARD.md) and [serving decision](decisions/ADR-0002-local-api-boundary.md).

## Research evidence

Verified source archive SHA-256 `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`. The DistilBERT split manifest SHA-256 `eacf33afa791abca197a5757e9d7550cf89337eecdfe9d5f1d07cb0530dcd310` and baseline predictions SHA-256 `0566efc9d3fcd4e4da14065dd36be12009799d0b90fe640f526faa0fc7e9e5f5` match the locked protocol. The baseline verifier independently reproduced 80 metric rows from 25,600 predictions. The DistilBERT verifier checked 16,000 partition rows across ten folds and, fold by fold, verified test metrics, checkpoint hashes, validation calibration and threshold rules for 3,200 held-out predictions. All 3,200 character SVM test IDs and labels matched the DistilBERT fold results. The two tracks cover the same 1,600 English hotel reviews with different splits.

| Track | DistilBERT F1 mean ± sample SD | Character Linear SVM F1 mean ± sample SD |
|---|---:|---:|
| Original benchmark | 0.8527 ± 0.0319 | 0.8934 ± 0.0130 |
| Hotel-group held-out | 0.8731 ± 0.0194 | 0.8929 ± 0.0193 |

The baseline used lowercase character 3–5-gram TF-IDF with fitted fold-specific vocabulary and IDF, sublinear term frequency and L2 normalization, followed by `LinearSVC(C=1,max_iter=10000)`. The research target order was `[0,1]` for truthful and deceptive. The native binary prediction rule is positive margin selects the second class, with zero assigned to the first class. All 3,200 saved character SVM labels agreed with that rule. The SVM margins were not evaluated as calibrated probabilities.

DistilBERT used the offline pinned base revision `12040accade4e8a0f71eabdb258fecc2e7e948be` with the saved uncased tokenizer and a 256-token experiment limit. As a checkpoint example, original benchmark fold 1 used `artifacts/experiments/distilbert/runs/original_benchmark/fold1/best/model.safetensors` with verified SHA-256 `2a504f8fc5b43a99e61b8b41b7c113f48c24fc9375b7fa2ad3ce55131b43dfa3`. Its training class order was truthful then deceptive. Each fold predicted deceptive when the validation-temperature-scaled deceptive score reached its validation-selected threshold. For fold 1, the saved temperature was 1.0810027 and the threshold was 0.6347328. These settings apply to their respective research folds. See [ML methodology](ML_METHODOLOGY.md).

### Held-out calibration read-back

For each track, pooled the 1,600 saved test rows after independent fold verification. Brier is mean squared error against deceptive label 1. The reliability summary is expected calibration error (ECE), an average of absolute differences between mean predicted score and observed deceptive frequency, weighted by sample count in ten equal-width bins over [0,1], with 1 assigned to the last bin.

| Track | Raw Brier | Calibrated Brier | Raw ECE | Calibrated ECE |
|---|---:|---:|---:|---:|
| Original benchmark | 0.106221 | 0.105557 | 0.033960 | 0.029962 |
| Hotel-group held-out | 0.098449 | 0.098008 | 0.034491 | 0.036807 |

Brier improved slightly on both tracks and ECE worsened on the hotel-group track. These are held-out estimates across ten separate checkpoints and their individual calibrators. Corpus collection confounds and licence questions remain as documented in the [data audit](DATA_AUDIT.md).

## Environment and checks

Local Linux 7.3.6-300.fc45.x86_64 on an Intel Core i5-1245U, using CPython 3.13.18 in `.venv`. Installed for evaluation checks were NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1, joblib 1.6.0, PyTorch 2.15.0+cpu, Transformers 5.24.1, safetensors 0.8.0, Pydantic 2.14.4 and pydantic-core 2.50.5. The baseline experiment was recorded on Windows CPython 3.12.10 with scikit-learn 1.9.1 and NumPy 2.5.5.

```sh
sha256sum data/raw/op_spam_v1.4.zip \
  artifacts/experiments/distilbert/splits/split_manifest.csv \
  artifacts/experiments/baselines/predictions.csv
.venv/bin/python scripts/verify_baseline_artifacts.py
.venv/bin/python scripts/verify_distilbert_artifacts.py
find artifacts/experiments/distilbert/runs -name calibration.json | sort |
while read -r calibration; do
  dir=${calibration%/*}
  .venv/bin/python scripts/verify_distilbert_artifacts.py \
    --track "$(basename "$(dirname "$dir")")" --fold "$(basename "$dir")" \
    --predictions "$dir/predictions.csv" --metrics "$dir/fold_metrics.csv" \
    --calibration "$calibration" || exit 1
done
# Run the approved fit only when the output bundle does not already exist.
PYTHONPATH="$PWD" .venv/bin/python scripts/fit_serving_bundle.py
PYTHONPATH="$PWD" .venv/bin/python scripts/verify_serving_bundle.py
PYTHONPATH="$PWD/artifacts/api-deps" .venv/bin/python -m unittest discover -s tests
PYTHONPATH="$PWD/artifacts/api-deps" .venv/bin/python scripts/smoke_api.py --model-loaded
```

The API packages were installed under the ignored `artifacts/api-deps` target. The recorded versions are FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.55.0, HTTPX 0.28.1, HTTP Core 1.0.9, h11 0.16.0, AnyIO 4.16.0, Pydantic 2.14.4, pydantic-core 2.50.5, annotated-doc 0.0.7, annotated-types 0.8.0, certifi 2026.11.20, Click 8.5.1, idna 3.20, opentelemetry-api 1.45.2, typing-extensions 4.16.0 and typing-inspection 0.4.5.

The earlier API-only run passed all 53 unittest cases in 15.917 seconds, including six lifespan-aware HTTP cases. The tests compared OpenAPI status codes, headers and response schemas with in-process requests and exercised the privacy fixtures. In this shell the sandbox rejects socket writes, including asyncio's cross-thread socketpair wakeup, so the run used a temporary 25 ms polling selector for the test event loops. The service and test files contain no polling override. A standard run on the host uses the discovery command above.

The host-side Uvicorn loopback smoke passed readiness, OpenAPI, JSON errors, the chunked byte cap and privacy checks. The smoke checked that the synthetic marker was absent from response bodies and worker logs and that the worker's temporary directory remained empty. It measured 385.4 ms from process launch to the first readiness response and 48,348 KiB of warm process RSS.

| Decoded text length | Warm HTTP median | Warm HTTP maximum |
|---:|---:|---:|
| 100 code points | 0.915 ms | 2.250 ms |
| 10,000 code points | 0.855 ms | 0.967 ms |

Each row summarizes ten HTTP requests on the unavailable API path. This includes loopback HTTP and request validation. The observed times support keeping the 10,000 code point limit for the local API. Model inference latency, startup and RSS still require profiling with the approved bundle.

The existing local bounds are retained. The 10,000 code point limit exceeds the audit's longest review (4,159 characters), while 64,000 bytes accommodates 10,000 literal four-byte UTF-8 characters plus minimal JSON framing. A single inference slot bounds per-worker CPU work. Eight body readers limit simultaneous application body buffers to about 500 KiB before JSON parsing. The two 2-second deadlines keep slow bodies and HTTP inference waits bounded. The model-loaded Uvicorn smoke measures the complete request path and process RSS.


### Approved model measurements

The full 55-test suite passed in 20.693 seconds with the same sandbox polling selector. The five native-to-HTTP fixtures cover positive and negative margins, Unicode and maximum input. Labels agree exactly and margins use absolute tolerance 1e-12 with zero relative tolerance. The bundle verifier and baseline, DistilBERT manifest and ten fold-scoped verifiers passed.

Intel Core i5-1245U, 12 logical CPUs, Linux and dependency versions as above. The verifier timed native loading after Python and scikit-learn imports, including the digest and fitted checks. This native load took 335.828 ms. It then measured 100 calls to `Pipeline.decision_function` per input size with `perf_counter`, after one warm-up per size. Inputs repeat a synthetic hotel-style review with multibyte text. The p95 uses linear interpolation.

| Decoded length | Native median | Native p95 | Native max |
|---:|---:|---:|---:|
| 100 code points | 0.816 ms | 0.899 ms | 1.392 ms |
| 10,000 code points | 8.469 ms | 8.982 ms | 9.232 ms |

### Model-loaded Uvicorn smoke

The host loopback smoke passed native label and margin parity, readiness, OpenAPI, JSON errors, the chunked byte cap and privacy. The synthetic marker stayed out of responses and worker logs, and the worker's temporary directory remained empty. Uvicorn logged one model load in 1,287.966 ms, including first imports and bundle validation. From process launch to the first ready response, startup took 1,679.5 ms. Warm RSS was 170,260 KiB.

The script measured 12 HTTP requests per input size from a fresh loopback connection, timing the request through response parsing. Synthetic inputs included multibyte text. The p95 uses linear interpolation.

| Decoded length | HTTP median | HTTP p95 | HTTP max |
|---:|---:|---:|---:|
| 100 code points | 2.980 ms | 6.915 ms | 11.227 ms |
| 10,000 code points | 9.994 ms | 12.922 ms | 15.436 ms |

Four concurrent 10,000-code-point requests took 27.560 ms in total. Two returned 200 and two received sanitized `503 inference_busy`. Successful requests matched native predictions.

Compared with the earlier API-only run, cold startup rose from 385.4 to 1,679.5 ms and warm RSS rose from 48,348 to 170,260 KiB. Median HTTP latency rose from 0.915 to 2.980 ms at 100 code points and from 0.855 to 9.994 ms at 10,000. The API-only run measured ten requests per input size against the unavailable path. These small samples describe local behavior. The observed maximum-size latency and the expected busy responses support retaining the existing text cap, two-second inference deadline and single inference slot.

The Milestone 04 serving gate passed. Milestone 05 requires explicit approval.
