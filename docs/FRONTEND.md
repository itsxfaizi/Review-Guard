# ReviewGuard frontend

The Next.js app is in `frontend/`. The [live demo](https://review-guard-frontend.vercel.app) sends review text directly from the browser to the [Vercel FastAPI service](https://review-guard-api.vercel.app/health), using the [Milestone 04 contract](API.md). Review text stays in page memory until cleared or the page is left. There is no application storage, analytics, or client-side review logging. The browser submits only `{"text":"…"}` to the configured API with credentials omitted.

## Run locally

From the repository root, start the model-loaded API in one terminal.

```sh
cd ~/Documents/ReviewGuard/Review-Guard
PYTHONPATH="$PWD/artifacts/api-deps" REVIEWGUARD_ORIGINS=http://localhost:3000 \
  .venv/bin/python -m uvicorn reviewguard.api:app \
  --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers --no-access-log
```

In another terminal, use Node 22 and pnpm 12.23.0. On this workstation, pnpm is installed through mise but may be missing from zsh's PATH. Add the existing binary directory to the current terminal.

```sh
export PATH="$HOME/.local/share/mise/installs/pnpm/12.23.0:$PATH"
pnpm with current --version
```

`with current` uses the installed executable directly.

```sh
cd ~/Documents/ReviewGuard/Review-Guard/frontend
pnpm with current install
NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN=http://127.0.0.1:8000 \
  pnpm with current dev --hostname localhost --port 3000
```

Open `http://localhost:3000`. The frontend expects `NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN` to be an HTTP(S) origin, with no path prefix or credentials. Set it when starting development or building production output. Next.js embeds it in the client build. Use `localhost` for the frontend in this setup so the browser origin matches the API's allowlist.

## Behavior

The counter counts Unicode code points. Validation checks non-whitespace input, the 10,000-code-point limit and the 64,000-byte UTF-8 JSON limit. After a user submits, the frontend polls only `GET /health` with bounded exponential backoff (500 ms to five seconds), a five-second per-probe timeout and a 120-second total bound. It proceeds only when the API reports `ready: true`; an explicit model-unavailable response ends polling early. It then sends one analysis POST with a six-second deadline. If readiness or analysis fails, the page preserves text and the user can retry; duplicate requests are blocked while analysis runs. There is no background polling or automatic analysis retry. Refresh or Clear resets the form.

The result presents the predicted training label as resemblance to labeled examples. The signed margin is available in the Model score disclosure. Text measurements are validated against the API schema. The result does not use them as explanations. Evaluation covered an English hotel-review corpus. Other domains, markets and languages remain unverified. The live page includes the source credits specified in the [rights review](RIGHTS_REVIEW.md).

## Verify on the host

Free ports 3000 and 8001. With `REVIEWGUARD_E2E_REAL=1`, Playwright starts a fresh Uvicorn worker on port 8001 with the approved bundle, waits for readiness, and serves the production build on port 3000. The manual development API on port 8000 can stay running.

```sh
cd ~/Documents/ReviewGuard/Review-Guard/frontend
pnpm with current install
pnpm with current exec playwright install chromium
export NEXT_TELEMETRY_DISABLED=1
export NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN=http://127.0.0.1:8001
pnpm with current typecheck
pnpm with current lint
pnpm with current test
pnpm with current build
REVIEWGUARD_E2E_REAL=1 pnpm with current test:browser
find test-results -name 'reviewguard-*.png' -print
```

The browser suite covers keyboard and focus, validation, loading and duplicate prevention, both labels, timeout, network failure, rate limit, busy and unavailable behavior, retry, clear, and privacy. The real-API cases capture full-page idle and result-panel screenshots at 390 px and 1,440 px, assert layout and page overflow, and check that a unique synthetic marker appears only in the API request body and is absent from browser storage and the console.

The host installed the frontend dependencies with pnpm 12.23.0 and generated `frontend/pnpm-lock.yaml`. It also installed Playwright Chromium. After correcting Fetch mock types and a PostCSS lint warning, TypeScript, ESLint with zero warnings, and all six API client tests passed. All five production browser tests passed, including bounded wake/recovery behavior against the local API container.

The host production build passed. The first browser run failed because three tests matched Next.js's route announcer and two hit an unavailable API on port 8000. The alert checks are now scoped to the review form. The real-API tests launch a dedicated model-loaded worker. The corrected production build passed and all five Chromium tests passed in 11.7 seconds. The real-API tests verified the returned class and margin presentation, no horizontal overflow, stacked mobile layout and side-by-side desktop layout. The synthetic marker appeared only in the intended analysis request and stayed out of browser storage and the console. All four screenshots were inspected and copied to the ignored `artifacts/frontend-smoke/` directory. The idle screenshots show the full page, and the result screenshots show the result panel with its model score disclosure open. Static contrast calculations gave 6.53:1 for muted text on the page, 9.06:1 for the primary button and 5.75:1 for the keyboard focus outline on white.

Milestone 05 passed. Browser verification covered Chromium at 390 px and 1,440 px and included keyboard and focus checks. A manual screen-reader session and cross-browser coverage were outside this verification run. Public-use licensing remains unresolved. Milestone 06 requires explicit approval.
