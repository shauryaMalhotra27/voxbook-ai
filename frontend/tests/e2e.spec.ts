import path from "node:path";
import { expect, test } from "@playwright/test";

const SCREENSHOTS_DIR = path.resolve(__dirname, "..", "..", "screenshots");

test("VoxBook AI live WebSocket voice console, slot chip booking, handoffs, and admin E2E", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const serverErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("response", (res) => {
    if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
  });

  // 1. Public Showcase Hero
  await page.goto("/");
  await expect(page.getByText("Harborview Dental Care").first()).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "01-landing.png") });

  // 2. Live Voice & Chat Booking Console (WebSocket)
  await page.goto("/assistant");
  await expect(page.getByText("WebSocket Duplex Connected")).toBeVisible({ timeout: 10_000 });
  const input = page.getByPlaceholder(/Type your booking request/);
  await input.fill("Book a teeth cleaning tomorrow afternoon for Clara Davis phone +15550178821");
  await page.getByRole("button", { name: "Send" }).click();

  await expect(page.getByText(/I checked live availability/)).toBeVisible();
  // Click first suggested open slot chip -> triggers instant reservation & VB confirmation card!
  await page.getByRole("button", { name: /Dr\. / }).first().click();
  await expect(page.getByText("Confirmed Booking")).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText(/Download \.ics Calendar Invite/)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "02-voice-studio-confirmed.png") });

  // 3. Operator Admin Console
  await page.goto("/login");
  await page.getByRole("button", { name: /Sign In to Admin/ }).click();
  await page.waitForURL("**/admin");
  await expect(page.getByText("Clinical Voice Operations Overview")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "03-admin-overview.png") });

  await page.goto("/admin/appointments");
  await expect(page.getByText("Clara Davis")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "04-admin-appointments.png") });

  await page.goto("/admin/handoffs");
  await expect(page.getByText("Live Receptionist Escalation Desk")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "05-admin-handoffs.png") });

  await page.goto("/admin/ai-studio");
  await expect(page.getByText("v1.1-clinic-empathetic")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, "06-ai-studio.png") });

  expect(consoleErrors).toEqual([]);
  expect(serverErrors).toEqual([]);
});
