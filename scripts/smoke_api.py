"""Linux loopback smoke and resource measurements with or without a serving bundle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from contextlib import closing
import http.client
import importlib.util
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
ANALYZE = "/api/v1/analyze"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-loaded", action="store_true", help="Require the approved serving bundle")
    parser.add_argument("--concurrency", type=int, choices=(1, 2, 4, 8), default=1)
    parser.add_argument(
        "--recovery-windows", type=int, choices=(0, 1, 2, 3), default=0,
        help="After the timed phases, wait for this many real rate-window expirations and verify recovery",
    )
    parser.add_argument("--sustain", action="store_true",
                        help="Sample 130 seconds of paced, quota-limited loopback traffic")
    args = parser.parse_args()
    if (args.concurrency > 1 or args.recovery_windows or args.sustain) and not args.model_loaded:
        parser.error("--concurrency above 1 and the recovery or sustain checks require --model-loaded")
    if importlib.util.find_spec("uvicorn") is None or importlib.util.find_spec("fastapi") is None:
        raise SystemExit("Smoke requires FastAPI and Uvicorn in the active environment.")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    marker = f"reviewguard-smoke-{uuid4()}"
    imports = os.pathsep.join(filter(None, (str(ROOT), os.environ.get("PYTHONPATH"))))
    env = dict(os.environ, PYTHONPATH=imports, PYTHONDONTWRITEBYTECODE="1", REVIEWGUARD_ORIGINS="")
    if args.model_loaded:
        sys.path.insert(0, str(ROOT))
        from reviewguard.serving import BUNDLE, LABELS, TOLERANCE, load_pipeline

        native = load_pipeline(BUNDLE)
        env["REVIEWGUARD_BUNDLE"] = str(BUNDLE)
    with tempfile.TemporaryDirectory() as directory:
        if not args.model_loaded:
            env["REVIEWGUARD_BUNDLE"] = str(Path(directory) / "missing")
        start = time.perf_counter()
        with subprocess.Popen([
            sys.executable, "-m", "uvicorn", "reviewguard.api:app", "--host", "127.0.0.1",
            "--port", str(port), "--workers", "1", "--no-access-log", "--no-proxy-headers",
        ], cwd=directory, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as worker:
            def request(path, body=None):
                with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=1)) as connection:
                    return exchange(connection, path, body, marker)

            try:
                while True:
                    try:
                        status, headers, health = request("/health")
                    except (ConnectionRefusedError, ConnectionResetError):
                        if worker.poll() is not None or time.perf_counter() - start > 10:
                            raise RuntimeError("Uvicorn failed to start")
                        time.sleep(0.01)
                    else:
                        break
                cold_ms = (time.perf_counter() - start) * 1000
                assert headers["Cache-Control"] == "no-store"
                assert headers["X-Content-Type-Options"] == "nosniff"
                if args.model_loaded:
                    assert status == 200 and health == {"ready": True}
                else:
                    assert status == 503 and health == {
                        "code": "model_unavailable", "message": "Analysis is currently unavailable.",
                    }
                schema = request("/openapi.json")[2]
                responses = schema["paths"][ANALYZE]["post"]["responses"]
                assert set(responses) == {"200", "400", "408", "413", "415", "429", "503", "504"}

                status, headers, _ = request(ANALYZE)
                assert status == 405 and headers["Allow"] == "POST"
                assert headers["Cache-Control"] == "no-store"

                stats = {}
                cpu_clock = os.sysconf("SC_CLK_TCK")
                proc = Path(f"/proc/{worker.pid}")
                def cpu_seconds():
                    fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
                    return (int(fields[11]) + int(fields[12])) / cpu_clock
                cpu_before = cpu_seconds()
                benchmark_start = time.perf_counter()
                for size in (100, 10_000):
                    sample = marker + " Quiet reception. Worn carpet. 🙂 " * size
                    text = sample[:size]
                    body = json.dumps({"text": text}, ensure_ascii=False).encode()
                    if args.model_loaded:
                        score = float(native.decision_function([text])[0])
                        label = LABELS[int(native.predict([text])[0])]
                    def timed_request(_):
                        start = time.perf_counter()
                        status, headers, result = request(ANALYZE, body)
                        elapsed = (time.perf_counter() - start) * 1000
                        assert headers["Cache-Control"] == "no-store"
                        if args.model_loaded and status == 200:
                            assert result["label"] == label
                            assert abs(score - result["score"]) <= TOLERANCE and "probability" not in result
                            assert result["measurements"]["characters"] == size
                        elif args.model_loaded:
                            assert args.concurrency > 1 and status == 503 and result["code"] == "inference_busy"
                        else:
                            assert status == 503 and result == health
                        return status, elapsed

                    phase_start = time.perf_counter()
                    if args.concurrency == 1:
                        rows = [timed_request(i) for i in range(12)]
                    else:
                        with ThreadPoolExecutor(args.concurrency) as pool:
                            rows = list(pool.map(timed_request, range(12)))
                    duration = time.perf_counter() - phase_start
                    status_counts = Counter(status for status, _ in rows)
                    if args.model_loaded:
                        assert status_counts[200] > 0
                    timings = [elapsed for _, elapsed in rows]
                    percentiles = statistics.quantiles(timings, n=100, method="inclusive")
                    summary = (statistics.median(timings), percentiles[94], percentiles[98], max(timings))
                    stats[size] = {
                        "ms_p50_p95_p99_max": tuple(round(value, 3) for value in summary),
                        "status": dict(status_counts), "seconds": round(duration, 4),
                        "requests_per_second": round(12 / duration, 2),
                    }

                print(f"Stepped concurrency {args.concurrency}. Phase wall time "
                      f"{time.perf_counter() - benchmark_start:.3f} s, worker CPU "
                      f"{cpu_seconds() - cpu_before:.3f} s (clock resolution {1/cpu_clock:.3f} s).")
                if args.model_loaded:
                    start = time.perf_counter()
                    with ThreadPoolExecutor(4) as pool:
                        parallel = list(pool.map(lambda _: request(ANALYZE, body), range(4)))
                    concurrent_ms = (time.perf_counter() - start) * 1000
                    statuses = [status for status, _, _ in parallel]
                    assert 200 in statuses
                    for status, headers, result in parallel:
                        assert headers["Cache-Control"] == "no-store"
                        if status == 200:
                            assert result["label"] == label and abs(result["score"] - score) <= TOLERANCE
                        else:
                            assert status == 503 and result["code"] == "inference_busy"

                status, headers, result = request(ANALYZE, ('{"text":"' + marker).encode())
                assert status == 400 and result["code"] == "invalid_request"
                assert headers["Cache-Control"] == "no-store"
                status, headers, result = request(ANALYZE, iter([body, b" " * (64_001 - len(body))]))
                assert status == 413 and result["code"] == "body_too_large"
                assert headers["Cache-Control"] == "no-store"

                def read_rss():
                    proc_status = (proc / "status").read_text().splitlines()
                    return int(next(line.split()[1] for line in proc_status if line.startswith("VmRSS:")))

                rss = read_rss()
                recovery_started = time.perf_counter()
                recovery_samples = [rss]
                for window in range(args.recovery_windows):
                    status, headers, result = request(ANALYZE, body)
                    assert status == 429 and result["code"] == "rate_limited"
                    assert headers["Cache-Control"] == "no-store"
                    retry = int(headers["Retry-After"])
                    assert 1 <= retry <= 60
                    print(f"Window {window + 1}: received 429, waiting Retry-After={retry} s.", flush=True)
                    time.sleep(retry + 0.1)
                    for _ in range(30):
                        status, headers, result = request(ANALYZE, body)
                        assert status == 200 and headers["Cache-Control"] == "no-store"
                        assert result["measurements"]["characters"] == 10_000
                    recovery_samples.append(read_rss())
                    assert request("/health")[2] == {"ready": True}
                    print(f"Window {window + 1}: all 30 recovery requests passed; "
                          f"RSS {recovery_samples[-1]} KiB.", flush=True)
                if args.recovery_windows:
                    print(f"Recovery duration {time.perf_counter() - recovery_started:.2f} s; "
                          f"RSS samples {recovery_samples} KiB.")
                if args.sustain:
                    # Keep the real limiter in place and sample across two expiry boundaries.
                    counts = Counter()
                    started = time.perf_counter()
                    samples = [read_rss()]
                    next_sample = 10
                    for attempt in range(260):
                        time.sleep(max(0, started + attempt * 0.5 - time.perf_counter()))
                        status, headers, result = request(ANALYZE, body)
                        counts[status] += 1
                        assert headers["Cache-Control"] == "no-store"
                        if status == 200:
                            assert result["label"] == label and abs(result["score"] - score) <= TOLERANCE
                        else:
                            assert status == 429 and result["code"] == "rate_limited"
                            assert 1 <= int(headers["Retry-After"]) <= 60
                        if time.perf_counter() - started >= next_sample:
                            samples.append(read_rss())
                            next_sample += 10
                    samples.append(read_rss())
                    assert counts[200] > 0 and counts[429] > 0
                    assert request("/health")[2] == {"ready": True}
                    print(f"Paced loopback {time.perf_counter() - started:.2f} s; "
                          f"statuses {dict(counts)}; RSS samples {samples} KiB.")
            finally:
                worker.terminate()
                logs, _ = worker.communicate(timeout=10)
                assert marker.encode() not in logs
                assert not any(Path(directory).iterdir())
        print(f"Cold startup {cold_ms:.1f} ms. Warm RSS {rss} KiB.")
        print(f"Warm HTTP by decoded text length (n=12 each, mixed-status quantiles) {stats}.")
        if args.model_loaded:
            load_lines = [line for line in logs.decode().splitlines() if "ReviewGuard model loaded in " in line]
            assert len(load_lines) == 1
            print(load_lines[0])
            print(f"Four concurrent maximum-length requests: {statuses} in {concurrent_ms:.3f} ms.")
            print("Passed native label and margin parity over HTTP.")
        print("Passed readiness, OpenAPI, JSON errors, chunked byte cap and privacy checks.")


def exchange(connection, path, body, marker):
    headers = {"Content-Type": "application/json"} if body is not None else {}
    connection.request("GET" if body is None else "POST", path, body=body, headers=headers)
    response = connection.getresponse()
    raw = response.read()
    response_headers = {name.title(): value for name, value in response.getheaders()}
    assert marker.encode() not in raw
    assert all(marker not in value for value in response_headers.values())
    assert response_headers["Content-Type"].split(";", 1)[0] == "application/json"
    return response.status, response_headers, json.loads(raw)


if __name__ == "__main__":
    main()
