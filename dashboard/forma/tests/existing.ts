import type { Page } from "@playwright/test";
import { initial, key } from "../src/storage.ts";

// Reproduce a pre-questionnaire profile to exercise the original split and its saved logs.
export async function existingPlan(page: Page) {
  const state = initial(true);
  state.settings.welcomed = true;
  await page.evaluate(
    ({ key, state }) => localStorage.setItem(key, JSON.stringify(state)),
    { key, state },
  );
  await page.reload();
  await page.locator(".shell").waitFor();
}
