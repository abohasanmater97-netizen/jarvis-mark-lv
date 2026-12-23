import { test, expect } from "@playwright/test";
import { existingPlan } from "./existing";

test("edit, repeat and restore a schedule on a phone without losing checks", async ({
  page,
  context,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T13:00:00Z"));
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/");
  await existingPlan(page);
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const timeline = page.locator(".timeline");
  await page.getByRole("checkbox", { name: "Wake up" }).click();
  await click("Edit schedule");
  const fits = () =>
    page
      .locator("dialog")
      .evaluate(
        (el) =>
          el.scrollWidth <= el.clientWidth &&
          el.querySelector(".schedule-fields")!.scrollWidth <=
            el.querySelector(".schedule-fields")!.clientWidth,
      );
  expect(await fits()).toBe(true);
  await page.getByLabel("Time for Wake up").fill("07:15");
  await click("Hide Free time");
  await click("Add activity");
  await page.getByLabel("New activity", { exact: true }).fill("Walk the dog");
  await page.getByLabel("Time for New activity").fill("07:30");
  await click("Save changes");
  await expect(timeline.locator("time").nth(1)).toHaveText("07:30");
  await expect(
    timeline.getByRole("checkbox", { name: "Wake up" }),
  ).toBeChecked();
  await click("View all");
  await expect(timeline).not.toContainText("Free time");
  await click("Edit schedule");
  await page.getByLabel("Apply changes to").selectOption("weekly");
  await page.getByLabel("Time for Wake up").fill("06:50");
  await click("Save changes");
  await expect(timeline).toContainText("06:50");
  await click("Next day");
  await expect(timeline).toContainText("07:15");
  await expect(timeline).toContainText("Walk the dog");
  await click("Edit schedule");
  await page.getByLabel("Apply changes to").selectOption("once");
  await page.getByLabel("Name of Walk the dog").fill("Run");
  await click("Save changes");
  await expect(timeline).toContainText("Run");
  await click("Next day");
  await expect(timeline).toContainText("Walk the dog");
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await expect(timeline).toContainText("06:50");
  await click("عربي");
  await click("تعديل الجدول");
  expect(await fits()).toBe(true);
  await page.getByLabel("وقت الاستيقاظ", { exact: true }).fill("06:20");
  await click("حفظ التعديلات");
  await expect(timeline).toContainText("06:20");
  await click("EN");
  await click("Edit schedule");
  page.once("dialog", (d) => d.accept());
  await click("Restore original schedule");
  await expect(timeline).not.toContainText("Walk the dog");
  await expect(
    timeline.getByRole("checkbox", { name: "Wake up" }),
  ).toBeChecked();
  await click("View all");
  await click("Weekly routine");
  await expect(page.getByLabel("Weekdays")).toBeVisible();
});
