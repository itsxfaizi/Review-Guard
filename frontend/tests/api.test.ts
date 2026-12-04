import assert from "node:assert/strict";
import test from "node:test";
import { analyze, MAX_TEXT, validate } from "../app/api.ts";

const origin = "http://127.0.0.1:8000";
const success = {
  label: "truthful", score: -0.4, limitation: "English hotel-review evaluation.",
  measurements: { characters: 6, whitespace_delimited_tokens: 1, exclamation_marks: 0 },
};

test("matches backend Unicode, whitespace and size rules", () => {
  assert.ok(validate(""));
  assert.ok(validate("\u001c\u0085\u3000"));
  assert.equal(validate("\ufeff"), undefined);
  assert.equal(validate("🙂".repeat(MAX_TEXT)), undefined);
  assert.ok(validate("🙂".repeat(MAX_TEXT + 1)));
  assert.ok(validate("x\ud800"));
  assert.equal(validate("\u0000".repeat(MAX_TEXT)), undefined);
});

test("validates the configured origin and sends only the unmodified review", async (context) => {
  const fetchMock = context.mock.method(globalThis, "fetch", async (url: URL, options: RequestInit) => {
    void options;
    return String(url).endsWith("/health") ? Response.json({ ready: true }) : Response.json(success);
  });
  assert.equal((await analyze("review", undefined)).kind, "configuration");
  assert.equal((await analyze("review", "https://example.com/path")).kind, "configuration");
  assert.equal((await analyze("  ", origin)).kind, "invalid");
  assert.equal(fetchMock.mock.callCount(), 0);
  assert.deepEqual(await analyze(" review\n🙂 ", origin), { kind: "success", analysis: success });
  assert.equal(fetchMock.mock.callCount(), 2);
  const [url, options] = fetchMock.mock.calls[1].arguments;
  assert.ok(options);
  assert.equal(url.toString(), `${origin}/api/v1/analyze`);
  assert.equal(options.method, "POST");
  assert.equal(options.cache, "no-store");
  assert.equal(options.credentials, "omit");
  assert.equal(options.redirect, "error");
  assert.deepEqual(JSON.parse(String(options.body)), { text: " review\n🙂 " });
});

test("maps every API response with sanitized copy", async (context) => {
  const replies = [
    [400, "invalid_request", "invalid"], [413, "body_too_large", "invalid"],
    [408, "body_timeout", "timeout"], [504, "inference_timeout", "timeout"],
    [429, "rate_limited", "rate"], [503, "body_busy", "busy"],
    [503, "inference_busy", "busy"], [503, "model_unavailable", "unavailable"],
    [415, "unsupported_media_type", "response"], [500, "error", "response"],
  ] as const;
  let reply: Response;
  context.mock.method(globalThis, "fetch", async (url: RequestInfo | URL) => String(url).endsWith("/health") ? Response.json({ ready: true }) : reply);
  for (const [status, code, kind] of replies) {
    reply = Response.json({ code, message: "sensitive-fixture" }, { status });
    const outcome = await analyze("review", origin);
    assert.equal(outcome.kind, kind);
    assert.doesNotMatch(JSON.stringify(outcome), /sensitive-fixture/);
  }
  for (const invalid of [
    { ...success, score: 1 }, { ...success, score: "0" }, { ...success, probability: 0.2 },
    { ...success, measurements: { ...success.measurements, characters: -1 } },
    { ...success, label: "unknown" }, null,
  ]) {
    reply = Response.json(invalid);
    assert.equal((await analyze("review", origin)).kind, "response");
  }
  reply = new Response("not JSON");
  assert.equal((await analyze("review", origin)).kind, "response");
});

test("distinguishes network failure from the client deadline", async (context) => {
  const fetchMock = context.mock.method(globalThis, "fetch", async (url: URL, options: RequestInit) => {
    void options;
    if (String(url).endsWith("/health")) return Response.json({ ready: true });
    throw new Error("socket");
  });
  assert.equal((await analyze("review", origin)).kind, "network");
  fetchMock.mock.mockImplementation(async (input: RequestInfo | URL, options?: RequestInit) => {
    if (String(input).endsWith("/health")) return Response.json({ ready: true });
    await new Promise((resolve) => setTimeout(resolve, 20));
    options?.signal?.throwIfAborted();
    throw new Error("Unexpected deadline state");
  });
  assert.equal((await analyze("review", origin, 1)).kind, "timeout");
});

test("bounds wake readiness and never submits analysis before ready", async (context) => {
  const calls: string[] = [];
  context.mock.method(globalThis, "fetch", async (url: RequestInfo | URL) => {
    calls.push(String(url));
    return Response.json({ ready: false }, { status: 503 });
  });
  const outcome = await analyze("review", origin, 20, 30);
  assert.equal(outcome.kind, "unavailable");
  assert.ok(calls.length >= 1);
  assert.ok(calls.every((url) => url === `${origin}/health`));
});

test("cancels a readiness wait without submitting an analysis POST", async (context) => {
  const calls: string[] = [];
  context.mock.method(globalThis, "fetch", async (url: RequestInfo | URL, options?: RequestInit) => {
    calls.push(`${options?.method ?? "GET"} ${url}`);
    return new Promise<Response>((resolve, reject) => {
      const abort = () => reject(new DOMException("Aborted", "AbortError"));
      options?.signal?.addEventListener("abort", abort, { once: true });
      if (options?.signal?.aborted) abort();
      else setTimeout(() => resolve(Response.json({ ready: false }, { status: 503 })), 100);
    });
  });
  const controller = new AbortController();
  const pending = analyze("review", origin, 20, 10_000, controller.signal);
  await new Promise((resolve) => setTimeout(resolve, 5));
  controller.abort();
  assert.equal((await pending).kind, "cancelled");
  assert.equal(calls.length, 1);
  assert.ok(calls.every((call) => call.startsWith("GET ") && call.endsWith("/health")));
});

test("cancels an in-flight analysis request and reports cancellation", async (context) => {
  let postStarted!: () => void;
  const started = new Promise<void>((resolve) => { postStarted = resolve; });
  context.mock.method(globalThis, "fetch", async (url: RequestInfo | URL, options?: RequestInit) => {
    if (String(url).endsWith("/health")) return Response.json({ ready: true });
    postStarted();
    return new Promise<Response>((_resolve, reject) => {
      const abort = () => reject(new DOMException("Aborted", "AbortError"));
      options?.signal?.addEventListener("abort", abort, { once: true });
      if (options?.signal?.aborted) abort();
    });
  });
  const controller = new AbortController();
  const pending = analyze("review", origin, 20, 100, controller.signal);
  await started;
  controller.abort();
  assert.equal((await pending).kind, "cancelled");
});

test("stops polling when the API reports a failed model", async (context) => {
  let calls = 0;
  context.mock.method(globalThis, "fetch", async () => {
    calls++;
    return Response.json({ code: "model_unavailable", message: "safe" }, { status: 503 });
  });
  assert.equal((await analyze("review", origin)).kind, "unavailable");
  assert.equal(calls, 1);
});
