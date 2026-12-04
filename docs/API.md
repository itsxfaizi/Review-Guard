# Local inference API

The local entry point, `reviewguard.api:app`, loads the approved CPU character TF-IDF and LinearSVC once per worker. It defaults to the repository's ignored `artifacts/serving/linear-svm-char-v1/` directory. Set `REVIEWGUARD_BUNDLE` only to an explicitly trusted local bundle directory. See [serving evidence](SERVING_EVIDENCE.md) and the [model card](MODEL_CARD.md).

For a Docker setup that keeps the model out of the image and mounts it read-only from this machine, follow the [local deployment guide](LOCAL_DEPLOYMENT.md).

## Run locally

Python 3.13 was used for the checks. The intended API packages are pinned in [requirements-api.txt](../requirements-api.txt). With dependency installation approved, use a separate package target to keep the existing evaluation environment intact. Prepend the target on the API commands.

```sh
uv pip install --python .venv/bin/python --target artifacts/api-deps -r requirements-api.txt
PYTHONPATH="$PWD/artifacts/api-deps" REVIEWGUARD_ORIGINS=http://localhost:3000 .venv/bin/python -m uvicorn reviewguard.api:app \
  --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers --no-access-log
```

Leave `REVIEWGUARD_ORIGINS` unset to disable cross-origin browser access. The setting accepts comma-separated, explicit HTTP(S) origins with optional ports. Allowed origins receive CORS headers for GET and POST without credentials. Denied origins receive no allow-origin header and their preflights are rejected. Direct HTTP clients can still reach the service. CORS preflights use the standard middleware response and sit outside the analysis JSON contract.

## POST /api/v1/analyze

Send UTF-8 JSON with `Content-Type: application/json` and exactly one field, `text`. The media type is case-insensitive and must have no parameters. The value must be a string containing a non-whitespace character and at most 10,000 Unicode code points. Spaces, combining marks and line breaks count toward the limit. Input is passed unmodified to the selected predictor.

The complete request body may contain up to 64,000 bytes after HTTP transfer framing, including JSON syntax, whitespace and escapes. The check applies while streaming with or without Content-Length. Escaping supplementary characters can make otherwise valid text exceed the byte cap. Each worker reads up to eight bodies concurrently, with a 2-second deadline per body. After validation and admission, inference has a separate 2-second HTTP deadline and runs off the event loop. Limits apply per process.

A ready worker can run one inference at a time and rejects additional inference while at that limit. It keeps the slot until the underlying job exits even after the HTTP deadline. There is no inference queue, and shutdown waits for running inference. See [resource evidence](SERVING_EVIDENCE.md#environment-and-checks) for the status of measurements.

A successful response returns the predicted training label (`truthful` or `deceptive`), a finite native model score, a limitation statement and deterministic measurements. The score is the signed, unbounded LinearSVC decision margin. Positive margins select deceptive, and zero or negative margins select truthful. The margin does not quantify fraud probability. The probability field is omitted. The statement describes model uncertainty and the English hotel-review evaluation corpus.

| Measurement | Rule and unit |
|---|---|
| `characters` | Unicode code point count, including whitespace and combining marks |
| `whitespace_delimited_tokens` | Count of nonempty runs separated by Python Unicode whitespace. Punctuation can form a run. |
| `exclamation_marks` | Count of ASCII `!` characters |

The measurements describe the submitted text. They do not explain the model prediction. No LLM is used.

## GET /health

Readiness is HTTP 200 with `{"ready":true}` after loading a predictor during lifespan. In the unavailable state, readiness and valid analysis requests return HTTP 503. A ready worker may still be temporarily busy.

## Errors and limits

Interactive documentation pages are disabled. The API schema remains available at `/openapi.json`. API responses use `X-Content-Type-Options: nosniff`. Analysis and readiness responses use `Cache-Control: no-store`. Route errors are JSON objects with `code` and a fixed human-readable `message`. They never include validation input, exception messages or local paths.

| HTTP status | Code | Condition |
|---|---|---|
| 400 | `invalid_request` | Malformed JSON or bad shape, type, length, or whitespace-only text |
| 408 | `body_timeout` | Body read deadline elapsed |
| 413 | `body_too_large` | Byte cap exceeded |
| 415 | `unsupported_media_type` | Missing or unsupported Content-Type |
| 429 | `rate_limited` | Client quota or client table capacity reached |
| 503 | `body_busy` | All body readers occupied |
| 503 | `model_unavailable` | Model unavailable or inference failed |
| 503 | `inference_busy` | Model inference slot occupied |
| 504 | `inference_timeout` | HTTP inference deadline elapsed |

The limiter allows 30 analysis requests per socket peer IP in a 60-second window starting with that client's first attempt. Invalid requests and unavailable responses count. The peer IP comes from the ASGI connection scope with Uvicorn proxy-header processing disabled in the run command. Clients sharing an IP share a quota. A missing identity uses a shared bucket. The table holds at most 1,024 live client windows. At capacity, new clients wait for the earliest window to expire. HTTP 429 includes `Retry-After` in whole seconds rounded up. Counters live in memory per worker, expire or clear on restart, and are not shared across workers. A reverse proxy would share its peer quota across forwarded clients with this configuration. The loopback service uses no access logging or request persistence.

## Examples

```sh
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/api/v1/analyze \
  -H 'Content-Type: application/json' --data-binary '{"text":"The room was quiet!"}'
curl -i http://127.0.0.1:8000/api/v1/analyze \
  -H 'Content-Type: application/json' --data-binary '{"text":"  "}'
curl -s http://127.0.0.1:8000/openapi.json
```

Expected readiness, unavailable, and invalid-input responses

```text
200  {"ready":true}
503  {"code":"model_unavailable","message":"Analysis is currently unavailable."}
400  {"code":"invalid_request","message":"Provide a valid JSON object with one non-blank text field."}
```

Example 200 analysis for `The room was quiet!`

```json
{
  "label": "truthful",
  "score": -0.7549886659584468,
  "measurements": {"characters": 19, "whitespace_delimited_tokens": 4, "exclamation_marks": 1},
  "limitation": "Model estimate based on evaluation on an English hotel-review corpus. Interpret it with uncertainty."
}
```
