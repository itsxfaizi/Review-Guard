import { readFile } from "node:fs/promises";
import { expect, test, type Route } from "@playwright/test";

const api = "**/api/v1/analyze";
const review = "The room was quiet!";
const payload = {
  label: "truthful", score: -0.75,
  limitation: "Model estimate based on evaluation on an English hotel-review corpus.",
  measurements: { characters: 19, whitespace_delimited_tokens: 4, exclamation_marks: 1 },
};
const fulfill = (route: Route, status: number, json: unknown) =>
  route.fulfill({ status, json, headers: { "Access-Control-Allow-Origin": route.request().headers().origin ?? "http://localhost:3000" } });

test("keyboard, Unicode boundaries, loading, duplicate guard, success and clear", async ({ page }) => {
  let release!: () => void;
  const pending = new Promise<void>((resolve) => { release = resolve; });
  let calls = 0;
  await page.route("**/health", (route) => route.fulfill({ status: 200, json: { ready: true }, headers: { "Access-Control-Allow-Origin": route.request().headers().origin ?? "http://localhost:3000" } }));
  await page.route(api, async (route) => {
    calls++;
    await pending;
    await fulfill(route, 200, { ...payload, label: "deceptive", score: 0.8 });
  });
  await page.goto("/");
  const input = page.getByRole("textbox", { name: "Review text" });
  const submit = page.getByRole("button", { name: "Analyze review" });
  await page.keyboard.press("Tab");
  await expect(input).toBeFocused();
  expect(await input.evaluate((element) => getComputedStyle(element).outlineStyle)).toBe("solid");
  await page.keyboard.press("Tab");
  await expect(submit).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("form").getByRole("alert")).toContainText("Enter a review");
  await expect(input).toBeFocused();
  await input.fill("🙂".repeat(10_001));
  await expect(page.locator("#count")).toHaveText("10,001 / 10,000 characters");
  await submit.click();
  await expect(page.locator("form").getByRole("alert")).toContainText("10,000 characters or fewer");
  await input.fill("🙂".repeat(10_000));
  await submit.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("status")).toContainText("Analyzing your review");
  const loadingButton = page.getByRole("button", { name: "Analyzing…" });
  await expect(loadingButton).toBeDisabled();
  await expect(loadingButton).toBeFocused();
  await page.keyboard.press("Enter");
  await page.locator("form").evaluate((form: HTMLFormElement) => form.requestSubmit());
  release();
  await expect(page.getByRole("status")).toContainText("Resembles deceptive examples");
  await expect(submit).toBeFocused();
  expect(calls).toBe(1);
  await page.getByText("Model score", { exact: true }).click();
  await expect(page.getByText("0.800000")).toBeVisible();
  await page.getByRole("button", { name: "Clear" }).click();
  await expect(input).toHaveValue("");
  await expect(input).toBeFocused();
  await expect(page.getByRole("status")).toContainText("Your result will appear here");
});

test("errors preserve input and allow retry", async ({ page }) => {
  const failures = [
    [400, "invalid_request", "could not accept"],
    [408, "body_timeout", "timed out"],
    [413, "body_too_large", "could not accept"],
    [415, "unsupported_media_type", "unexpected response"],
    [429, "rate_limited", "Too many requests"],
    [503, "body_busy", "service is busy"],
    [503, "inference_busy", "service is busy"],
    [503, "model_unavailable", "model is currently unavailable"],
    [504, "inference_timeout", "timed out"],
    [0, "", "Could not reach"],
  ] as const;
  let index = 0;
  await page.route("**/health", (route) => route.fulfill({ status: 200, json: { ready: true }, headers: { "Access-Control-Allow-Origin": route.request().headers().origin ?? "http://localhost:3000" } }));
  await page.route(api, async (route) => {
    const failure = failures[index];
    if (!failure) return fulfill(route, 200, payload);
    if (failure[0] === 0) return route.abort("failed");
    await fulfill(route, failure[0], { code: failure[1], message: "private error detail" });
  });
  await page.goto("/");
  const input = page.getByRole("textbox", { name: "Review text" });
  await input.fill(review);
  const submit = page.getByRole("button", { name: /^(Analyze review|Retry analysis)$/ });
  const error = page.locator("form").getByRole("alert");
  for (const [, , message] of failures) {
    await submit.click();
    await expect(error).toContainText(message);
    await expect(error).not.toContainText("private error detail");
    await expect(page.getByRole("status")).toBeEmpty();
    await expect(input).toHaveValue(review);
    index++;
  }
  await submit.click();
  await expect(page.getByRole("status")).toContainText("Resembles truthful examples");
});

test("browser deadline retains the review", async ({ page }) => {
  await page.route("**/health", (route) => route.fulfill({ status: 200, json: { ready: true }, headers: { "Access-Control-Allow-Origin": route.request().headers().origin ?? "http://localhost:3000" } }));
  await page.route(api, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 6_100));
    await route.abort().catch(() => undefined);
  });
  await page.goto("/");
  const input = page.getByRole("textbox");
  await input.fill(review);
  await page.getByRole("button", { name: "Analyze review" }).click();
  await expect(page.locator("form").getByRole("alert")).toContainText("Analysis timed out", { timeout: 8_000 });
  await expect(input).toHaveValue(review);
});

test("cancelling wake preserves text and a manual retry submits once", async ({ page }) => {
  let healthCalls = 0;
  let postCalls = 0;
  await page.route("**/health", (route) => {
    healthCalls++;
    return route.fulfill({
      status: healthCalls === 1 ? 503 : 200,
      json: healthCalls === 1 ? { ready: false } : { ready: true },
    });
  });
  await page.route(api, async (route) => {
    postCalls++;
    await fulfill(route, 200, payload);
  });
  await page.goto("/");
  const input = page.getByRole("textbox", { name: "Review text" });
  await input.fill(review);
  await page.getByRole("button", { name: "Analyze review" }).click();
  await expect(page.getByText("Waiting for the analysis service to wake…")).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("button", { name: "Analyze review" })).toBeEnabled();
  await expect(input).toHaveValue(review);
  expect(postCalls).toBe(0);
  await page.getByRole("button", { name: "Analyze review" }).click();
  await expect(page.getByRole("status")).toContainText("Resembles truthful examples");
  expect(postCalls).toBe(1);
  expect(healthCalls).toBeGreaterThanOrEqual(2);
});

test("delayed readiness preserves the review and submits once after ready", async ({ page }) => {
  let healthCalls = 0;
  let postCalls = 0;
  await page.route("**/health", (route) => {
    healthCalls++;
    const ready = healthCalls >= 3;
    return route.fulfill({ status: ready ? 200 : 503, json: { ready } });
  });
  await page.route(api, async (route) => {
    postCalls++;
    await fulfill(route, 200, payload);
  });
  await page.goto("/");
  const input = page.getByRole("textbox", { name: "Review text" });
  await input.fill(review);
  await page.getByRole("button", { name: "Analyze review" }).click();
  await expect(page.getByText("Waiting for the analysis service to wake…")).toBeVisible();
  await expect(page.getByRole("status")).toContainText("Resembles truthful examples", { timeout: 10_000 });
  await expect(input).toHaveValue(review);
  expect(healthCalls).toBe(3);
  expect(postCalls).toBe(1);
});

for (const width of [390, 1440]) {
  test(`real FastAPI, privacy and layout at ${width}px`, async ({ page }, info) => {
    test.skip(process.env.REVIEWGUARD_E2E_REAL !== "1", "Requires the local model-loaded API");
    await page.setViewportSize({ width, height: 920 });
    const marker = `reviewguard-private-${width}-${Date.now()}`;
    const text = `${review} ${marker} <script>alert(1)</script> 🙂`;
    const outbound: { url: string; body: string | null }[] = [];
    const consoleMessages: string[] = [];
    page.on("request", (request) => outbound.push({ url: request.url(), body: request.postData() }));
    page.on("console", (message) => consoleMessages.push(message.text()));
    await page.addInitScript(() => {
      const metrics = { lcp: null as number | null, cls: null as number | null };
      Object.assign(window, { reviewGuardLab: metrics });
      const supported = PerformanceObserver.supportedEntryTypes;
      if (supported.includes("largest-contentful-paint")) {
        new PerformanceObserver((list) => {
          metrics.lcp = list.getEntries().at(-1)?.startTime ?? metrics.lcp;
        }).observe({ type: "largest-contentful-paint", buffered: true });
      }
      if (supported.includes("layout-shift")) {
        metrics.cls = 0;
        let first = 0;
        let previous = 0;
        let sum = 0;
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries() as (PerformanceEntry & { hadRecentInput: boolean; value: number })[]) {
            if (entry.hadRecentInput) continue;
            const time = entry.startTime;
            if (time - first > 5000 || time - previous > 1000 || sum === 0) {
              first = time;
              sum = 0;
            }
            previous = time;
            sum += entry.value;
            metrics.cls = Math.max(metrics.cls ?? 0, sum);
          }
        }).observe({ type: "layout-shift", buffered: true });
      }
    });
    const documentResponse = await page.goto("/");
    expect(documentResponse?.headers()["x-content-type-options"]).toBe("nosniff");
    expect(documentResponse?.headers()["referrer-policy"]).toBe("no-referrer");
    expect(documentResponse?.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
    await page.screenshot({ path: info.outputPath(`reviewguard-${width}-idle.png`), fullPage: true });
    const input = page.getByRole("textbox");
    await input.fill(text);
    const result = page.waitForResponse((response) =>
      response.request().method() === "POST" && response.url().endsWith("/api/v1/analyze"),
    );
    const submit = page.getByRole("button", { name: "Analyze review" });
    await submit.evaluate((element) => {
      element.addEventListener("click", () => {
        const started = performance.now();
        requestAnimationFrame(() => requestAnimationFrame(() => {
          Object.assign(window, { reviewGuardClickToFrame: performance.now() - started });
        }));
      }, { once: true });
    });
    await submit.click();
    const response = await result;
    expect(new URL(response.url()).origin).toBe(process.env.NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN);
    expect(response.status(), "The model-loaded analysis request must return HTTP 200").toBe(200);
    expect(response.headers()["x-content-type-options"]).toBe("nosniff");
    expect(response.headers()["cache-control"]).toBe("no-store");
    const responseText = await response.text();
    expect(responseText).not.toContain(marker);
    const actual = JSON.parse(responseText);
    await expect(page.getByRole("status")).toContainText(
      actual.label === "deceptive" ? "Resembles deceptive examples" : "Resembles truthful examples",
    );
    await page.getByText("Model score", { exact: true }).click();
    await expect(page.getByText(actual.score.toPrecision(6), { exact: true })).toBeVisible();
    const layout = await page.evaluate(() => {
      const form = document.querySelector("form")!.getBoundingClientRect();
      const result = document.querySelector(".result-panel")!.getBoundingClientRect();
      return { fits: document.documentElement.scrollWidth === innerWidth, sideBySide: result.left > form.right };
    });
    expect(layout).toEqual({ fits: true, sideBySide: width === 1440 });
    const origins = new Set([new URL(page.url()).origin, new URL(response.url()).origin]);
    expect(outbound.every(({ url }) => origins.has(new URL(url).origin))).toBe(true);
    const captured = outbound.filter(({ url, body }) => url.includes(marker) || body?.includes(marker));
    expect(captured).toEqual([{ url: response.url(), body: JSON.stringify({ text }) }]);
    expect(consoleMessages.join("\n")).not.toContain(marker);
    expect(await page.evaluate(() => JSON.stringify([localStorage, sessionStorage, document.cookie])))
      .not.toContain(marker);
    await page.locator(".result-panel").screenshot({
      path: info.outputPath(`reviewguard-${width}-result.png`),
    });
    const axePath = process.env.REVIEWGUARD_AXE_SOURCE;
    if (axePath) {
      await page.addScriptTag({ content: await readFile(axePath, "utf8") });
      const violations = await page.evaluate(async () => {
        const axe = (window as unknown as {
          axe: { run: (options: unknown) => Promise<{ violations: { id: string; impact: string }[] }> };
        }).axe;
        const result = await axe.run({ runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] } });
        return result.violations.map(({ id, impact }) => ({ id, impact }));
      });
      await info.attach("axe", { body: JSON.stringify(violations), contentType: "application/json" });
      expect(violations.filter(({ impact }) => impact === "critical" || impact === "serious")).toEqual([]);
    }
    const lab = await page.evaluate(() => {
      const { lcp, cls } = (window as unknown as {
        reviewGuardLab: { lcp: number | null; cls: number | null };
      }).reviewGuardLab;
      const clickToFrame = (window as unknown as { reviewGuardClickToFrame?: number }).reviewGuardClickToFrame;
      const resources = performance.getEntriesByType("resource") as PerformanceResourceTiming[];
      const assets = resources.filter((resource) => {
        const url = new URL(resource.name);
        return url.origin === location.origin && url.pathname.startsWith("/_next/static/");
      });
      return {
        lcp, cls, viewport: innerWidth, clickToFrame: clickToFrame ?? null,
        staticTransferBytes: assets.reduce((total, asset) => total + asset.transferSize, 0),
      };
    });
    console.log("ReviewGuard browser lab", JSON.stringify(lab));
    if (lab.lcp !== null) expect(lab.lcp).toBeLessThanOrEqual(2500);
    if (lab.cls !== null) expect(lab.cls).toBeLessThanOrEqual(0.1);
    await page.setViewportSize({ width: 320, height: 720 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
    await page.reload();
    await expect(input).toHaveValue("");
  });
}
