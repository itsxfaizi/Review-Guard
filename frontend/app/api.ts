export const MAX_TEXT = 10_000;
const MAX_BODY = 64_000;
const DEADLINE = 6_000;
const READY_DEADLINE = 120_000;

// Python's str.strip() includes these code points, including U+001C–001F.
const nonWhitespace = /[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/u;

export type Analysis = {
  label: "truthful" | "deceptive";
  score: number;
  limitation: string;
  measurements: {
    characters: number;
    whitespace_delimited_tokens: number;
    exclamation_marks: number;
  };
};

type Failure = "invalid" | "timeout" | "network" | "rate" | "busy" | "unavailable" | "configuration" | "response" | "cancelled";
export type Outcome = { kind: "success"; analysis: Analysis } | { kind: Failure; message: string };

export function validate(text: string, count = Array.from(text).length): string | undefined {
  if (!nonWhitespace.test(text)) return "Enter a review before analyzing.";
  if (count > MAX_TEXT) return "Shorten the review to 10,000 characters or fewer.";
  if (/\p{Surrogate}/u.test(text)) return "Remove any incomplete Unicode characters from the review.";
  if (new TextEncoder().encode(JSON.stringify({ text })).length > MAX_BODY) {
    return "This review exceeds the 64,000-byte request limit. Remove some text or control characters.";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isAnalysis(value: unknown): value is Analysis {
  if (!isRecord(value) || Object.keys(value).length !== 4) return false;
  const { label, score, limitation, measurements } = value;
  return (label === "truthful" || label === "deceptive")
    && typeof score === "number" && Number.isFinite(score)
    && (score > 0) === (label === "deceptive")
    && typeof limitation === "string" && limitation.trim().length > 0
    && isRecord(measurements) && Object.keys(measurements).length === 3
    && ["characters", "whitespace_delimited_tokens", "exclamation_marks"].every((key) => {
      const count = measurements[key];
      return typeof count === "number" && Number.isSafeInteger(count) && count >= 0;
    });
}

export async function analyze(
  text: string,
  base: string | undefined,
  deadline = DEADLINE,
  readyDeadline = READY_DEADLINE,
  signal?: AbortSignal,
  onReady?: () => void,
): Promise<Outcome> {
  const validation = validate(text);
  if (validation) return { kind: "invalid", message: validation };

  let endpoint: URL;
  try {
    endpoint = new URL(base ?? "");
    if (!["http:", "https:"].includes(endpoint.protocol) || endpoint.username || endpoint.password
      || endpoint.search || endpoint.hash || endpoint.pathname !== "/") throw new Error();
    endpoint.pathname = "/api/v1/analyze";
  } catch {
    return { kind: "configuration", message: "Analysis is unavailable because the API address is missing or invalid." };
  }

  if (!await waitUntilReady(endpoint.origin, readyDeadline, signal)) {
    if (signal?.aborted) return { kind: "cancelled", message: "Analysis cancelled." };
    return { kind: "unavailable", message: "The service is still waking or unavailable. Your review is still here; try again shortly." };
  }

  if (signal?.aborted) return { kind: "cancelled", message: "Analysis cancelled." };
  onReady?.();
  const requestSignal = signal ? AbortSignal.any([signal, AbortSignal.timeout(deadline)]) : AbortSignal.timeout(deadline);
  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      body: JSON.stringify({ text }),
      headers: { "Content-Type": "application/json" },
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      signal: requestSignal,
    });
  } catch {
    return signal?.aborted
      ? { kind: "cancelled", message: "Analysis cancelled." }
      : requestSignal.aborted
      ? { kind: "timeout", message: "Analysis timed out. Try again." }
      : { kind: "network", message: "Could not reach the analysis service. Check your connection and try again." };
  }

  if (response.status === 408 || response.status === 504) {
    return { kind: "timeout", message: "Analysis timed out. Try again." };
  }
  if (response.status === 429) {
    return { kind: "rate", message: "Too many requests. Wait a minute before trying again." };
  }
  if (response.status === 400 || response.status === 413) {
    return { kind: "invalid", message: "The service could not accept this review. Check the text and size limits." };
  }

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    if (signal?.aborted) return { kind: "cancelled", message: "Analysis cancelled." };
    if (requestSignal.aborted) return { kind: "timeout", message: "Analysis timed out. Try again." };
  }

  if (response.status === 503) {
    if (isRecord(data) && (data.code === "inference_busy" || data.code === "body_busy")) {
      return { kind: "busy", message: "The analysis service is busy. Wait a moment and try again." };
    }
    return { kind: "unavailable", message: "The analysis model is currently unavailable. Try again later." };
  }
  if (response.status === 200 && isAnalysis(data)) return { kind: "success", analysis: data };
  return { kind: "response", message: "The service returned an unexpected response. Try again." };
}

async function waitUntilReady(origin: string, deadline: number, signal?: AbortSignal): Promise<boolean> {
  const end = Date.now() + deadline;
  let delay = 500;
  while (Date.now() < end && !signal?.aborted) {
    try {
      const health = new URL("/health", origin);
      const response = await fetch(health, {
        method: "GET",
        credentials: "omit",
        cache: "no-store",
        redirect: "error",
        signal: signal
          ? AbortSignal.any([signal, AbortSignal.timeout(Math.min(5_000, Math.max(1, end - Date.now())))])
          : AbortSignal.timeout(Math.min(5_000, Math.max(1, end - Date.now()))),
      });
      if (response.status === 503) {
        const unavailable: unknown = await response.clone().json().catch(() => null);
        if (isRecord(unavailable) && unavailable.code === "model_unavailable") return false;
      }
      if (response.ok) {
        const value: unknown = await response.json();
        if (isRecord(value) && value.ready === true) return true;
      }
    } catch { /* bounded wake/readiness probe; never repeat an analysis POST */ }
    const remaining = end - Date.now();
    if (remaining <= 0) break;
    await abortableDelay(Math.min(delay, remaining), signal);
    delay = Math.min(delay * 2, 5_000);
  }
  return false;
}

function abortableDelay(milliseconds: number, signal?: AbortSignal): Promise<void> {
  if (signal?.aborted) return Promise.resolve();
  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", finish);
      resolve();
    };
    const timer = setTimeout(finish, milliseconds);
    signal?.addEventListener("abort", finish, { once: true });
  });
}
