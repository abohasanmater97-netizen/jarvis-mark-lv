import { existingPlan } from "./existing";
import { test, expect } from "@playwright/test";
test("habits stay offline, safely share a single total, and work in Arabic", async ({
  page,
  context,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T13:00:00Z"));
  await page.setViewportSize({ width: 360, height: 780 });
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "share", {
      value: async (data: ShareData) =>
        sessionStorage.setItem("summary", JSON.stringify(data)),
    }),
  );
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await existingPlan(page);
  await button("Add habit").click();
  await page.getByLabel("Habit name").fill("Private journal");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "1", exact: true })
    .click();
  await button("Save habit").click();
  const checkbox = page.getByRole("checkbox", { name: "Private journal" });
  await checkbox.click();
  await expect(page.getByText("Goal reached", { exact: false })).toBeVisible();
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await expect(checkbox).toBeChecked();
  await button("Progress").click();
  await button("Habits").click();
  await button("Share").click();
  await expect(page.getByRole("dialog")).toContainText("Habit checkmarks · 1");
  await button("Share or copy").click();
  const shared = await page.evaluate(() => sessionStorage.getItem("summary"));
  expect(shared).toContain("Habit checkmarks · 1");
  expect(shared).not.toContain("Private journal");
  await button("Close").click();
  await button("عربي").click();
  await expect(page.locator(".trend")).toContainText("آخر 7 أيام");
  await page.locator("nav button").first().click();
  await expect(page.locator(".habit-card")).toContainText("تحقق الهدف");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await checkbox.click();
  await expect(checkbox).not.toBeChecked();
  await page.locator(".habit-line button.icon").click();
  page.once("dialog", (d) => d.accept());
  await button("أرشفة العادة").click();
  await expect(checkbox).toHaveCount(0);
});
