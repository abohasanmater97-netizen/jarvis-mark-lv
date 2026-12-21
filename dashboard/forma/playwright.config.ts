import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  timeout: 60000,
  use: {
    baseURL: "http://localhost:4187",
    launchOptions: { executablePath: process.env.BROWSER_BIN },
    timezoneId: "Europe/London",
  },
  webServer: {
    command: "npx vite preview --port 4187 --strictPort --bypass-lock",
    url: "http://localhost:4187",
    reuseExistingServer: false,
  },
});
