import { test, expect } from "@playwright/test";
test("morning readiness, gym alternatives, last lift and PR, manual freeze, weekly summary", async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T07:30:00Z"));
  await page.goto("/");
  await expect(page.locator("h1")).toContainText("Good morning");
  await page.getByLabel("Sleep (h)").fill("6");
  await page.getByRole("button", { name: "Energy 2" }).click();
  await expect(page.getByText(/Take it easy/)).toBeVisible();
  await page.reload();
  await expect(page.locator(".readiness")).toHaveCount(0);
  await page.getByText("Start workout").click();
  await page.getByLabel("Swap").selectOption("1");
  await expect(page.locator(".exercise.open")).toContainText(
    "Dumbbell bench press",
  );
  await page.getByLabel("Swap").selectOption("0");
  await page.getByLabel("Weight (kg)").fill("5");
  await page.getByLabel("Reps", { exact: true }).fill("9");
  await page.getByText("Done", { exact: true }).click();
  await page.clock.setFixedTime(new Date("2026-12-28T19:30:00Z"));
  await page.reload();
  await expect(page.locator("h1")).toContainText("Good evening");
  await page.getByText("Start workout").click();
  await expect(page.getByText("Last session · 5 kg × 9")).toBeVisible();
  await page.getByLabel("Weight (kg)").fill("5");
  await page.getByLabel("Reps", { exact: true }).fill("10");
  await page.getByText("Done", { exact: true }).click();
  await expect(page.locator(".pr")).toHaveText("PR");
  await page.locator(".freeze").click();
  await page.getByText("Use freeze").click();
  await expect(page.locator(".freeze")).toContainText("0/1");
  await page.getByText("Weekly summary").click();
  await expect(page.locator("dialog")).toContainText("Personal records1");
});
test("focus survives navigation, reload and break with exactly one completion", async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T12:00:00Z"));
  await page.goto("/");
  await page.getByText("View all").click();
  await page.getByText("Focus timer").first().click();
  await page.getByText("25/5").click();
  await page.getByLabel("Pause").click();
  await page.getByLabel("Resume").click();
  await page.clock.setFixedTime(new Date("2026-12-21T12:26:00Z"));
  await page.reload();
  await page.getByRole("button", { name: "Schedule", exact: true }).click();
  await expect(page.getByText("Focused today · 25 min")).toBeVisible();
  await expect(page.getByText(/Break 04:00/)).toBeVisible();
  await page.clock.setFixedTime(new Date("2026-12-21T12:31:00Z"));
  await page.reload();
  await page.getByRole("button", { name: "Schedule", exact: true }).click();
  await expect(page.getByText("Focused today · 25 min")).toBeVisible();
  await page.getByText("عربي").click();
  await expect(page.locator(".timeline")).toContainText("مراجعة GCSE");
});
