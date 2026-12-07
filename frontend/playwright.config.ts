import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type PlaywrightTestConfig } from "@playwright/test";

const root = fileURLToPath(new URL("../", import.meta.url));
const frontendPort = process.env.REVIEWGUARD_E2E_PORT ?? "3000";
const frontend = `http://127.0.0.1:${frontendPort}`;
const api = process.env.REVIEWGUARD_API_ORIGIN ?? "http://127.0.0.1:8001";
const browserName = process.env.REVIEWGUARD_BROWSER ?? "chromium";
if (browserName !== "chromium" && browserName !== "firefox" && browserName !== "webkit") {
  throw new Error("REVIEWGUARD_BROWSER must be chromium, firefox, or webkit.");
}
const webServer: PlaywrightTestConfig["webServer"] = [
  { command: `next start --hostname 127.0.0.1 --port ${frontendPort}`, url: frontend },
];

if (process.env.REVIEWGUARD_E2E_REAL === "1") {
  if (process.env.NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN !== api) {
    throw new Error(`Set NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN=${api} before building and running real-API tests.`);
  }
  if (process.env.REVIEWGUARD_E2E_EXTERNAL_API !== "1") webServer.push({
    command: ".venv/bin/python -m uvicorn reviewguard.api:app --host 127.0.0.1 --port 8001 --workers 1 --no-proxy-headers --no-access-log",
    cwd: root,
    env: {
      PYTHONPATH: resolve(root, "artifacts/api-deps"),
      REVIEWGUARD_ORIGINS: frontend,
      REVIEWGUARD_BUNDLE: resolve(root, "artifacts/serving/linear-svm-char-v1"),
    },
    url: `${api}/health`,
    reuseExistingServer: false,
    timeout: 20_000,
  });
}

export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  workers: 1,
  use: { baseURL: frontend, browserName },
  webServer,
});
