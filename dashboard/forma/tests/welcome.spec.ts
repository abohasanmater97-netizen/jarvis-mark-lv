import { existingPlan } from "./existing";
import { test, expect } from "@playwright/test";
test("a new visitor can set working hours, mix sessions, skip photos and open the plan offline", async ({
  page,
  context,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T08:00:00Z"));
  await page.setViewportSize({ width: 320, height: 740 });
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "share", {
      value: async (data: ShareData) =>
        sessionStorage.setItem("share", JSON.stringify(data)),
    }),
  );
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Share Forma");
  const shared = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("share")!),
  );
  expect(shared.url).toBe("https://forma-daily.ribbedimage7.chatgpt.site/");
  await click("Build my plan");
  await page.getByLabel("First name or nickname").fill("Sam");
  await page.getByLabel("Weekdays").selectOption("work");
  await page.getByLabel("Training time").fill("11:00");
  await expect(page.getByRole("alert")).toBeVisible();
  await page.getByLabel("Training time").fill("18:10");
  await click("Continue");
  await page.getByLabel("Tuesday").selectOption("football");
  await page.getByLabel("Friday").selectOption("gym");
  await click("Continue");
  await click("Stay organised");
  await click("Move more");
  await page.getByLabel("Time per habit").selectOption("5");
  await page.getByLabel("Days each week").selectOption("4");
  await page.getByLabel("When do you have time?").selectOption("morning");
  await expect(page.locator(".welcome-preview")).toContainText(
    "Plan my work priorities · 5 min",
  );
  await expect(page.locator(".welcome-preview")).toContainText(
    "Practise ball control",
  );
  await click("Continue");
  await page.getByText("Preview today's schedule").click();
  await expect(page.locator("details")).toContainText(
    "Plan my work priorities",
  );
  await click("Skip photos & start");
  await expect(page.locator("h1")).toContainText("Sam");
  await expect(page.locator(".hero")).toContainText("Home strength");
  await click("Schedule");
  await expect(page.locator(".timeline")).toContainText("Work");
  await expect(page.locator(".timeline")).toContainText("18:10");
  await expect(page.locator(".timeline")).not.toContainText("GCSE");
  await page
    .locator(".timeline")
    .getByRole("checkbox", { name: /Plan my work priorities/ })
    .click();
  await click("Overview");
  await expect(
    page
      .locator(".habit-card")
      .getByRole("checkbox", { name: /Plan my work priorities/ }),
  ).toBeChecked();
  await expect(page.locator(".habit-card")).toContainText("1 / 4");
  await click("Training");
  await expect(page.locator(".week.split button").nth(1)).toContainText(
    "Pitch session",
  );
  await expect(page.locator(".week.split button").nth(4)).toContainText(
    "Full body",
  );
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await expect(page.locator(".hero")).toContainText("Home strength");
  await expect(page.getByText("Build my plan")).toHaveCount(0);
});
test("Arabic setup, optional photo stays in local history and off the network", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 760 });
  await page.goto("/");
  await page.getByRole("button", { name: "عربي", exact: true }).click();
  await page.getByText("أنشئ خطتي").click();
  const next = page.getByRole("button", { name: "متابعة", exact: true });
  await page.getByLabel("أيام الأسبوع").selectOption("flex");
  await next.click();
  await next.click();
  await page.getByRole("button", { name: "التعلّم", exact: true }).click();
  await expect(page.locator(".welcome-preview")).toContainText("اقرأ كتابًا");
  await next.click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  const posts: string[] = [];
  page.on("request", (r) => {
    if (r.method() !== "GET") posts.push(r.method());
  });
  await page
    .locator("input[type=file]")
    .first()
    .setInputFiles("public/strength.webp");
  await page.getByText("احفظ خطتي").click();
  await expect(page.locator(".hero")).toBeVisible();
  expect(
    await page.evaluate(() => localStorage.getItem("forma.state.v1")),
  ).not.toContain("data:image");
  await page.locator("nav button").nth(4).click();
  await expect(
    page.locator('img[src^="data:image/jpeg"]').first(),
  ).toBeVisible();
  expect(posts).toEqual([]);
});

test("existing profiles can finish setup without resetting logs or relabelling old sessions", async ({
  page,
}) => {
  await page.clock.setFixedTime(new Date("2026-12-21T08:00:00Z"));
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await existingPlan(page);
  await page.getByText("+250 ml").click();
  await page.evaluate(() => {
    const k = "forma.state.v1";
    const s = JSON.parse(localStorage.getItem(k)!);
    delete s.settings.welcomed;
    delete s.settings.setupAnswered;
    s.settings.name = "Existing";
    localStorage.setItem(k, JSON.stringify(s));
  });
  await page.reload();
  await expect(page.locator("body")).not.toContainText("Year 11");
  await page.getByText("Personalise my plan", { exact: true }).click();
  await expect(page.getByLabel("First name or nickname")).toHaveValue(
    "Existing",
  );
  await click("Continue");
  await click("Home");
  await click("Continue");
  await click("Continue");
  await expect(page.locator("input[capture=user]")).toHaveCount(2);
  await expect(page.getByText(/starts tomorrow/)).toBeVisible();
  await click("Save profile");
  await page.reload();
  await expect(page.locator(".hero")).toContainText("Upper Body A");
  await expect(page.locator(".hydration .metric")).toHaveText("0.25 L");
  await click("Training");
  await expect(page.locator(".week.split button").nth(2)).toContainText(
    "Home strength",
  );
  await click("Settings");
  await page.getByText("Personalise my plan", { exact: true }).click();
  await click("Cancel");
  await expect(page.locator(".shell")).toBeVisible();
});
