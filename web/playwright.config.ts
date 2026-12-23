import { defineConfig, devices } from "@playwright/test";

const database = process.env.TEST_DATABASE_URL ?? "";
const WEB = 3123;
const API = 8123;
const shared = {
  DATABASE_URL: database,
  BETTER_AUTH_URL: `http://localhost:${WEB}`,
  BETTER_AUTH_SECRET: "only-for-browser-tests",
  TOKEN_ENCRYPTION_KEY: "only-for-browser-tests",
  ADMIN_EMAIL: "admin@example.test",
  GMAIL_TEST_USERS: "mira@example.test",
};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  workers: 4,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? "github" : "line",
  timeout: 30_000,
  use: {
    baseURL: `http://localhost:${WEB}`,
    trace: "retain-on-failure",
    // A click on a panel that is still moving makes Playwright scroll, and then it lands beside the panel.
    contextOptions: { reducedMotion: "reduce" },
  },
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    { name: "phone", use: devices["Pixel 7"], testMatch: /search\.spec/ },
    { name: "firefox", use: devices["Desktop Firefox"], testMatch: /search\.spec/ },
    { name: "webkit", use: devices["Desktop Safari"], testMatch: /search\.spec/ },
  ],
  webServer: [
    {
      // Next.js reuses connections. By default the API closes them after 5 seconds, sometimes just as one is reused.
      command: `uv run python -m tests.seed_browser_tests && uv run uvicorn main:app --port ${API} --log-level warning --timeout-keep-alive 120`,
      cwd: "../api",
      url: `http://127.0.0.1:${API}/api/py/health`,
      env: {
        ...shared,
        LLM_MOCK: "1",
        PYTHONUTF8: "1",
        TEST_MIGRATION_DATABASE_URL: process.env.TEST_MIGRATION_DATABASE_URL ?? "",
      },
      reuseExistingServer: false,
    },
    {
      // Built beforehand with LOCAL_API_ORIGIN, because rewrites are fixed at build time.
      command: `npx next start -p ${WEB}`,
      url: `http://localhost:${WEB}/privacy`,
      env: { ...shared, TEST_SIGN_IN: "on" },
      reuseExistingServer: false,
    },
  ],
});
