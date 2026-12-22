import { existingPlan } from "./existing";
import { test, expect } from "@playwright/test";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import type { AddressInfo } from "node:net";

test("an incomplete update keeps the old cache, and a complete update preserves a draft, logs and local photos", async ({
  page,
  context,
}) => {
  const worker = readFileSync("dist/sw.js", "utf8");
  const allowed = new Set<string>(
    JSON.parse(worker.split("files=")[1].split(";")[0]),
  );
  const mime: Record<string, string> = {
    js: "text/javascript",
    html: "text/html",
    css: "text/css",
    svg: "image/svg+xml",
    json: "application/json",
    png: "image/png",
    woff2: "font/woff2",
    woff: "font/woff",
    webp: "image/webp",
  };
  let version = "one";
  const server = createServer((request, response) => {
    const file = request.url === "/" ? "index.html" : request.url!.slice(1);
    if (file !== "sw.js" && !allowed.has(file)) {
      response.writeHead(404).end();
      return;
    }
    if (file === "strength.webp" && version === "broken") {
      response.writeHead(503).end();
      return;
    }
    response.writeHead(200, {
      "Content-Type": mime[file.split(".").at(-1)!],
      "Cache-Control": "no-store",
    });
    if (file === "sw.js")
      response.end(
        worker.replace(
          /const version="[^"]+"/,
          'const version="' + version + '"',
        ),
      );
    else if (file === "index.html")
      response.end(
        readFileSync("dist/index.html", "utf8").replace(
          "<html ",
          '<html data-release="' + version + '" ',
        ),
      );
    else response.end(readFileSync("dist/" + file));
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  try {
    await page.goto(
      "http://127.0.0.1:" + (server.address() as AddressInfo).port,
    );
    await existingPlan(page);
    await page.waitForFunction(() => !!navigator.serviceWorker.controller);
    await page.getByText("+250 ml").click();
    const update = () =>
      page.evaluate(async () => {
        const reg = await navigator.serviceWorker.ready;
        const state = new Promise<string>((resolve) =>
          reg.addEventListener(
            "updatefound",
            () => {
              const sw = reg.installing!;
              sw.addEventListener("statechange", () => {
                if (sw.state === "activated" || sw.state === "redundant")
                  resolve(sw.state);
              });
            },
            { once: true },
          ),
        );
        await reg.update();
        return state;
      });
    version = "broken";
    expect(await update()).toBe("redundant");
    await context.setOffline(true);
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-release", "one");
    await expect(page.locator(".hydration .metric")).toHaveText("0.25 L");
    await context.setOffline(false);
    await page.getByRole("button", { name: "Progress", exact: true }).click();
    await page.getByText("New check-in").click();
    await page
      .locator("dialog input[type=file]")
      .first()
      .setInputFiles("public/icon-192.png");
    await expect(page.locator("dialog img")).toHaveCount(1);
    await page.locator("textarea").fill("Saved across releases");
    version = "two";
    expect(await update()).toBe("activated");
    await expect(page.locator("html")).toHaveAttribute("data-update", "ready");
    await expect(page.locator("textarea")).toHaveValue("Saved across releases");
    await page.getByText("Save check-in").click();
    await expect(page.locator("dialog")).toHaveCount(0);
    await page.getByRole("button", { name: "Overview", exact: true }).click();
    await expect(page.locator("html")).toHaveAttribute("data-release", "two", {
      timeout: 13000,
    });
    await expect(page.locator(".hydration .metric")).toHaveText("0.25 L");
    await page.getByRole("button", { name: "Progress", exact: true }).click();
    await expect(page.getByText("Saved across releases")).toBeVisible();
    await expect(page.locator("main img")).toHaveCount(1);
  } finally {
    server.closeAllConnections();
    server.close();
  }
});
