import { history, read, writeEntry, type State } from "./storage";
import { visibleEntries, seedMissing } from "./replica";

// Bind the one-time migration to the address the owner explicitly entered.
// This marker holds no session or credential and never leaves the device.
export function rememberLink(authKey: string, email: string) {
  localStorage.setItem(
    authKey + ".link",
    JSON.stringify({
      email: email.trim().toLowerCase(),
      until: Date.now() + 3600000,
    }),
  );
}
export function forgetLink(authKey: string) {
  localStorage.removeItem(authKey + ".link");
}
export function wantsLink(authKey: string, email?: string) {
  const raw = localStorage.getItem(authKey + ".link");
  if (!raw) return false;
  const request = JSON.parse(raw);
  if (request.until <= Date.now()) {
    forgetLink(authKey);
    return false;
  }
  return !!email && request.email === email.trim().toLowerCase();
}

export async function prepareLink(scope: string) {
  const source = read();
  const entries = visibleEntries(source, await history());
  const existing = new Set((await history(scope)).map((e) => e.date));
  // Add only missing images to this account's local vault. The original
  // database stays intact, including when the network or a storage write fails.
  for (const e of entries)
    if (!existing.has(e.date) && e.photos.some(Boolean))
      await writeEntry(e, scope);
  return (latest: State) => seedMissing(latest, source, entries);
}
