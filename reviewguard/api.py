"""Local inference API. The production entry point requires serving approval."""
import asyncio
import os
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from math import ceil
from time import monotonic
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.datastructures import MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from reviewguard.serving import load_model as load_serving_model
from reviewguard.contracts import (
    LIMITATION, Analysis, AnalyzeRequest, Error, ErrorCode, Loader, Predictor, Readiness, measure,
)

MAX_BODY = 64_000
BODY_TIMEOUT = 2.0
BODY_READERS = 8
INFERENCE_TIMEOUT = 2.0
WORKERS = 1
RATE_LIMIT = 30
RATE_WINDOW = 60
RATE_CLIENTS = 1024

CACHE_HEADER = {"description": "Prevents caching the response.", "schema": {"type": "string", "enum": ["no-store"]}}
ANALYSIS_ERRORS = {
    400: "Malformed or invalid JSON request",
    408: "Request body deadline elapsed",
    413: "Request body exceeds the byte limit",
    415: "Expected application/json",
    429: "Rate limit reached",
    503: "Model unavailable or request processing at capacity",
    504: "Inference deadline elapsed",
}
ANALYSIS_RESPONSES = {
    status: {"model": Error, "description": description, "headers": {"Cache-Control": CACHE_HEADER}}
    for status, description in ANALYSIS_ERRORS.items()
}
ANALYSIS_RESPONSES[200] = {"headers": {"Cache-Control": CACHE_HEADER}}
ANALYSIS_RESPONSES[429]["headers"]["Retry-After"] = {"schema": {"type": "integer", "minimum": 1}}


def error(status: int, code: ErrorCode, message: str, **headers: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=Error(code=code, message=message).model_dump(), headers=headers)


def unavailable() -> JSONResponse:
    return error(503, "model_unavailable", "Analysis is currently unavailable.")


def configured_origins() -> tuple[str, ...]:
    origins = tuple(item.strip() for item in os.environ.get("REVIEWGUARD_ORIGINS", "").split(",") if item.strip())
    for origin in origins:
        parsed = urlsplit(origin)
        if (
            parsed.scheme not in {"http", "https"} or not parsed.hostname
            or origin != f"{parsed.scheme}://{parsed.netloc}" or parsed.username is not None
            or "*" in origin or any(char.isspace() for char in origin)
        ):
            raise ValueError("REVIEWGUARD_ORIGINS requires explicit HTTP(S) origins")
        parsed.port  # Validate the optional port.
    return origins


class ResponseHeadersMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def add_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                if scope["path"] in {"/api/v1/analyze", "/health"}:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, add_header)


def create_app(load_model: Loader | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        predictor = None
        if load_model is not None:
            try:
                loaded = await asyncio.to_thread(load_model)
                if callable(loaded):
                    predictor = loaded
            except Exception:
                # Loader failures can contain local paths and dependency internals.
                pass

        app.state.predictor = predictor
        app.state.pending = set()
        app.state.clients = OrderedDict()
        app.state.body_readers = 0
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            app.state.executor = executor
            try:
                yield
            finally:
                await asyncio.to_thread(executor.shutdown, wait=True)
                app.state.predictor = None

    app = FastAPI(title="ReviewGuard", version="0.4.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(
        CORSMiddleware, allow_origins=list(configured_origins()),
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"], allow_credentials=False,
    )

    app.add_middleware(ResponseHeadersMiddleware)

    @app.get("/health", response_model=Readiness, responses={
        200: {"headers": {"Cache-Control": CACHE_HEADER}},
        503: {"model": Error, "description": "Model unavailable", "headers": {"Cache-Control": CACHE_HEADER}},
    })
    async def health():
        if app.state.predictor is None:
            return unavailable()
        return Readiness(ready=True)

    @app.post(
        "/api/v1/analyze", response_model=Analysis, responses=ANALYSIS_RESPONSES,
        openapi_extra={"requestBody": {"required": True, "content": {
            "application/json": {"schema": AnalyzeRequest.model_json_schema()},
        }}},
    )
    async def analyze(request: Request) -> Analysis | Response:
        predictor: Predictor | None = app.state.predictor
        clients = app.state.clients
        now = monotonic()
        while clients and next(iter(clients.values()))[0] <= now:
            clients.popitem(last=False)
        identity = request.client.host if request.client else "unknown"
        if identity not in clients and len(clients) >= RATE_CLIENTS:
            retry = ceil(next(iter(clients.values()))[0] - now)
            return error(429, "rate_limited", "Retry later.", **{"Retry-After": str(retry)})
        expires, count = clients.get(identity, (now + RATE_WINDOW, 0))
        if count >= RATE_LIMIT:
            return error(429, "rate_limited", "Retry later.", **{"Retry-After": str(ceil(expires - now))})
        clients[identity] = (expires, count + 1)

        if request.headers.get("content-type", "").strip().lower() != "application/json":
            return error(415, "unsupported_media_type", "Use application/json.")
        if app.state.body_readers >= BODY_READERS:
            return error(503, "body_busy", "Request processing is busy. Retry later.")
        body = bytearray()
        app.state.body_readers += 1
        try:
            async with asyncio.timeout(BODY_TIMEOUT):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_BODY:
                        return error(413, "body_too_large", "Request body exceeds the byte limit.")
                    body.extend(chunk)
            payload = AnalyzeRequest.model_validate_json(body)
        except TimeoutError:
            return error(408, "body_timeout", "Request body deadline elapsed.")
        except (ClientDisconnect, ValidationError):
            return error(400, "invalid_request", "Provide a valid JSON object with one non-blank text field.")
        finally:
            app.state.body_readers -= 1
        if predictor is None:
            return unavailable()

        pending = app.state.pending
        if len(pending) >= WORKERS:
            return error(503, "inference_busy", "Inference is busy. Retry later.")

        def infer() -> Analysis | None:
            try:
                label, score = predictor(payload.text)
                return Analysis(label=label, score=score, measurements=measure(payload.text), limitation=LIMITATION)
            except Exception:
                return None

        job = asyncio.get_running_loop().run_in_executor(app.state.executor, infer)
        pending.add(job)

        def finished(future: asyncio.Future) -> None:
            pending.discard(future)
            if not future.cancelled():
                future.exception()

        job.add_done_callback(finished)
        try:
            async with asyncio.timeout(INFERENCE_TIMEOUT):
                result = await asyncio.shield(job)
        except TimeoutError:
            return error(504, "inference_timeout", "Inference deadline elapsed.")
        return result if result is not None else unavailable()

    return app


app = create_app(load_serving_model)
