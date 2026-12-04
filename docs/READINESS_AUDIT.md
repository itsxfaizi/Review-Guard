# Milestone 06 production readiness audit

**Engineering gate open, with documented follow-ups.** The checks below cover a single local FastAPI worker and a production Next.js frontend. The project plans an open-source release. Dataset and model licensing remains unresolved and must be documented for that release; this audit does not resolve licensing or make a legal determination. Remaining engineering follow-ups are native WebKit verification, broader Python dependency audit coverage, packet-level privacy capture, and manual Orca speech verification (the user chose to defer the latter). These are recorded below and are not treated as reasons to stop local engineering work. The margin describes an English hotel-review model. The project has no evidence of generalization to other domains, markets or languages.

## Baseline before changes

- HEAD `878f2a9`, with existing tracked modifications and untracked M04/M05 source. Node 22.23.1, pnpm 12.23.0, CPython 3.13.18, Linux 7.3.6-300.fc45.x86_64, Intel i5-1245U, 12 logical CPUs.
- Frontend lock SHA-256 `bf8d5b8b07722576e7e8c9b9ebfe93e3282f719ae0a6f99d6491079da99fb1a5`. Next 16.4.6, React and React DOM 19.3.1, Tailwind 4.3.5, Playwright 1.65.1. Python uses FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.55.0, Pydantic 2.14.4 and scikit-learn 1.9.1. See the [serving environment](SERVING_EVIDENCE.md) for the remaining runtime pins.
- Dataset and serving bundle matched the recorded hashes. No dataset or model files were tracked. The existing M05 build contained 11 files under `frontend/.next/static`, totaling 584,411 bytes on disk. That count describes emitted assets, including files a given page might not fetch.
- Fresh baseline checks passed 55 Python tests, four Node client tests, TypeScript and ESLint. The Python run used a temporary selector that polls every 25 ms because sandboxed asyncio cross-thread socket wakeups fail. The existing browser evidence is M05 context.

## Threat model and changes

Browser-to-API transit crosses origins. Review text is sensitive and untrusted. The configured API origin and the model directory and its manifest are operator-controlled trust inputs. The API exposes analysis, readiness and an OpenAPI schema. Review text goes in the POST body and stays in process memory. React renders text as text. The application contains no storage or analytics calls. Host-level captures and operator logging still require verification.

Relevant [OWASP ASVS](https://asvs.owasp.org/) controls cover browser headers, validation and API security. [OWASP API4 and API8](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) cover resource consumption and configuration. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) checks in scope include contrast, reflow, keyboard operability, visible focus, labels and status messages.

| Finding | Evidence and handling |
|---|---|
| Medium privacy exposure from interactive API docs | FastAPI default Swagger UI and ReDoc include remote assets. Interactive Swagger can submit reviews from a page that runs CDN JavaScript. Disabled both pages while preserving `/openapi.json`. |
| Low browser hardening gap | Existing frontend config had no explicit frame, referrer or MIME-sniffing headers. Added frame, base and object restrictions, `Referrer-Policy: no-referrer`, and `nosniff`. API responses now use `nosniff` and retain no-store on analysis and health. Header checks are included in HTTP and browser tests. |
| Residual availability risk | App bounds are eight in-progress bodies, one inference job, two seconds per body or inference deadline, 30 requests per IP per minute, and 1,024 rate buckets per worker. Timed-out jobs keep their slot until completion. Socket and header time, connection ceilings and proxy behavior still depend on the public ingress design. Worker shutdown waits for native inference to finish. Retained current app limits. |
| Residual artifact trust risk | Joblib can execute code during deserialization. SHA-256 is checked before loading the same bytes. The manifest and local directory must both be trusted. An attacker who can replace both can replace the digest. Missing, corrupt and incompatible bundle cases return sanitized 503 in the in-process tests. |

The targeted secret-pattern scan returned no matching files in the reviewed app, tests, scripts, docs and repo configuration. It did not cover Git history or every credential format. Gitleaks, Bandit and pip-audit were absent from the initial environment. The sandboxed registry audit timed out. The host pnpm audit completed with an empty advisory list and zero findings at every severity across 431 reported dependencies. No dependency updates were made. Host Python and source scan results are recorded below.

## Measurements so far

Post-change verification passed 56 Python tests in 19.161 seconds with the polling selector, including native-to-HTTP label parity and absolute margin agreement within 1e-12. TypeScript and ESLint with zero warnings passed after the changes.

Dataset audit passed with zero errors and warnings. Baseline verification passed 25,600 prediction rows and 80 metric rows. DistilBERT manifest verification passed 16,000 rows in ten folds, and all ten fold-scoped prediction, checkpoint and calibration verifiers passed. The serving verifier passed and reported 1,982,215 bundle bytes. Native model load after imports took 165.465 ms. Across 100 warm calls per size, median/p95/max was 0.400/0.433/0.597 ms for 100 code points and 4.137/4.367/4.575 ms for 10,000. M04 native p95 was 0.899 and 8.982 ms respectively. The samples were collected at different times on the same host class. They show no observed native slowdown in this run and do not quantify a code speedup.

The host production build passed using the existing lockfile installation. All five Chromium tests passed in 11.8 seconds, including model-loaded API analysis, response headers, keyboard focus, failure recovery, responsive layout and synthetic-marker privacy in browser requests, storage and console. The test worker logged a model load of 682.981 ms. With local loopback, no throttling, and one navigation per viewport, lab LCP was 40 ms at 390 px and 44 ms at 1,440 px. CLS was 0 and 0.00001256 respectively. Both samples met the proposed lab bounds. No field INP was collected.

### Host stepped-concurrency benchmark

Four fresh model-loaded workers passed native label and margin parity, readiness, OpenAPI, malformed JSON, the chunked body cap and synthetic-marker privacy checks. Each worker handled 12 timed requests at each text length, then a four-request maximum-length burst. Times below include local HTTP and response parsing. Percentiles use linear interpolation.

| Concurrency | Code points | p50 / p95 / p99 / max (ms) | 200 / 503 busy | Attempts/s |
|---:|---:|---|---:|---:|
| 1 | 100 | 2.129 / 5.029 / 7.026 / 7.525 | 12 / 0 | 373.42 |
| 1 | 10,000 | 5.097 / 5.765 / 6.308 / 6.443 | 12 / 0 | 192.67 |
| 2 | 100 | 0.627 / 6.537 / 10.303 / 11.244 | 1 / 11 | 1,021.93 |
| 2 | 10,000 | 10.583 / 12.208 / 12.436 / 12.493 | 10 / 2 | 194.88 |
| 4 | 100 | 1.462 / 6.293 / 9.178 / 9.900 | 1 / 11 | 1,144.54 |
| 4 | 10,000 | 12.054 / 16.178 / 16.735 / 16.874 | 7 / 5 | 293.83 |
| 8 | 100 | 3.095 / 6.295 / 9.090 / 9.789 | 1 / 11 | 1,127.71 |
| 8 | 10,000 | 12.555 / 13.492 / 13.963 / 14.081 | 3 / 9 | 572.18 |

Cold startup ranged from 895.7 to 934.8 ms, worker model load from 692.853 to 726.155 ms, and post-run RSS from 170,132 to 170,268 KiB. For concurrency 1, 2, 4 and 8, worker CPU seconds were 0.090, 0.070, 0.050 and 0.020 over 0.116, 0.090, 0.067 and 0.050 seconds of phase wall time. CPU counters have 10 ms resolution. Each final burst completed in 12.236–13.443 ms with two successful responses and two busy responses. No unexpected statuses were observed. The phases fit within the existing rate quota, so the burst evidence does not verify live 429 behavior.

Compared with M04, concurrency-1 p95 was 5.029 vs 6.915 ms at 100 code points and 5.765 vs 12.922 ms at 10,000. Warm RSS at concurrency 1 was 170,188 vs 170,260 KiB. The short samples show no observed single-request regression and support retaining the existing limits. Concurrent quantiles and throughput include rejected attempts. The runs do not establish successful-request capacity or long-run memory stability.

The paced loopback and HTTP response inspection passed as recorded below. Browser traffic inspection and lab interaction measurements passed for Chromium and Firefox. Packet capture, longer-duration stability, WebKit and manual accessibility remain unverified. See below for Python and source scans and the axe run.

## Host verification

From the repository root in a zsh terminal with the existing approved environments:

```sh
cd ~/Documents/ReviewGuard/Review-Guard
export PATH="$HOME/.local/share/mise/installs/pnpm/12.23.0:$PATH"
export PYTHONPATH="$PWD/artifacts/api-deps"
.venv/bin/python -m unittest discover -s tests
for concurrency in 1 2 4 8; do
  .venv/bin/python scripts/smoke_api.py --model-loaded --concurrency "$concurrency" || break
done
```

Each smoke run starts a fresh Uvicorn worker, checks readiness, runs two 12-request phases, exercises a four-request maximum-size burst, then sends malformed and chunked oversized requests. It reports wall time, CPU time, post-run RSS, throughput, status distribution, and p50/p95/p99/max for all attempts including expected 503 responses. The sample size limits tail inference. Compare concurrency 1 with [M04 host measurements](SERVING_EVIDENCE.md#model-loaded-uvicorn-smoke). The live recovery results are recorded below. The paced quota-limited run is also recorded below. Longer-duration stability remains unverified.

```sh
cd frontend
export NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_REVIEWGUARD_API_URL=http://127.0.0.1:8001
pnpm with current typecheck
pnpm with current lint
pnpm with current test
pnpm with current build
REVIEWGUARD_E2E_REAL=1 pnpm with current test:browser
pnpm with current audit --json
```

The real browser tests start both servers. Chromium prints lab LCP and session-window CLS on the real-API pages. To run the same suite with installed Firefox or WebKit, set `REVIEWGUARD_BROWSER=firefox` or `REVIEWGUARD_BROWSER=webkit`. Unsupported timing entry types are reported as null. If approved axe-core is installed in a temporary directory, set `REVIEWGUARD_AXE_SOURCE` to its absolute `axe.min.js` path when running the browser tests. Tests attach axe violations and reject critical or serious findings. Manual screen-reader, browser zoom and interaction responsiveness measurements are pending.

For a clean lockfile install, copy the frontend source, package manifest, lockfile and configs to a fresh temporary directory and run `pnpm with current install --frozen-lockfile` and `pnpm with current build` there with the same environment. Run Python audits against both serving and research package inventories with isolated tooling. Do not upgrade packages based on a scanner hit before checking the vendor advisory, dependency path and applicability.

### Approved temporary audit tools

Installation was approved. The sandbox could create the isolated venv, but DNS resolution failed for PyPI, the npm registry and GitHub. Run these commands in the host terminal from the repository root. Findings and tool installations stay under ignored `artifacts/m06-audit/`.

```sh
cd ~/Documents/ReviewGuard/Review-Guard
export PATH="$HOME/.local/share/mise/installs/pnpm/12.23.0:$PATH"
audit="$PWD/artifacts/m06-audit"
mkdir -p "$audit/axe"
test -x "$audit/venv/bin/python" || uv venv --python .venv/bin/python "$audit/venv"
uv pip install --python "$audit/venv/bin/python" pip-audit bandit
printf '%s\n' '{"name":"reviewguard-audit","private":true}' > "$audit/axe/package.json"
pnpm --dir "$audit/axe" with current add --save-exact axe-core

site=$(.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
env -u PYTHONPATH "$audit/venv/bin/pip-audit" --path "$site" \
  --path "$PWD/artifacts/api-deps" --format json > "$audit/python-advisories.json"
env -u PYTHONPATH "$audit/venv/bin/bandit" -r reviewguard scripts -f json \
  -o "$audit/bandit.json"

image=ghcr.io/gitleaks/gitleaks:v8.30.1
podman pull "$image"
history_copy=$(mktemp -d "$audit/history.XXXXXXXX")
git clone --mirror --no-hardlinks "$PWD" "$history_copy/repo.git"
podman run --rm --network none -v "$history_copy:/history:ro,Z" "$image" git /history/repo.git --redact
source_copy=$(mktemp -d "$audit/source.XXXXXXXX")
git ls-files -co --exclude-standard -z | sort -zu |
  tar --null -T - -cf - | tar -xf - -C "$source_copy"
podman run --rm --network none -v "$source_copy:/source:ro,Z" "$image" dir /source --redact
```

Gitleaks scans tracked history and the tracked plus untracked working files in separate runs. The working copy excludes ignored data, model artifacts and dependencies. The historical scan mounts an isolated mirror read-only. If local SELinux policy disallows container access, use the official native Gitleaks release and pass the equivalent paths and flags. Sources include the [pip-audit CLI](https://github.com/pypa/pip-audit#usage) and [official Gitleaks image](https://github.com/gitleaks/gitleaks/pkgs/container/gitleaks).

```sh
cd frontend
export NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_REVIEWGUARD_API_URL=http://127.0.0.1:8001
export REVIEWGUARD_AXE_SOURCE="$audit/axe/node_modules/axe-core/axe.min.js"
pnpm with current build &&
  REVIEWGUARD_E2E_REAL=1 pnpm with current test:browser
```

Share tool exit statuses and redacted findings. Python advisories can report skipped packages. Record and investigate skips before claiming coverage.


### Host security and accessibility results

- pip-audit 2.10.1 reported 51 packages across the API and research paths. The saved JSON contains zero advisories for 50 packages and one explicit skip for the PyTorch `2.15.0+cpu` wheel, which lacks a matching PyPI version. Serving imports scikit-learn and does not import PyTorch. The skipped research wheel remains outside the audit's advisory coverage. The upstream release is [PyTorch 2.15.0](https://github.com/pytorch/pytorch/releases/tag/v2.15.0).
- Bandit 1.9.4 reported no scan errors, 46 low findings, three medium findings and no high findings. The three medium findings are research utilities. B310 flags the operator-only corpus acquisition URL call. Its URL is a fixed HTTPS source, with final URL validation after redirects. That check cannot prevent the initial redirected connection, and the acquisition utility is not on the serving path. B615 flags two local DistilBERT artifact loads. Both pass `local_files_only=True`; the remote tokenizer fallback is pinned. Serving advisories and research tool trust boundaries are tracked separately.
- Low findings cover test and verification assertions, shell-free subprocess calls, two tokenizer regex values flagged as passwords and a deliberate generic startup failure handler. Run verification with optimization disabled so assertions execute. The API fails closed and returns sanitized 503 on startup load failure.
- Gitleaks 8.30.1 reported no leaks in the mirrored history scan (two commits scanned) or the working source copy (575,982 bytes scanned). Ignored artifacts and credentials outside the project were excluded.
- Chromium with axe-core 4.14.1 passed all five tests in 12.0 seconds. The two axe assertions saw zero critical or serious WCAG-tagged violations in the result state, at 390 px and 1,440 px. LCP was 40 ms at both widths, and CLS was 0 and 0.00001256. The default Playwright reporter did not retain the full axe violation attachment, so this run does not establish a count for lower-impact findings or manual conformance.

### Frozen-lockfile install and live recovery

The isolated offline frozen-lockfile install passed from an empty directory on the same filesystem as the pnpm store. pnpm reused all 359 packages in 419 ms. The copied lockfile matched the original SHA-256. An initial attempt under `/tmp` used a separate empty package store and failed offline. The following commands reproduce the isolated install and host build:

```sh
cd ~/Documents/ReviewGuard/Review-Guard
export PATH="$HOME/.local/share/mise/installs/pnpm/12.23.0:$PATH"
clean=$(mktemp -d "$PWD/artifacts/m06-audit/frontend.XXXXXXXX")
cp -R frontend/app frontend/tests frontend/*config.* frontend/package.json frontend/pnpm-lock.yaml "$clean/"
(
  cd "$clean" &&
  pnpm with current install --offline --frozen-lockfile &&
  NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_REVIEWGUARD_API_URL=http://127.0.0.1:8001 pnpm with current build
)
```

Run the live recovery check from the repository root. It takes about two minutes, uses a fresh worker and only synthetic reviews, and exercises the existing 30-request quota. It checks the live sanitized 429, waits the indicated time, requires 30 successful maximum-size requests after each real window expiry, and records RSS and readiness without restarting the worker. This samples bounded work across two windows. It does not measure continuous high-load stability.

```sh
PYTHONPATH="$PWD/artifacts/api-deps" .venv/bin/python scripts/smoke_api.py \
  --model-loaded --concurrency 4 --recovery-windows 2
```

The host recovery check passed. Both full rate windows returned sanitized HTTP 429 with `Retry-After: 60`. All 60 subsequent maximum-size analyses returned 200, and readiness stayed true at both recovery checkpoints on the same worker. Recovery took 120.53 seconds. RSS samples were 169,976, 170,032 and 170,100 KiB, a net rise of 124 KiB in this short run. These samples characterize two rate-window cycles. Continuous-load memory stability remains unverified.

The worker started in 886.5 ms, including a 692.295 ms model load. The final four-request burst returned two 200s and two expected busy 503s in 16.608 ms. Native-to-HTTP parity, readiness, OpenAPI, malformed JSON, chunked body limits and the synthetic-marker privacy checks passed again. The isolated host production build passed from the frozen-lockfile install. Next.js compiled in 7.2 seconds, passed TypeScript and prerendered the expected routes. The build ID and generated index HTML were verified on disk. The lockfile still matches byte for byte. The build emitted 11 static files totaling 656,501 bytes, compared with the M05 directory total of 584,411 bytes. These on-disk totals do not measure page transfer weight.

### Remaining host evidence

Run the paced HTTP check from the repository root. It uses 260 synthetic maximum-length attempts spaced 500 ms apart after the standard smoke. It keeps the production quota active and reports separate 200/429 counts and worker RSS every ten seconds. It asserts native parity on admitted requests, expected limiter responses, readiness and marker absence from response bodies, headers and worker logs. It also checks the 405 response for an invalid method. This is short, quota-limited traffic from one loopback client. It is not a saturation benchmark or a packet capture.

```sh
cd ~/Documents/ReviewGuard/Review-Guard
PYTHONPATH="$PWD/artifacts/api-deps" .venv/bin/python scripts/smoke_api.py \
  --model-loaded --concurrency 4 --sustain
```

Run the production browser suite with each available engine. It checks 320 CSS-pixel reflow, records initial Next static resource transfer bytes and measures click-to-two-animation-frames as a lab responsiveness proxy. It checks the browser's captured request origins, exact analysis request body and marker absence in returned bodies, console and browser storage. It does not persist a traffic capture. A null lab metric denotes unavailable instrumentation.

```sh
cd ~/Documents/ReviewGuard/Review-Guard/frontend
export PATH="$HOME/.local/share/mise/installs/pnpm/12.23.0:$PATH"
export NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_REVIEWGUARD_API_URL=http://127.0.0.1:8001
export REVIEWGUARD_AXE_SOURCE="$PWD/../artifacts/m06-audit/axe/node_modules/axe-core/axe.min.js"
pnpm with current exec playwright install firefox webkit
pnpm with current build
for browser in chromium firefox webkit; do
  REVIEWGUARD_BROWSER="$browser" REVIEWGUARD_E2E_REAL=1 pnpm with current test:browser
done
```

The host desktop is required for a manual screen-reader and actual zoom check. Run the API and frontend using [the local development commands](FRONTEND.md), enable Orca, and walk through the following cases with a synthetic review:

1. At default browser zoom, Tab into Review text and verify the label, limits and focus order. Submit a blank review and verify that the error is announced and focus returns to the field.
2. Enter a synthetic review, submit using the keyboard, and listen for the loading and result announcements. Open Model score and verify its label and explanation. Use Clear and verify focus returns to the empty field.
3. At 200% and 400% browser zoom, verify that content reflows without horizontal scrolling and that focused controls remain visible. Narrow viewport automation does not reproduce browser zoom or screen-reader speech.

Record the browser and screen-reader versions, observed announcements, and anything skipped. Do not infer manual results from automated tests.


### Paced HTTP result

The host submitted 260 synthetic maximum-length attempts over 129.52 seconds. The same worker returned 49 successes and 211 expected rate-limit responses. No unexpected statuses occurred. RSS sampled approximately every ten seconds rose from 169,888 to 170,008 KiB, a net increase of 120 KiB. The run passed native parity, readiness, OpenAPI, invalid method, malformed JSON, chunked body cap and synthetic-marker checks for response bodies, headers and worker logs. This is bounded loopback evidence at the current quota.

Startup took 1,755.2 ms, including a 1,317.445 ms model load. Both are higher than the earlier M06 smoke range and close to the M04 measurements of 1,679.5 ms and 1,287.966 ms. This single startup sample shows run-to-run variability. It does not establish a code regression. At concurrency 4 the initial maximum-length phase had mixed-status p95 of 22.952 ms, with four successful and eight busy responses. The final four-request burst took 23.789 ms and returned two successes and two expected busy responses. Existing limits were retained.


### Cross-browser and interaction results

The rebuilt host frontend passed all five Chromium tests in 15.2 seconds and all five Firefox tests in 19.7 seconds. Both runs used real FastAPI and axe-core and verified 320 CSS-pixel reflow, expected traffic origins, marker absence from responses and browser storage, and keyboard and focus behavior. No critical or serious axe violation was observed in the two tested result states per engine.

| Browser | Viewport | Lab LCP | CLS | Click to two frames | Next static transfer |
|---|---:|---:|---:|---:|---:|
| Chromium | 390 px | 96 ms | 0 | 18.7 ms | 142,379 bytes |
| Chromium | 1,440 px | 84 ms | 0.00001256 | 22.8 ms | 142,379 bytes |
| Firefox | 390 px | 134 ms | unavailable | 13 ms | 142,379 bytes |
| Firefox | 1,440 px | 117 ms | unavailable | 16 ms | 142,379 bytes |

These are unthrottled loopback measurements with one navigation and one measured click per viewport. Click-to-two-frames is a lab proxy. Firefox did not expose the layout-shift entries used for CLS. WebKit 27.2 downloaded but all five cases stopped at browser launch. Playwright selected an Ubuntu 24.04 fallback on Fedora and reported missing compatible ICU and JPEG libraries. No WebKit application assertions ran. No system libraries were changed.

Manual Orca speech and actual browser zoom at 200% and 400% remain unverified. Automated 320 px reflow and axe do not cover those checks. See [the manual checklist](#remaining-host-evidence).

A coordinated follow-up attempted to start the production app for manual testing. The backend loaded the approved model but did not reach listening readiness in the sandbox. Next.js failed to listen on localhost:3000 with EPERM. A separate desktop capability check found no accessible browser or native desktop surface. The desktop session bus and audio server also denied connections. No desktop settings were changed.

An independent source review confirmed native labels, a persistent error alert and atomic status region, and explicit focus return after invalid submission and Clear. It identified two points for the manual pass. Check where focus lands when the submit button is disabled during loading, and listen for redundant failure announcements because both live regions update. These are verification questions. No Orca speech or focus defect was observed.

### Keyboard focus and actual browser zoom follow-up

The in-app browser walkthrough passed the labeled textarea, visible focus, invalid submission and focus return, real synthetic analysis, model score disclosure, and Clear. It could not observe the loading transition, browser zoom controls or Orca speech. A follow-up controlled Chromium run held a mock API response and reproduced focus loss during loading and after the error. The active element was `BODY` at both points.

Changed the submit control to use `aria-disabled` during loading. The existing synchronous in-flight guard still rejects repeated keyboard or programmatic submissions. The alert now owns error messages. The result live region clears on error, and its heading is outside the live region. The browser regression test confirms focus remains on submit during and after analysis and that the loading control rejects duplicate submissions. Error tests confirm the status region is empty when the form alert reports failure.

TypeScript, lint and the production build passed. On an isolated frozen-lockfile build with separate loopback ports, Chromium passed all five tests with axe in 12.4 seconds and Firefox passed all five in 15.1 seconds, including real API integration. The test used ports 3002 and 8002 to leave the user's running instance alone.

A separate automated Chromium test used the browser's tab zoom API with a temporary profile at 200% and 400%, with a synthetic form interaction and intercepted success for layout. In a 1,440 px browser window, the resulting CSS viewport and page scroll widths matched at 720 px and 360 px. Keyboard focus reached Analyze, Clear and Model score, and the focused score control was fully visible at both levels. This used actual Chromium tab zoom. Manual Firefox zoom and Orca speech were not observed. The Orca check remains open.

The manual Firefox and Orca follow-up was blocked. Firefox was running and Orca was installed, but the session exposed neither a Firefox desktop window nor host audio. Orca was not running during the attempt. The tester could not observe empty-input speech or focus, loading and result speech, or actual Firefox zoom at 200% and 400%. Host audio availability and installed tools do not establish accessibility behavior. No code or system settings changed in this attempt. The manual check requires an operator at the desktop.

After reloading the updated production frontend, the in-app Chrome walkthrough tabbed from Review text to Analyze and submitted with Enter. The result appeared in the status region and Analyze remained focused. The request completed before the manual walkthrough could sample loading. Loading focus remains covered by the delayed-response Chromium and Firefox regression tests, rather than a direct manual observation. Orca speech still requires a host listening check.

The user chose to skip the manual Orca listening check. Spoken announcements remain unverified. Automated accessibility, keyboard and focus results remain as recorded above.

Native Fedora WebKitGTK 2.54.3 and Epiphany 51.2 are installed. A local WebKitWebDriver probe could not start its default browser because `/usr/libexec/webkitgtk-6.0/MiniBrowser` is absent. Attempts to select Epiphany as a WebDriver capability returned a capability mismatch. Epiphany automation mode started but no WebDriver session was established. These probes did not execute the ReviewGuard test cases, so WebKit behavior remains unverified.
