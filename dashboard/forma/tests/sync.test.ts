import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PGlite } from "@electric-sql/pglite";
import {
  blank,
  checkin,
  editDay,
  merge,
  visibleEntries,
  seedMissing,
} from "../src/replica.ts";
import { initial, emptyDay } from "../src/storage.ts";
import {
  consistency,
  finishFocus,
  digest,
  liftHistory,
  options,
} from "../src/metrics.ts";
import { plan } from "../src/plan.ts";

test("real PostgreSQL rejects cross-account reads, updates, inserts and stale upserts", async () => {
  const db = new PGlite();
  try {
    const a = "10000000-0000-4000-8000-000000000000",
      b = "20000000-0000-4000-8000-000000000000";
    await db.exec(`create role anon;create role authenticated;
 create schema auth;create table auth.users(id uuid primary key);insert into auth.users values ('${a}'),('${b}');
 create function auth.uid() returns uuid language sql stable as $$ select current_setting('request.jwt.claim.sub')::uuid $$;
 grant usage on schema auth to authenticated;create publication supabase_realtime;`);
    await db.exec(
      readFileSync("supabase/migrations/202612210001_forma.sql", "utf8"),
    );
    const policy = await db.query(
      "select count(*)::int as n from pg_policies where policyname='owner_only'",
    );
    assert.equal((policy.rows[0] as { n: number }).n, 4);
    assert.equal(
      (
        await db.query(
          "select * from pg_publication_tables where pubname='supabase_realtime'",
        )
      ).rows.length,
      4,
    );
    await db.exec(`set role authenticated; set request.jwt.claim.sub='${a}';`);
    const s = editDay(initial(true), "2026-12-21", {
      water: [500],
      checked: { training: true },
      weights: { "0": "5" },
    });
    const rows = merge(checkin(s, "2026-12-21"), blank(), a).pending;
    for (const [table, batch] of Object.entries(rows)) {
      assert.equal(batch.length, 1);
      await db.query(
        `insert into public.${table} select * from jsonb_populate_record(null::public.${table}, $1::jsonb)`,
        [JSON.stringify(batch[0])],
      );
    }
    const upsert = (time: string, water: number) =>
      db.exec(
        `insert into daily_logs select user_id,date,${water},calories,protein_g,completed_blocks,workout_done,morning_sleep_hours,morning_energy_1_to_5,study_minutes,notes,details,'${time}' from daily_logs on conflict(user_id,date) do update set water_ml=excluded.water_ml,updated_at=excluded.updated_at`,
      );
    await upsert("2001-01-01", 250);
    assert.equal(
      (await db.query<{ water_ml: number }>("select water_ml from daily_logs"))
        .rows[0].water_ml,
      500,
    );
    await upsert("2100-01-01", 750);
    assert.equal(
      (await db.query<{ water_ml: number }>("select water_ml from daily_logs"))
        .rows[0].water_ml,
      750,
    );
    await db.exec(`set request.jwt.claim.sub='${b}';`);
    for (const [table, batch] of Object.entries(rows)) {
      assert.equal((await db.query("select * from " + table)).rows.length, 0);
      assert.equal(
        (
          await db.query(
            "update " + table + " set updated_at=now() returning *",
          )
        ).rows.length,
        0,
      );
      await assert.rejects(
        db.query(
          `insert into public.${table} select * from jsonb_populate_record(null::public.${table}, $1::jsonb)`,
          [JSON.stringify({ ...batch[0], date: "2027-03-01" })],
        ),
        /row-level security/,
      );
    }
    await db.exec("set role anon");
    await assert.rejects(
      db.exec("select * from daily_logs"),
      /permission denied/,
    );
  } finally {
    await db.close();
  }
});
test("conflicts, independent lift and water edits, check-in tombstones and privacy", () => {
  const d = "2026-12-21";
  let a = editDay(initial(true), d, {
    water: [250],
    sleep: 7,
    energy: 3,
    notes: "daily",
    meals: [{ name: "Eggs", kcal: 400, protein: 20 }],
  });
  a.settings.url = "private-url";
  a = checkin(a, d, {
    date: d,
    notes: "hello",
    waist: "",
    weight: "",
    photos: ["PRIVATE", "", "", ""],
  });
  const remote = merge(a, blank(), "u").pending;
  assert.doesNotMatch(JSON.stringify(remote), /private-url|PRIVATE/);
  const second = merge(initial(true), remote, "u");
  assert.deepEqual(second.pending, blank());
  const phone = editDay(second.state, d, {
    weights: { 0: "10" },
    reps: { 0: "8" },
  });
  const laptop = editDay(second.state, d, { water: [250, 500] });
  const next = merge(laptop, remote, "u").pending;
  const synced = merge(phone, { ...remote, daily_logs: next.daily_logs }, "u");
  assert.deepEqual(synced.state.days[d].water, [250, 500]);
  assert.equal(synced.pending.workout_sessions[0].split_day, 1);
  assert.equal(synced.state.days[d].weights[0], "10");
  const removed = merge(checkin(second.state, d), remote, "u");
  assert.equal(removed.pending.progress_checkins[0].deleted, true);
  assert.deepEqual(visibleEntries(removed.state, []), []);
});
test("one protected day keeps continuity without adding a workout, summary and PRs follow actual lifts", () => {
  const s = initial(true);
  for (const d of ["2026-12-14", "2026-12-21", "2026-12-23"])
    s.days[d] = {
      ...emptyDay(),
      checked: { training: true },
      weights: { 0: d === "2026-12-14" ? "5" : "6" },
      exercises: { 0: true },
      reps: { 0: "10" },
      water: [750],
      studyMinutes: 25,
    };
  s.settings.freezes = { "2026-12": "2026-12-22" };
  const stats = consistency(s, "2026-12-23");
  assert.equal(stats.current, 2);
  assert.equal(stats.total, 3);
  assert.equal(liftHistory(s.days, "2026-12-21", 0).pr, true);
  assert.deepEqual(digest(s, "2026-12-21", "2026-12-23"), {
    workouts: 1,
    football: 1,
    prs: 1,
    water: 500,
    study: 50,
  });
  s.days["2026-12-21"].swaps = { 0: 1 };
  assert.equal(liftHistory(s.days, "2026-12-21", 0).previous, undefined);
  for (const session of plan.filter((s) => s.kind === "gym"))
    for (const item of session.items)
      assert.equal(options(item).length, 3, item.name[0]);
});
test("focus completion counts once, handles suspension and pause", () => {
  const day = emptyDay();
  day.focus = { slot: "study1", phase: "focus", minutes: 50, end: 1000 };
  assert.equal(
    finishFocus({ ...day, focus: { ...day.focus, remaining: 90000 } }, 5000),
    undefined,
  );
  const finished = { ...day, ...finishFocus(day, 1001) };
  assert.equal(finished.studyMinutes, 50);
  assert.equal(finished.focus?.phase, "break");
  assert.equal(finishFocus(finished, 1002), undefined);
  assert.deepEqual(finishFocus(finished, 800000), { focus: undefined });
  assert.deepEqual(finishFocus(day, 800000), {
    studyMinutes: 50,
    focus: undefined,
  });
});

test("link keeps both original copies and preserves customized schedules on repeat sign-in", () => {
  const d = "2027-01-01";
  const guest = editDay(initial(true), d, { mode: "school", water: [250] });
  guest.settings.name = "Sample";
  guest.settings.holiday = ["2027-02-22"];
  const account = seedMissing(initial(true), guest, []);
  const remote = merge(account, blank(), "u").pending;
  const phone = merge(initial(true), remote, "u").state;
  assert.equal(phone.settings.name, "Sample");
  assert.equal(phone.days[d].mode, "school");
  const changed = editDay(phone, d, { mode: "holiday", water: [500] });
  changed.settings.name = "Athlete";
  const linked = seedMissing(
    changed,
    editDay(guest, "2027-01-02", { sleep: 8 }),
    [],
  );
  assert.equal(linked.settings.name, "Athlete");
  assert.deepEqual(linked.settings.holiday, guest.settings.holiday);
  assert.equal(linked.days[d].mode, "holiday");
  assert.deepEqual(linked.days[d].water, [500]);
  assert.equal(linked.days["2027-01-02"].sleep, 8);
  assert.deepEqual(guest.days[d].water, [250]);
});
