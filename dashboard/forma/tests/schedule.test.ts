import test from "node:test";
import assert from "node:assert/strict";
import { initial, stateSchema, type ScheduleChange } from "../src/storage.ts";
import { blank, editDay, merge } from "../src/replica.ts";
import { applySchedule, saveSchedule } from "../src/timeline.ts";

test("repeating edits survive profile and log sync without overwriting older dates", () => {
  const from = "2026-12-21";
  const source = editDay(initial(true), from, {
    checked: { "custom-a": true, training: true },
    water: [300],
  });
  let changes: ScheduleChange[] = [];
  for (const time of ["10:00", "11:00", "12:00"]) {
    changes = saveSchedule(changes, {
      from,
      repeat: "daily",
      blocks: { training: { time } },
    });
  }
  changes = saveSchedule(changes, {
    from,
    repeat: "weekly",
    blocks: { "custom-a": { name: "Walk", time: "00:15" } },
  });
  changes = saveSchedule(changes, {
    from,
    repeat: "once",
    blocks: { training: { hidden: true } },
  });
  assert.equal(changes.length, 3);
  source.settings.scheduleChanges = changes;
  const remote = merge(source, blank(), "user").pending;
  const laptop = merge(
    initial(true),
    JSON.parse(JSON.stringify(remote)),
    "user",
  ).state;
  assert.deepEqual(stateSchema.parse(laptop).settings.scheduleChanges, changes);
  assert.deepEqual(laptop.days[from].checked, source.days[from].checked);
  assert.deepEqual(laptop.days[from].water, [300]);
  const base = [
    { key: "wake", time: "08:00", name: "Wake", detail: "" },
    { key: "training", time: "14:00", name: "Train", detail: "" },
    { key: "bed", time: "01:00", name: "Bed", detail: "" },
  ];
  const view = (date: string) =>
    applySchedule(base, laptop.settings.scheduleChanges, date, (en) => en)
      .filter((b) => !b.hidden)
      .map((b) => b.time);
  assert.deepEqual(view("2026-12-14"), ["08:00", "14:00", "01:00"]);
  assert.deepEqual(view(from), ["08:00", "00:15", "01:00"]);
  assert.deepEqual(view("2026-12-22"), ["08:00", "12:00", "01:00"]);
  assert.deepEqual(view("2026-12-28"), ["08:00", "12:00", "00:15", "01:00"]);
});
