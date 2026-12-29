import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const python = resolve("..", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
process.env.PHISLENS_E2E_OCR_DB ??= join(mkdtempSync(join(tmpdir(), "phislens-e2e-")), "sessions.sqlite3");

export default defineConfig({
  testDir: "./e2e",
  timeout: 180_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: [["list"], ["json", { outputFile: "test-results/e2e-results.json" }]],
  use: {
    baseURL: "http://127.0.0.1:4322",
    browserName: "chromium",
    headless: true,
    screenshot: "only-on-failure",
    trace: "off",
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn backend.main:app --host 127.0.0.1 --port 8001`,
      cwd: "..",
      url: "http://127.0.0.1:8001/api/v1/health",
      env: {
        PHISLENS_MODEL_ID: "RF-012", PHISLENS_ALLOWED_ORIGINS: "http://127.0.0.1:4322",
        PHISLENS_OCR_DB: process.env.PHISLENS_E2E_OCR_DB, PYTHONDONTWRITEBYTECODE: "1",
        PHISLENS_DNS_ENABLED: "false", PHISLENS_SAFE_BROWSING_ENABLED: "false", PHISLENS_TRUSTED_DOMAINS: "example.com",
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "node node_modules/astro/astro.js dev --host 127.0.0.1 --port 4322",
      url: "http://127.0.0.1:4322",
      env: { PUBLIC_API_URL: "http://127.0.0.1:8001" },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
