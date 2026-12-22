import { test, expect } from "@playwright/test";
test("morning readiness, gym alternatives, last lift and PR, manual freeze, weekly summary", async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T07:30:00Z"));
  await page.goto("/");
  await page.getByText("Use standard plan", { exact: true }).click();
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
  await page.getByText("Use standard plan", { exact: true }).click();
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

test("gym skills require warm-up, keep elapsed time across reload, and track PRs by level", async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T10:00:00Z"));
  await page.goto("/");
  await page.getByText("Use standard plan", { exact: true }).click();
  const visit = () =>
    page.getByRole("button", { name: "Skills", exact: true }).click();
  await visit();
  const panel = page.locator(".skill-panel");
  const timer = panel.getByText("Hold timer");
  await expect(timer).toBeDisabled();
  await expect(panel).toContainText("90-Degree Hold");
  for (const check of await panel.getByRole("checkbox").all())
    await check.click();
  const input = page.getByLabel("Hold seconds");
  await input.fill("5");
  await panel.getByText("Save set").click();
  await timer.click();
  await expect(panel).toContainText("Get ready");
  await page.clock.setFixedTime(new Date("2026-12-21T10:00:16Z"));
  await page.reload();
  await visit();
  await panel.getByText("Stop hold").click();
  await expect(input).toHaveValue("13");
  await panel.getByText("Save set").click();
  await expect(panel.locator(".pr")).toHaveText("PR");
  await expect(panel).toContainText("Time target reached");
  await panel.getByText("Undo last").click();
  await expect(panel.locator(".pr")).toHaveCount(0);
  const level = page.getByLabel("Progression level");
  await level.selectOption("1");
  await page.reload();
  await visit();
  await expect(level).toHaveValue("1");
  await expect(panel).toContainText("Best 0s");
  await expect(page.getByText("Start workout", { exact: true })).toBeVisible();
});
test("mobile Human Flag side tracking and Arabic skills library fit narrow screens", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.clock.setFixedTime(new Date("2026-12-24T10:00:00Z"));
  await page.goto("/");
  await page.getByText("Use standard plan", { exact: true }).click();
  await page.getByRole("button", { name: "Training", exact: true }).click();
  const panel = page.locator(".skill-panel");
  await expect(panel).toContainText("L-Sit");
  for (const check of await panel.getByRole("checkbox").all())
    await check.click();
  await page.getByLabel("Hold seconds").fill("9");
  await panel.getByText("Save set").click();
  await panel.getByText("Right · 0s").click();
  await expect(panel).toContainText("Best 0s");
  const fits = () =>
    panel.evaluate(
      (el) =>
        el.scrollWidth <= el.clientWidth &&
        el.getBoundingClientRect().right <= innerWidth &&
        el.getBoundingClientRect().left >= 0,
    );
  expect(await fits()).toBe(true);
  await page.getByText("عربي", { exact: true }).click();
  await expect(panel).toHaveCSS("direction", "rtl");
  await expect(panel).toContainText("اليسار · 9");
  expect(await fits()).toBe(true);
  await panel.getByText("عرض الكل").click();
  await expect(page.locator("dialog .skill-guide")).toHaveCount(5);
  await expect(page.locator("dialog li")).toHaveCount(15);
});

test("exercise guides preview, swap and protect logged sets offline in both languages", async ({
  page,
  context,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T12:00:00Z"));
  await page.setViewportSize({ width: 320, height: 750 });
  await page.goto("/");
  await page.getByText("Use standard plan", { exact: true }).click();
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await page.getByText("Start workout").click();
  const first = page.locator("#exercise-0");
  const info = first.getByRole("button", { name: "More information" });
  const dialog = page.locator("dialog[open]");
  await info.click();
  await expect(dialog).toContainText("Seated chest press machine");
  await expect
    .poll(() =>
      dialog
        .locator(".guide-photo")
        .evaluate((el: HTMLImageElement) => el.naturalWidth),
    )
    .toBeGreaterThan(0);
  await dialog.getByRole("button", { name: /Dumbbell bench press/ }).click();
  await expect(dialog).toContainText("Flat bench + two dumbbells");
  await dialog.getByText("Use this exercise").click();
  await expect(first.getByLabel("Swap")).toHaveValue("1");
  await first.getByLabel("Weight (kg)").fill("5");
  await info.click();
  await dialog
    .getByRole("button", { name: /Standing cable chest press/ })
    .click();
  await expect(dialog.getByText("Use this exercise")).toHaveCount(0);
  await dialog.getByLabel("Close").click();
  await expect(first.getByLabel("Weight (kg)")).toHaveValue("5");
  await page.getByText("عربي", { exact: true }).click();
  await first.getByText("معلومات أكثر").click();
  await expect(dialog).toContainText("مقعد مستوٍ ودمبلان");
  await expect(dialog).toHaveCSS("direction", "rtl");
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
  await dialog.getByLabel("إغلاق").click();
  for (const day of [2, 6]) {
    await page.locator(".week.split button").nth(day).click();
    await first.locator(".guide-open").click();
    await expect(dialog.locator("li")).toHaveCount(2);
    await expect(dialog.locator(".guide-alts")).toHaveCount(0);
    await dialog.getByLabel("إغلاق").click();
  }
  await page.locator(".week.split button").nth(1).click();
  await page.locator(".skill-work .guide-open").click();
  await expect(dialog).toContainText("الوقوف على اليدين");
});
