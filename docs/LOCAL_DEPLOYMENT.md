# Local model-backed deployment

This runs the API in Docker on this machine. The image contains application code and runtime dependencies, **not** the fitted model. The model bundle stays in the ignored `deployment/model/pipeline.joblib` file and is mounted read-only at runtime. Nothing is uploaded or hosted.

The bundle was fitted on the Deceptive Opinion Spam Corpus v1.4, which the supplied archive identifies as CC BY-NC-SA 3.0. Rights for model distribution and public serving remain unresolved; this procedure keeps the bundle local and makes no legal conclusion.

## Prerequisites

- Docker Engine with BuildKit support.
- The reviewed bundle files `deployment/model/pipeline.joblib` and `deployment/model/manifest.json` in this local checkout. Git ignores this directory's local files other than its README; keep the whole directory private and do not upload the bundle.
- The exact runtime versions in the manifest: CPython 3.13.18, scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0, threadpoolctl 3.8.0, and narwhals 2.29.0. The image installs those through the hash-locked `requirements-serving.lock`.

The loader checks all listed versions and verifies the pipeline SHA-256 against the manifest before deserialization. Joblib files are executable serialization: only mount a bundle from a trusted local source. For independent authenticity, compare the pipeline and manifest digests with the approved local record in [serving evidence](SERVING_EVIDENCE.md); a digest stored only in a replaceable manifest is not an authenticity anchor.

## Verify bundle and build code-only image

Run from repository root:

```sh
PYTHONPATH="$PWD/artifacts/api-deps:$PWD" .venv/bin/python scripts/verify_serving_bundle.py
docker build --network=host -t reviewguard-api:local .
docker image inspect reviewguard-api:local --format '{{.Size}}'
```

`--network=host` was needed on this host because default Docker build networking could not resolve PyPI. Omit it where normal build networking works. The Docker ignore file excludes `deployment/model/`, dataset, research artifacts, caches, tests and frontend files from the build context. Inspect the local image before running it; the model binary must not appear in any layer.

## Run with the local bundle

The mount is read-only. Set `REVIEWGUARD_ORIGINS` only to the exact local frontend origin you use; omit it to disable browser CORS.

```sh
docker run --rm --name reviewguard-api-local \
  -p 127.0.0.1:7860:7860 \
  -e PORT=7860 \
  -e REVIEWGUARD_ORIGINS=http://localhost:3000 \
  -e REVIEWGUARD_BUNDLE=/opt/reviewguard/model \
  --mount "type=bind,src=$PWD/deployment/model,dst=/opt/reviewguard/model,readonly" \
  reviewguard-api:local
```

In another terminal, check readiness and submit a synthetic review:

```sh
curl -i http://127.0.0.1:7860/health
curl -i http://127.0.0.1:7860/api/v1/analyze \
  -H 'Content-Type: application/json' \
  --data-binary '{"text":"A synthetic local deployment check."}'
```

Stop with Ctrl-C. The container uses one Uvicorn worker, UID/GID 10001, no access log, and the existing app request limits. It does not persist submitted text.

If the model mount is absent or invalid, the container may start but `/health` returns sanitized 503 `model_unavailable`; it never reports ready or performs inference without a verified model. This is the intended code-only behavior.

## Optional local frontend

In `frontend/`, use the pinned Node and pnpm versions, install with the frozen lockfile, then set the local API URL and run the frontend:

```sh
cd frontend
corepack pnpm install --frozen-lockfile
NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN=http://localhost:7860 corepack pnpm dev
```

The frontend will allow the user to enter a review and will show the API as unavailable if the local container is stopped or not ready. Review text remains in the page until the user clears it or leaves the page. Do not use a public domain or expose the local port to the internet through this procedure.

## Troubleshooting

- **Health returns 503:** check container logs for the generic startup failure; verify bundle files, permissions (directory searchable and files readable by UID 10001), exact manifest versions, and the pipeline digest. API responses intentionally omit local paths and exception details.
- **Docker cannot read the mount:** ensure the host directory has execute/search permission and bundle files have read permission for other users; keep the directory non-writable by the container. Do not solve this by running the container as root.
- **Browser CORS error:** set `REVIEWGUARD_ORIGINS` to the frontend's exact scheme/host/port origin. Do not use `*`.
- **Port is occupied:** choose another loopback-only host port, e.g. `-p 127.0.0.1:8786:7860`; the container still listens on `PORT=7860`.

This workflow is local-only. The inactive Render example does not mount the local model, so it is intentionally not a working hosted deployment. Any hosted model retrieval or transfer needs separate provider selection, rights review, and deployment/release approval.
