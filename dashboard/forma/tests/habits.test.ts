import { test } from "node:test";
import assert from "node:assert/strict";
import { initial, emptyDay, stateSchema } from "../src/storage.ts";
import { blank, editDay, merge, seedMissing } from "../src/replica.ts";
import { habitWeek, trend, suggestion, visibleOn } from "../src/habits.ts";
const id = "h0123456789abcdef",
  start = "2026-12-27",
  date = "2026-12-28";
const habit = { id, start, label: "Read", target: 2 };
test("linking a guest habit preserves cloud profile and explicit undo", () => {
  const account = initial(true),
    guest = initial(true);
  account.settings.name = "Cloud";
  account.days[start] = { ...emptyDay(), habits: { [id]: false } };
  guest.settings.habits = [habit];
  guest.days[start] = { ...emptyDay(), habits: { [id]: true } };
  const linked = seedMissing(account, guest, []);
  assert.equal(linked.settings.name, "Cloud");
  assert.equal(linked.days[start].habits?.[id], false);
  assert.deepEqual(seedMissing(linked, guest, []).settings.habits, [habit]);
});
test("a habit syncs through profile and daily JSON without changing workout completion", () => {
  const s = initial(true);
  s.settings.habits = [habit];
  const first = editDay(s, start, {
    checked: { training: true },
    habits: { [id]: true },
  });
  const second = editDay(first, date, { habits: { [id]: true } });
  const remote = merge(second, blank(), "member").pending;
  const laptop = merge(
    initial(true),
    JSON.parse(JSON.stringify(remote)),
    "member",
  ).state;
  assert.deepEqual(laptop.settings.habits, [habit]);
  assert.equal(laptop.days[start].checked.training, true);
  assert.equal(laptop.days[date].habits?.[id], true);
  assert.equal(laptop.days[date].checked.training, undefined);
  const result = habitWeek(habit, laptop, date, date);
  assert.equal(result.streak, 2);
  assert.equal(result.count, 1);
  assert.equal(trend(laptop, date, "habits").current, 2);
  assert.equal(visibleOn({ ...habit, archived: date }, date), false);
  assert.equal(
    stateSchema.safeParse({
      ...laptop,
      settings: { ...laptop.settings, habits: [{ ...habit, target: 8 }] },
    }).success,
    false,
  );
});
test("seven-day comparisons skip future and rest sessions and count actual logs", () => {
  const s = initial(true);
  s.days[start] = { ...emptyDay(), checked: { training: true }, energy: 2 };
  s.days[date] = {
    ...emptyDay(),
    water: [500, 250],
    studyMinutes: 25,
    checked: { training: true },
  };
  s.days["2026-12-21"] = { ...emptyDay(), water: [1200] };
  s.days["2026-12-29"] = { ...emptyDay(), water: [900] };
  assert.equal(trend(s, date, "training").current, 1);
  assert.equal(trend(s, date, "water").current, 750);
  assert.equal(trend(s, date, "water").previous, 1200);
  assert.equal(trend(s, date, "focus").current, 25);
  assert.match(
    suggestion(s, start, (en) => en),
    /Low energy/,
  );
});
