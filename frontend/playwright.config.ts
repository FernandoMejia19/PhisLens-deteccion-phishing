import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";

const python = resolve("..", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");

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
      env: { PHISLENS_MODEL_ID: "RF-012", PHISLENS_ALLOWED_ORIGINS: "http://127.0.0.1:4322" },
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
