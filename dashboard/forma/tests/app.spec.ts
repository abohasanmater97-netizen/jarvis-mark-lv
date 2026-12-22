import { existingPlan } from "./existing";
import { test, expect } from "@playwright/test";
test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-12-21T13:00:00Z"));
  await page.goto("/");
  await existingPlan(page);
});
test("timeline, guided session, food, water and offline persistence", async ({
  page,
  context,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (c) => {
    if (c.type() === "error") errors.push(c.text());
  });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(page.locator(".mode")).toContainText("Holiday mode");
  await page.getByLabel("Schedule mode").selectOption("school");
  await expect(page.getByText("08:10")).toBeVisible();
  await page.getByRole("checkbox", { name: "Wake up" }).click();
  await button("View all").click();
  await button("Change subject").first().click();
  await button("Physics").click();
  await expect(page.getByText("GCSE revision · Physics")).toBeVisible();
  await button("Overview").click();
  await button("+250 ml").click();
  await button("Custom amount").click();
  await page.getByLabel("Amount (ml)").fill("750");
  await button("Save").click();
  await expect(page.locator(".hydration .metric")).toHaveText("1.0 L");
  await button("Log meal").click();
  await button("Tuna wrap").click();
  await button("Save").click();
  await expect(page.locator(".food-stats")).toContainText("420");
  await button("Start workout").click();
  await page.getByLabel("Weight (kg)").fill("5");
  await button("Rest 75s").click();
  await expect(page.getByRole("button", { name: /Stop \d+s/ })).toBeVisible();
  for (let i = 0; i < 8; i++) await button("Done").click();
  await expect(page.getByText("Session logged ✓")).toBeVisible();
  await expect(page.locator(".metric")).toHaveText("1");
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole("checkbox", { name: "Wake up" })).toBeChecked();
  await expect(page.locator(".food-stats")).toContainText("420");
  await expect(page.locator(".hydration .metric")).toHaveText("1.0 L");
  await button("Session complete").click();
  await page.getByRole("button", { name: /Chest press/ }).click();
  await expect(page.getByLabel("Weight (kg)")).toHaveValue("5");
  await button("Settings").click();
  await page
    .locator("input[type=file]")
    .first()
    .setInputFiles({
      name: "dates.ics",
      mimeType: "text/calendar",
      buffer: Buffer.from(
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20270203\r\nSUMMARY:INSET\r\nEND:VEVENT\r\nEND:VCALENDAR",
      ),
    });
  await expect(page.getByText("1 imported dates")).toBeVisible();
  expect(errors).toEqual([]);
});
test("photo backup and validated restore with no uploads", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (r) => {
    if (r.method() !== "GET" || !r.url().startsWith("http://localhost:4187/"))
      requests.push(r.url());
  });
  await page.getByText("Progress", { exact: true }).click();
  await page.getByText("New check-in").click();
  await page
    .locator("dialog input[type=file]")
    .first()
    .setInputFiles("public/icon-192.png");
  await expect(page.locator("dialog img")).toHaveCount(1);
  await page.locator("textarea").fill("Feeling stronger");
  await page.getByText("Save check-in").click();
  await expect(page.locator("dialog")).toHaveCount(0);
  await expect(page.getByText("Feeling stronger")).toBeVisible();
  await page.getByText("Settings", { exact: true }).click();
  const [backup] = await Promise.all([
    page.waitForEvent("download"),
    page.getByText("Export JSON").click(),
  ]);
  await page.getByText("Progress", { exact: true }).click();
  page.on("dialog", (d) => d.accept());
  await page.getByText("Delete", { exact: true }).click();
  await expect(page.getByText("Feeling stronger")).toHaveCount(0);
  await page.getByText("Settings", { exact: true }).click();
  await page
    .locator("input[type=file]")
    .last()
    .setInputFiles(await backup.path());
  await page.getByText("Overview", { exact: true }).waitFor();
  await expect(page.locator(".hero")).toBeVisible();
  await page.getByText("Progress", { exact: true }).click();
  await expect(page.getByText("Feeling stronger")).toBeVisible();
  await expect(page.locator("main img")).toHaveCount(1);
  expect(requests).toEqual([]);
});
test("all main views fit desktop, tablet and mobile in both directions", async ({
  page,
}) => {
  for (const width of [1440, 1024, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 820 });
    for (const lang of ["EN", "عربي"]) {
      await page.getByRole("button", { name: lang, exact: true }).click();
      await expect(page.locator("html")).toHaveAttribute(
        "dir",
        lang === "EN" ? "ltr" : "rtl",
      );
      for (const link of await page.locator("nav button").all()) {
        await link.click();
        const size = await page.evaluate(
          () => document.documentElement.scrollWidth,
        );
        expect
          .soft(size, lang + " " + width + " " + (await link.textContent()))
          .toBeLessThanOrEqual(width);
        if (await page.locator(".home").count()) {
          const ring = await page.locator(".water-ring").boundingBox();
          await expect(page.locator(".water-ring")).toHaveText("0%");
          const a = await page.locator(".hero").boundingBox(),
            b = await page.locator(".hydration").boundingBox(),
            c = await page.locator(".timeline").boundingBox();
          expect(
            ring &&
              b &&
              c &&
              ring.x >= b.x &&
              ring.y >= b.y &&
              ring.x + ring.width <= b.x + b.width &&
              ring.y + ring.height <= b.y + b.height &&
              (ring.y + ring.height <= c.y ||
                ring.x >= c.x + c.width ||
                ring.x + ring.width <= c.x),
          ).toBeTruthy();
          expect(
            a &&
              b &&
              c &&
              (b.x + b.width <= a.x + 1 ||
                a.x + a.width <= b.x + 1 ||
                (a.y + a.height <= b.y + 1 && b.y + b.height <= c.y + 1)),
          ).toBeTruthy();
        }
      }
    }
  }
});
test("monthly prompt, comparison, local day reset and missed streak", async ({
  page,
}) => {
  await page.getByText("Progress", { exact: true }).click();
  await page.getByText("New check-in").click();
  await page.locator("textarea").fill("First month");
  await page.getByText("Save check-in").click();
  await expect(page.locator("dialog")).toHaveCount(0);
  await expect(page.getByText("First month")).toBeVisible();
  await page.getByText("Overview", { exact: true }).click();
  await page.getByRole("checkbox", { name: "Upper Body A" }).click();
  await page.clock.setFixedTime(new Date("2026-12-22T10:00:00Z"));
  await page.reload();
  await expect(page.locator(".side-stack .metric")).toHaveText("1");
  await page.clock.setFixedTime(new Date("2027-01-19T10:00:00Z"));
  await page.reload();
  await expect(page.locator(".side-stack .metric")).toHaveText("0");
  await expect(page.locator(".tools i")).toHaveCount(0);
  await page.clock.setFixedTime(new Date("2027-01-20T10:00:00Z"));
  await page.reload();
  await expect(page.locator(".tools i")).toHaveCount(1);
  await page.getByText("Progress", { exact: true }).click();
  await page.getByText("New check-in").click();
  await page.locator("textarea").fill("Next month");
  await page.getByText("Save check-in").click();
  await expect(page.locator("dialog")).toHaveCount(0);
  await expect(page.getByText("First month")).toBeVisible();
  await expect(page.getByText("Next month")).toBeVisible();
});
