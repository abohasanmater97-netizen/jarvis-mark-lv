import { weekday, type Translate } from "./plan.ts";
import type { ScheduleChange } from "./storage.ts";
import { mins } from "./personal.ts";

export type Block = {
  key: string;
  name: string;
  time: string;
  detail: string;
  end?: string;
  hidden?: boolean;
};
type Changes = ScheduleChange["blocks"];

// Store only the fields people changed. Keys keep their completion history,
// and untouched names and sessions still come from the day's translated plan.
export function applySchedule(
  base: Block[],
  changes: ScheduleChange[] = [],
  date: string,
  t: Translate,
) {
  let overrides: Changes = {};
  for (const change of changes) {
    if (
      change.from > date ||
      (change.repeat === "once" && date !== change.from) ||
      (change.repeat === "weekly" && weekday(date) !== weekday(change.from))
    )
      continue;
    if (change.reset) overrides = {};
    for (const [key, patch] of Object.entries(change.blocks))
      overrides[key] = { ...overrides[key], ...patch };
  }
  const result: Block[] = base.map((block) => {
    const patch = overrides[block.key];
    const next = { ...block, ...patch };
    if (patch?.end) next.detail = t("Until ", "حتى ") + patch.end;
    return next;
  });
  for (const [key, patch] of Object.entries(overrides)) {
    if (key.startsWith("custom-") && patch.name && patch.time)
      result.push({
        key,
        name: patch.name,
        time: patch.time,
        detail: "",
        hidden: patch.hidden,
      });
  }
  const wake = result.find((b) => b.key === "wake")?.time ?? "04:00";
  const bed = result.find((b) => b.key === "bed")?.time;
  const order = (b: Block) =>
    mins(b.time) +
    (bed && bed < wake && b.time < "04:00" && b.time < wake ? 1440 : 0);
  return result.sort((a, b) => order(a) - order(b));
}

export function saveSchedule(
  history: ScheduleChange[] = [],
  change: ScheduleChange,
) {
  const last = history.at(-1);
  if (!last || last.from !== change.from || last.repeat !== change.repeat)
    return [...history, change];
  const blocks = change.reset ? {} : { ...last.blocks };
  for (const [key, patch] of Object.entries(change.blocks))
    blocks[key] = { ...blocks[key], ...patch };
  return [...history.slice(0, -1), { ...last, ...change, blocks }];
}
