import importlib.util
import json
import logging
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

if any(importlib.util.find_spec(name) is None for name in ("fastapi", "httpx")):
    raise unittest.SkipTest("FastAPI and HTTPX are required for lifespan-aware HTTP tests")

from fastapi.testclient import TestClient

from reviewguard import api
from reviewguard.contracts import MAX_TEXT

ANALYZE = "/api/v1/analyze"
JSON = {"Content-Type": "application/json"}


class APITests(unittest.TestCase):
    def test_lifespan_success_measurements_and_openapi(self):
        seen = []
        loads = []
        def load():
            loads.append(threading.get_ident())
            def predict(text):
                seen.append((text, threading.get_ident()))
                return "deceptive", -0.125
            return predict

        with TestClient(api.create_app(load)) as client:
            self.assertEqual(client.get("/health").json(), {"ready": True})
            text = " e\u0301!\t🙂!!\u00a0"
            response = client.post(ANALYZE, json={"text": text})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.json(), {
                "label": "deceptive", "score": -0.125, "measurements": {
                    "characters": 9, "whitespace_delimited_tokens": 2, "exclamation_marks": 3,
                }, "limitation": api.LIMITATION,
            })
            self.assertEqual(seen[0][0], text)
            self.assertNotEqual(seen[0][1], client.portal.call(threading.get_ident))
            self.assertEqual(client.post(ANALYZE, json={"text": "Second"}).status_code, 200)
            self.assertEqual(len(loads), 1)
            schema = client.get("/openapi.json").json()
            operation = schema["paths"][ANALYZE]["post"]
            self.assertEqual(set(operation["responses"]), {"200", "400", "408", "413", "415", "429", "503", "504"})
            for response_schema in operation["responses"].values():
                self.assertIn("Cache-Control", response_schema["headers"])
                self.assertIn("application/json", response_schema["content"])
            self.assertIn("Retry-After", operation["responses"]["429"]["headers"])
            body = operation["requestBody"]["content"]["application/json"]["schema"]
            self.assertFalse(body["additionalProperties"])
            self.assertEqual(body["properties"]["text"]["maxLength"], MAX_TEXT)
            self.assertEqual(set(schema["paths"]["/health"]["get"]["responses"]), {"200", "503"})
            self.assertNotIn("probability", schema["components"]["schemas"]["Analysis"]["properties"])

    def test_http_surface_and_headers(self):
        with TestClient(api.create_app()) as client:
            for path in ("/docs", "/redoc"):
                self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.get("/openapi.json").status_code, 200)
            for response in (client.get(ANALYZE), client.post("/health")):
                self.assertEqual(response.status_code, 405)
                self.assertIn(response.headers["Allow"], ("POST", "GET"))
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_body_limits_and_media_type(self):
        with TestClient(api.create_app(lambda: lambda _: ("truthful", 0.0))) as client:
            for content in (b"", b'{"text":', b'{"text":null}', b'{"text":1}',
                            b'{"text":"valid","unknown":1}', b'{"text":" \\t"}'):
                response = client.post(ANALYZE, content=content, headers=JSON)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "invalid_request")
            self.assertEqual(client.post(ANALYZE, content=b'{"text":"x"}').status_code, 415)
            text = "🙂" * MAX_TEXT
            body = json.dumps({"text": text}, ensure_ascii=False).encode()
            self.assertEqual(client.post(ANALYZE, content=body, headers=JSON).status_code, 200)
            self.assertEqual(client.post(ANALYZE, content=json.dumps({"text": text + "🙂"}, ensure_ascii=False).encode(), headers=JSON).status_code, 400)
            padded = body + b" " * (api.MAX_BODY - len(body))
            for extra, expected in ((b"", 200), (b" ", 413)):
                request = client.build_request("POST", ANALYZE, headers=JSON,
                                               content=iter([padded[:40000], padded[40000:], extra]))
                self.assertNotIn("content-length", request.headers)
                self.assertEqual(client.send(request).status_code, expected)

    def test_body_deadline_and_reader_bound(self):
        async def request():
            import asyncio
            from httpx import ASGITransport, AsyncClient

            started = asyncio.Event()

            async def chunks():
                yield b'{"text":'
                started.set()
                await asyncio.sleep(5)
                yield b'"x"}'

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://local") as client:
                slow = asyncio.create_task(client.post(ANALYZE, content=chunks(), headers=JSON))
                try:
                    await asyncio.wait_for(started.wait(), timeout=2)
                    busy = await client.post(ANALYZE, json={"text": "second"})
                    self.assertEqual(busy.status_code, 503)
                    self.assertEqual(busy.json()["code"], "body_busy")
                    response = await slow
                    self.assertEqual(response.status_code, 408)
                    self.assertEqual(response.json()["code"], "body_timeout")
                    recovered = await client.post(ANALYZE, json={"text": "recovered"})
                    self.assertEqual(recovered.json()["code"], "model_unavailable")
                finally:
                    if not slow.done():
                        slow.cancel()
                        await asyncio.gather(slow, return_exceptions=True)

        app = api.create_app()
        with patch.multiple(api, BODY_TIMEOUT=0.5, BODY_READERS=1), TestClient(app) as client:
            client.portal.call(request)

    def test_unavailable_loaders_and_inference_failures_are_private(self):
        marker = f"private-{uuid4()}"
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / marker
            def broken():
                raise ValueError(marker)
            for load in (None, missing.read_bytes, broken, lambda: None, lambda: lambda _: broken(),
                         lambda: lambda _: ("truthful", float("nan"))):
                with self.subTest(loader=load), self.assertNoLogs(level=logging.WARNING):
                    with TestClient(api.create_app(load)) as client:
                        health = client.get("/health")
                        response = client.post(ANALYZE, json={"text": marker})
                        self.assertEqual(response.status_code, 503)
                        self.assertEqual(response.headers["Cache-Control"], "no-store")
                        self.assertEqual(response.json(), {
                            "code": "model_unavailable", "message": "Analysis is currently unavailable.",
                        })
                        self.assertIn(health.status_code, (200, 503))
                        if health.status_code == 503:
                            self.assertEqual(health.json(), response.json())
                        malformed = client.post(ANALYZE, json={"text": marker, marker: marker})
                        self.assertNotIn(marker, health.text + response.text + malformed.text)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_inference_timeout_keeps_slot_then_recovers(self):
        started = threading.Event()
        release = threading.Event()
        def predict(text):
            if text == "slow":
                started.set()
                if not release.wait(5):
                    raise RuntimeError("Test did not release inference")
            return "truthful", 1.0

        with patch.object(api, "INFERENCE_TIMEOUT", 0.5):
            with TestClient(api.create_app(lambda: predict)) as client, ThreadPoolExecutor(1) as pool:
                slow = pool.submit(client.post, ANALYZE, json={"text": "slow"})
                try:
                    self.assertTrue(started.wait(2))
                    self.assertEqual(client.get("/health").status_code, 200)
                    busy = client.post(ANALYZE, json={"text": "busy"})
                    self.assertEqual(busy.status_code, 503)
                    self.assertEqual(busy.json()["code"], "inference_busy")
                    self.assertEqual(slow.result(timeout=2).status_code, 504)
                    self.assertEqual(client.post(ANALYZE, json={"text": "still busy"}).status_code, 503)
                finally:
                    release.set()
                for _ in range(10):
                    time.sleep(0.01)
                    if client.post(ANALYZE, json={"text": "recovered"}).status_code == 200:
                        break
                else:
                    self.fail("Inference slot did not recover")

    def test_rate_bound_proxy_identity_and_origins(self):
        with patch.dict("os.environ", {"REVIEWGUARD_ORIGINS": "http://localhost:3000"}):
            app = api.create_app()
        with patch.object(api, "RATE_LIMIT", 2), patch.object(api, "RATE_CLIENTS", 1):
            with patch.object(api, "monotonic", return_value=100) as clock:
                with TestClient(app, client=("127.0.0.1", 1000)) as client:
                    def post(origin, forwarded):
                        return client.post(ANALYZE, json={"text": "Review"}, headers={
                            "Origin": origin, "X-Forwarded-For": forwarded,
                        })
                    allowed = post("http://localhost:3000", "192.0.2.1")
                    self.assertEqual(allowed.headers["Access-Control-Allow-Origin"], "http://localhost:3000")
                    denied = post("http://unlisted.test", "192.0.2.2")
                    self.assertNotIn("Access-Control-Allow-Origin", denied.headers)
                    limited = post("http://localhost:3000", "192.0.2.3")
                    self.assertEqual(limited.status_code, 429)
                    self.assertEqual(limited.headers["Retry-After"], "60")
                    self.assertEqual(limited.headers["Cache-Control"], "no-store")
                    self.assertEqual(limited.json()["code"], "rate_limited")
                    for origin, status in (("http://localhost:3000", 200), ("http://unlisted.test", 400)):
                        response = client.options(ANALYZE, headers={
                            "Origin": origin, "Access-Control-Request-Method": "POST",
                            "Access-Control-Request-Headers": "Content-Type",
                        })
                        self.assertEqual(response.status_code, status)
                    async def new_peer():
                        from httpx import ASGITransport, AsyncClient

                        transport = ASGITransport(app=app, client=("192.0.2.10", 1))
                        async with AsyncClient(transport=transport, base_url="http://local") as peer:
                            return await peer.post(ANALYZE, json={"text": "Different peer"})

                    capacity = client.portal.call(new_peer)
                    self.assertEqual(capacity.status_code, 429)
                    self.assertEqual(capacity.headers["Retry-After"], "60")
                    self.assertEqual(len(app.state.clients), 1)
                    clock.return_value = 160
                    self.assertEqual(post("http://localhost:3000", "192.0.2.4").status_code, 503)
