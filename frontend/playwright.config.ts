import { defineConfig } from "@playwright/test";

/** Starts its own API and web server on separate ports with a separate database. The API address is fixed at build time: API_URL=http://localhost:8100 npm run build */
const db = process.env.E2E_DATABASE_URL;
if (!db) throw new Error("Set E2E_DATABASE_URL to an empty PostgreSQL database reserved for these tests.");
const env = { ...process.env, FI_DATABASE_URL: db, FI_ALLOWED_ORIGINS: "http://localhost:3100", FI_SCHEDULER_ENABLED: "false", FI_AI_PROVIDER: "none" } as Record<string, string>;

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  fullyParallel: true,
  workers: 3,
  use: { baseURL: "http://localhost:3100", locale: "en-GB" },
  webServer: [
    { command: "uv run --no-sync alembic upgrade head && uv run --no-sync uvicorn app.main:app --port 8100", cwd: "../backend", url: "http://localhost:8100/api/health", env },
    { command: "npm run start", url: "http://localhost:3100/login", env: { ...process.env, PORT: "3100", API_URL: "http://localhost:8100" } as Record<string, string> },
  ],
});
