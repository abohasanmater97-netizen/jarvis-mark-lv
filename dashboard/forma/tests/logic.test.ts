import sharp from "sharp";
import { guides } from "../src/guides.ts";
import { photos } from "../src/guidePhotos.ts";
import { skills } from "../src/skills.ts";
import { options } from "../src/metrics.ts";
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  isHoliday,
  plan,
  schedule,
  shift,
  streaks,
  week,
  weekday,
  prescription,
} from "../src/plan.ts";
import { calendarDates } from "../src/calendar.ts";
import { emptyDay, parseBackup } from "../src/storage.ts";

test("school year and manual exceptions", () => {
  for (const date of [
    "2026-09-02",
    "2026-09-25",
    "2026-10-30",
    "2026-12-21",
    "2027-01-01",
    "2027-01-04",
    "2027-02-15",
    "2027-03-26",
    "2027-04-12",
    "2027-05-03",
    "2027-06-04",
    "2027-07-22",
  ])
    assert.ok(isHoliday(date), date);
  for (const date of [
    "2026-09-03",
    "2026-12-18",
    "2027-01-05",
    "2027-04-13",
    "2027-06-07",
  ])
    assert.ok(!isHoliday(date), date);
  assert.ok(isHoliday("2027-01-05", ["2027-01-05"]));
  assert.ok(!isHoliday("2027-01-03", [], "school"));
  assert.ok(isHoliday("2027-01-05", [], "holiday"));
});
test("local week spans year and clock changes", () => {
  assert.equal(shift("2027-03-28", 1), "2027-03-29");
  assert.equal(weekday("2026-12-21"), 0);
  assert.equal(week("2027-01-01").at(-1), "2027-01-03");
});
test("streak allows today, resets after missing yesterday and ignores duplicates and future days", () => {
  const dates = ["2026-12-20", "2026-12-21", "2026-12-21", "2026-12-24"];
  assert.deepEqual(streaks(dates, "2026-12-22"), {
    current: 2,
    best: 2,
    total: 2,
  });
  assert.deepEqual(streaks(dates, "2026-12-23"), {
    current: 0,
    best: 2,
    total: 2,
  });
  assert.deepEqual(streaks(dates, "2026-12-24"), {
    current: 1,
    best: 2,
    total: 3,
  });
  assert.deepEqual(streaks([], "2026-12-24"), {
    current: 0,
    best: 0,
    total: 0,
  });
});
test("every session, equipment and schedule has both languages and ordered blocks", () => {
  assert.equal(
    plan.map((s) => s.kind).join(","),
    "gym,gym,pitch,gym,gym,pitch,rest",
  );
  for (const [i, session] of plan.entries()) {
    for (const item of session.items) {
      assert.ok(item.name[1] && item.kit[1]);
      assert.doesNotMatch(
        prescription(item, (_, ar) => ar),
        /[a-z]/,
      );
    }
    for (const holiday of [true, false]) {
      const rows = schedule(holiday, i, (en) => en, {}, "School");
      assert.equal(rows.filter((r) => r.key.startsWith("study")).length, 2);
      assert.equal(
        rows.find((r) => r.key === "school")?.time,
        holiday ? undefined : "08:10",
      );
      assert.equal(new Set(rows.map((r) => r.key)).size, rows.length);
      assert.deepEqual(
        rows.map((r) => r.time),
        rows.map((r) => r.time).sort(),
      );
    }
  }
});
test("iCalendar expands closures, skips ordinary events and respects exclusive end dates", () => {
  const input = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "BEGIN:VEVENT",
    "UID:a",
    "DTSTART;VALUE=DATE:20270108",
    "DTEND;VALUE=DATE:20270110",
    "SUMMARY:Half term",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:b",
    "DTSTART;VALUE=DATE:20270115",
    "SUMMARY:INSET",
    "RRULE:FREQ=DAILY;COUNT=2",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:c",
    "DTSTART;VALUE=DATE:20270117",
    "SUMMARY:Parents meeting",
    "END:VEVENT",
    "END:VCALENDAR",
  ].join("\r\n");
  assert.deepEqual(calendarDates(input), [
    "2027-01-08",
    "2027-01-09",
    "2027-01-15",
    "2027-01-16",
  ]);
  assert.throws(() => calendarDates("invalid"));
});
test("invalid backup rejected before any state change", async () => {
  await assert.rejects(
    parseBackup(
      new File([JSON.stringify({ version: 1, state: emptyDay() })], "bad.json"),
    ),
  );
});

test("every exercise, swap and hold has bilingual guidance, equipment and a decodable local photo", async () => {
  const choices = plan.flatMap((day) => day.items.flatMap(options));
  for (const entry of [...choices, ...Object.values(skills)]) {
    const name = entry.name[0];
    const guide = guides[name];
    assert.ok(guide, name);
    assert.ok(photos[guide.photo], name);
    const kit = guide.kit ?? ("kit" in entry ? entry.kit : null);
    assert.ok(kit, name);
    for (const pair of [kit, guide.setup, guide.movement]) {
      assert.match(pair[0], /[A-Za-z]/);
      assert.match(pair[1], /[ء-ي]/);
    }
  }
  for (const [key, photo] of Object.entries(photos)) {
    const { info } = await sharp(Buffer.from(photo.split(",")[1], "base64"))
      .raw()
      .toBuffer({ resolveWithObject: true });
    assert.ok(info.width >= 400 && info.height >= 200, key);
  }
});
