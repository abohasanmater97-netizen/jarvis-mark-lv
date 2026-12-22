import { existingPlan } from "./existing";
import { test, expect, type Page } from "@playwright/test";
import type { Row } from "../src/replica.ts";

test("two clients sign in, receive realtime changes, survive offline edits and isolate sign-out", async ({
  browser,
}) => {
  const devices = await Promise.all([
    browser.newContext({
      baseURL: "http://localhost:4187",
      serviceWorkers: "block",
    }),
    browser.newContext({
      baseURL: "http://localhost:4187",
      serviceWorkers: "block",
      viewport: { width: 390, height: 844 },
    }),
  ]);
  const url = "https://forma-test.supabase.co",
    key = "sb_publishable_simulated_test_only";
  const id = "10000000-0000-4000-8000-000000000000",
    email = "test@example.test";
  const user = {
    email,
    id,
    role: "authenticated",
    aud: "authenticated",
    app_metadata: {},
    user_metadata: {},
  };
  const jwt = [
    '{"alg":"none"}',
    JSON.stringify({ sub: id, exp: Math.floor(Date.now() / 1000) + 3600 }),
    "fixture",
  ]
    .map((s) => Buffer.from(s).toString("base64url"))
    .join(".");
  const db: Record<string, Row[]> = {};
  const broadcast = new Set<(table: string, r: Row) => void>();
  const errors: string[] = [];
  async function device(n: number) {
    const context = devices[n];
    await context.addInitScript(
      ({ url, key }) =>
        localStorage.setItem("forma.project", JSON.stringify({ url, key })),
      { url, key },
    );
    await context.route(
      /^https:\/\/[a-z0-9-]+\.supabase\.co\//,
      async (route) => {
        const req = route.request(),
          path = new URL(req.url()).pathname;
        const reply = (body: unknown) =>
          route.fulfill({
            json: body,
            headers: { "access-control-allow-origin": "*" },
          });
        if (path.endsWith("/token"))
          return reply({
            user,
            access_token: jwt,
            refresh_token: "example",
            expires_in: 3600,
            token_type: "bearer",
          });
        if (path.endsWith("/otp")) return reply({});
        if (path.endsWith("/user")) return reply(user);
        if (path.endsWith("/logout")) return reply({});
        const table = path.split("/").at(-1)!;
        db[table] ??= [];
        if (req.method() === "GET") return reply(db[table]);
        const rows = req.postDataJSON() as Row[];
        for (const row of rows) {
          const list = db[table];
          const index = list.findIndex((r) => r.date === row.date);
          if (index < 0) list.push(row);
          else list[index] = row;
          for (const notify of broadcast) notify(table, row);
        }
        return reply(rows);
      },
    );
    await context.routeWebSocket(/wss:\/\/[a-z0-9-]+\.supabase\.co/, (ws) => {
      ws.onMessage((raw) => {
        const event = JSON.parse(raw.toString());
        const [join, ref, topic, action, data] = event;
        if (action === "phx_join") {
          const changes = data.config.postgres_changes.map(
            (e: object, i: number) => ({ ...e, id: i + 1 }),
          );
          ws.send(
            JSON.stringify([
              join,
              ref,
              topic,
              "phx_reply",
              { status: "ok", response: { postgres_changes: changes } },
            ]),
          );
          const notify = (table: string, record: Row) => {
            const entry = changes.find(
              (e: { table: string }) => e.table === table,
            );
            if (entry)
              ws.send(
                JSON.stringify([
                  join,
                  null,
                  topic,
                  "postgres_changes",
                  {
                    ids: [entry.id],
                    data: {
                      schema: "public",
                      table,
                      type: "UPDATE",
                      columns: [],
                      record,
                      old_record: {},
                      commit_timestamp: new Date().toISOString(),
                    },
                  },
                ]),
              );
          };
          broadcast.add(notify);
          ws.onClose(() => broadcast.delete(notify));
        }
      });
    });
    const page = await context.newPage();
    page.on("pageerror", (err) => errors.push(err.message));
    await page.goto("/");
    await existingPlan(page);
    await page.locator(".sync-label").waitFor();
    await page.evaluate((n) => {
      const key = "forma.state.v1",
        data = JSON.parse(localStorage.getItem(key)!);
      data.settings.name = n ? "Athlete" : "Sample";
      data.settings.school = n ? "School" : "Test school";
      if (!n) data.settings.holiday = ["2027-03-15"];
      localStorage.setItem(key, JSON.stringify(data));
    }, n);
    await page.reload();
    if (!n) await page.getByLabel("Schedule mode").selectOption("school");
    await page.locator(".sync-label").click();
    await page.getByLabel("Email").fill(email);
    const consent = page.getByRole("checkbox", {
      name: /This local plan is mine/,
    });
    if (!n || (await consent.count())) await expect(consent).not.toBeChecked();
    if (!n) {
      await consent.check();
      await page
        .getByRole("button", { name: "Sync this profile", exact: true })
        .click();
      await expect(
        page.getByText("Check your email", { exact: true }),
      ).toBeVisible();
      const tab = await context.newPage();
      await tab.goto(
        "/#access_token=" +
          jwt +
          "&refresh_token=example&expires_in=3600&token_type=bearer&type=magiclink",
      );
      await synced(tab);
      await tab.close();
    } else {
      await page.getByText("Use a password", { exact: true }).click();
      await page.getByLabel("Password").fill("test-fixture-only");
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
    }
    await synced(page);
    await expect(page.locator("h1")).toContainText("Sample");
    await expect(page.getByLabel("Schedule mode")).toHaveValue("school");
    expect(
      await page.evaluate(
        () => JSON.parse(localStorage.getItem("forma.state.v1")!).settings.name,
      ),
    ).toBe(n ? "Athlete" : "Sample");
    expect(db.user_profiles[0].calendar_overrides).toMatchObject({
      manual: ["2027-03-15"],
    });
    return page;
  }
  const synced = (page: Page) =>
    expect(page.locator(".sync-label")).toHaveAttribute(
      "aria-label",
      "Synced",
      { timeout: 8000 },
    );
  try {
    const laptop = await device(0),
      phone = await device(1);
    await expect.poll(() => broadcast.size).toBe(2);
    await laptop.getByRole("button", { name: "Add habit" }).click();
    await laptop.getByLabel("Habit name").fill("Evening walk");
    await laptop.getByRole("button", { name: "Save habit" }).click();
    const habit = (p: Page) =>
      p.getByRole("checkbox", { name: "Evening walk" });
    await expect(habit(phone)).toBeVisible({ timeout: 8000 });
    await habit(phone).click();
    await expect(habit(laptop)).toBeChecked({ timeout: 8000 });
    await synced(laptop);
    await laptop.getByText("+250 ml").click();
    await expect(phone.locator(".hydration .metric")).toHaveText("0.25 L");
    await laptop
      .getByRole("checkbox", { name: "Wake up", exact: true })
      .click();
    await expect(
      phone.getByRole("checkbox", { name: "Wake up", exact: true }),
    ).toBeChecked();
    await synced(phone);
    const workout = await laptop.locator(".hero h2").innerText();
    await laptop.getByText("View all").click();
    await laptop
      .locator(".timeline")
      .getByRole("checkbox", { name: workout, exact: true })
      .click();
    await expect(phone.locator(".hero")).toContainText("Session complete");
    await synced(phone);
    await laptop.getByRole("button", { name: "Overview", exact: true }).click();
    // A missed WebSocket event must be recovered by Sync now.
    const row = db.daily_logs[0];
    row.completed_blocks = { ...(row.completed_blocks as object), water: true };
    row.updated_at = new Date(Date.parse(row.updated_at) + 1).toISOString();
    await phone.getByRole("button", { name: "Settings", exact: true }).click();
    await phone
      .getByRole("button", { name: "Sync now", exact: true })
      .and(phone.locator("button:enabled"))
      .click();
    await synced(phone);
    await phone.getByRole("button", { name: "Overview", exact: true }).click();
    await expect(
      phone.getByRole("checkbox", { name: "Morning hydration", exact: true }),
    ).toBeChecked();
    await phone.reload();
    await synced(phone);
    await expect(habit(phone)).toBeChecked();
    await expect(phone.locator(".hero")).toContainText("Session complete");
    await devices[1].setOffline(true);
    await expect(phone.locator(".sync-label")).toHaveAttribute(
      "aria-label",
      "Offline",
    );
    await phone.getByText("+500 ml").click();
    await phone.getByRole("button", { name: "Energy 3" }).click();
    for (const page of [laptop, phone]) {
      await page.getByRole("button", { name: "Training", exact: true }).click();
      await page.locator(".week.split button").first().click();
    }
    for (const check of await phone
      .locator(".skill-prep")
      .getByRole("checkbox")
      .all())
      await check.click();
    await phone.getByLabel("Progression level").selectOption("1");
    await phone.getByLabel("Hold seconds").fill("12");
    await phone.getByText("Save set").click();
    await expect(laptop.locator(".skill-sets")).toHaveCount(0);
    await devices[1].setOffline(false);
    await expect(laptop.locator(".skill-sets")).toContainText("12s", {
      timeout: 8000,
    });
    await expect(laptop.getByLabel("Progression level")).toHaveValue("1");
    await expect(laptop.locator(".skill-prep [aria-checked=true]")).toHaveCount(
      3,
    );
    await laptop.getByLabel("Hold seconds").fill("15");
    await laptop.getByText("Save set").click();
    await expect(phone.locator(".skill-line .pr")).toHaveText("PR");
    for (const page of [laptop, phone]) {
      await page
        .locator(".week.split button")
        .filter({ has: page.locator("b.accent") })
        .click();
      await page.getByRole("button", { name: "Overview", exact: true }).click();
      await expect(page.locator(".hero")).toContainText("Session complete");
    }
    await expect(laptop.locator(".hydration .metric")).toHaveText("0.75 L");
    await expect.poll(() => db.daily_logs[0].morning_energy_1_to_5).toBe(3);
    await phone.getByRole("button", { name: "Settings", exact: true }).click();
    await phone.getByText("Sign out", { exact: true }).click();
    await phone.getByText("Continue on this device").click();
    await expect(phone.locator(".hydration .metric")).toHaveText("0.0 L");
    expect(errors).toEqual([]);
  } finally {
    await Promise.all(devices.map((c) => c.close()));
  }
});

test("new visitors can register directly and confirm from their own inbox", async ({
  page,
}) => {
  await page.addInitScript(() =>
    localStorage.setItem(
      "forma.project",
      JSON.stringify({
        url: "https://forma-test.supabase.co",
        key: "sb_publishable_simulated_test_only",
      }),
    ),
  );
  let redirect = "";
  await page.route("**/auth/v1/signup**", async (route) => {
    const url = new URL(route.request().url());
    redirect = url.searchParams.get("redirect_to") ?? "";
    await route.fulfill({
      json: {
        id: "10000000-0000-4000-8000-000000000001",
        email: "visitor@example.test",
      },
      headers: { "access-control-allow-origin": "*" },
    });
  });
  await page.goto("/");
  const create = page.getByRole("button", {
    name: "Create account",
    exact: true,
  });
  await create.click();
  await page.getByLabel("Email").fill("visitor@example.test");
  await page.getByLabel("Password").fill("test-fixture-only");
  await create.click();
  await expect(
    page.getByText("Check your email", { exact: true }),
  ).toBeVisible();
  expect(redirect).toBe("http://localhost:4187/");
});

test("fresh cloud account starts with questions and saves only its own chosen goal", async ({
  page,
}) => {
  const project = "https://forma-test.supabase.co";
  const user = {
    id: "10000000-0000-4000-8000-000000000002",
    email: "new@example.test",
    role: "authenticated",
    app_metadata: {},
    user_metadata: {},
  };
  await page.addInitScript(
    (url) =>
      localStorage.setItem(
        "forma.project",
        JSON.stringify({ url, key: "sb_publishable_simulated_test_only" }),
      ),
    project,
  );
  const records: Record<string, Row[]> = {};
  await page.route(/^https:\/\/[a-z0-9-]+\.supabase\.co\//, async (route) => {
    const req = route.request(),
      table = new URL(req.url()).pathname.split("/").at(-1)!;
    const reply = (json: unknown) =>
      route.fulfill({ json, headers: { "access-control-allow-origin": "*" } });
    if (table === "user") return reply(user);
    if (table === "token")
      return reply({
        user,
        access_token: "fixture-session",
        refresh_token: "test",
        expires_in: 3600,
        token_type: "bearer",
      });
    if (req.method() === "GET") return reply(records[table] ?? []);
    records[table] = req.postDataJSON() as Row[];
    return reply(records[table]);
  });
  await page.routeWebSocket(/wss:\/\/[a-z0-9-]+\.supabase\.co/, () => {});
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Sign in");
  await click("Use a password");
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password").fill("test-fixture-only");
  await click("Sign in");
  await expect(page.getByText("What does your day look like?")).toBeVisible({
    timeout: 8000,
  });
  await page.getByLabel("Weekdays").selectOption("school");
  await page.getByLabel("Daily focus").selectOption("gcse");
  await click("Continue");
  await click("Home");
  await click("Continue");
  await click("Learn something");
  await click("Continue");
  await click("Skip photos & start");
  await expect(page.locator(".habit-card")).toContainText(
    "Review GCSE flashcards",
  );
  await expect
    .poll(() => records.user_profiles?.[0]?.settings)
    .toMatchObject({
      welcomed: true,
      habits: [{ target: 3, label: "Review GCSE flashcards · 10 min" }],
    });
  await page.reload();
  await expect(page.locator(".habit-line")).toHaveCount(1);
});
