import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const localChrome = path.join(
  process.env.LOCALAPPDATA || "",
  "ms-playwright",
  "chromium-1248",
  "chrome-win64",
  "chrome.exe",
);

export default defineConfig({
  testDir: "./tests",
  timeout: 45_000,
  retries: 0,
  use: {
    baseURL: "http://localhost:3005",
    viewport: { width: 1440, height: 900 },
    launchOptions: fs.existsSync(localChrome) ? { executablePath: localChrome } : undefined,
  },
});
