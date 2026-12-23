import { dateKey, weekday } from "./plan.ts";
import { consistency, records } from "./metrics.ts";
import {
  initial,
  emptyDay,
  daySchema,
  stateSchema,
  type Day,
  type State,
  type Entry,
  type Backup,
} from "./storage.ts";

export const tables = [
  "user_profiles",
  "daily_logs",
  "workout_sessions",
  "progress_checkins",
] as const;
export type Table = (typeof tables)[number];
export type Row = {
  user_id: string;
  updated_at: string;
  date?: string;
  [key: string]: unknown;
};
export type Snapshot = Record<Table, Row[]>;
export const blank = (): Snapshot => ({
  user_profiles: [],
  daily_logs: [],
  workout_sessions: [],
  progress_checkins: [],
});
export const nextTime = (previous = 0) => Math.max(Date.now(), previous + 1);
export function editDay(s: State, date: string, patch: Partial<Day>) {
  const prior = s.days[date] ?? emptyDay();
  const next = { ...prior, ...patch };
  const workout =
    Object.keys(patch).some((k) =>
      [
        "weights",
        "exercises",
        "active",
        "timer",
        "reps",
        "swaps",
        "skills",
      ].includes(k),
    ) || !!next.checked.training !== !!prior.checked.training;
  if (workout) {
    next.workoutAt = nextTime(prior.workoutAt);
    next.completedAt = next.checked.training
      ? (prior.completedAt ?? next.workoutAt)
      : undefined;
  }
  if (patch.checked || !workout) next.updatedAt = nextTime(prior.updatedAt);
  return { ...s, days: { ...s.days, [date]: next } };
}
export function checkin(s: State, date: string, item?: Entry): State {
  const updatedAt = nextTime(s.checkins?.[date]?.updatedAt);
  const meta = {
    weight: item?.weight ?? "",
    waist: item?.waist ?? "",
    notes: item?.notes ?? "",
    updatedAt,
    deleted: !item,
  };
  return { ...s, checkins: { ...s.checkins, [date]: meta } };
}
export function visibleEntries(s: State, local: Entry[]) {
  const map = new Map(local.map((e) => [e.date, e]));
  for (const [date, item] of Object.entries(s.checkins ?? {})) {
    if (item.deleted) map.delete(date);
    else
      map.set(date, {
        date,
        weight: item.weight,
        waist: item.waist,
        notes: item.notes,
        photos: map.get(date)?.photos ?? ["", "", "", ""],
      });
  }
  return [...map.values()].sort((a, b) => a.date.localeCompare(b.date));
}
// Only recover missing positive checks. An explicit false is an undo, and
// the same slot on a swapped exercise or subject can mean different work.
export function addMissingChecks(account: State, source: State) {
  let state = account;
  for (const [date, from] of Object.entries(source.days)) {
    const current = state.days[date] ?? emptyDay();
    const checked = { ...current.checked };
    const exercises = { ...current.exercises };
    const patch: Partial<Day> = {};
    for (const [id, done] of Object.entries(from.checked)) {
      if (!done || Object.hasOwn(checked, id)) continue;
      if (id.startsWith("study") && from.subjects[id] !== current.subjects[id])
        continue;
      if (id === "training" && current.active) continue;
      checked[id] = true;
      patch.checked = checked;
    }
    if (checked.training !== false) {
      for (const [id, done] of Object.entries(from.exercises)) {
        if (!done || Object.hasOwn(exercises, id)) continue;
        if ((current.swaps?.[id] ?? 0) !== (from.swaps?.[id] ?? 0)) continue;
        exercises[id] = true;
        patch.exercises = exercises;
      }
    }
    for (const { id } of state.settings.habits ?? []) {
      if (from.habits?.[id] && current.habits?.[id] === undefined) {
        patch.habits ??= { ...current.habits };
        patch.habits[id] = true;
      }
    }
    if (patch.checked || patch.exercises || patch.habits)
      state = editDay(state, date, patch);
  }
  return state;
}
export function hasCustomSettings(s: State["settings"]) {
  const defaults = initial(true).settings;
  return (
    !!s.routine ||
    !!s.scheduleChanges?.length ||
    !!s.habits?.length ||
    (Object.keys(defaults) as (keyof typeof defaults)[]).some(
      (k) =>
        !["first", "url", "compact", "reminders"].includes(k) &&
        JSON.stringify(s[k]) !== JSON.stringify(defaults[k]),
    ) ||
    !!s.dismissed ||
    !!Object.keys(s.freezes ?? {}).length
  );
}
export function seedMissing(
  account: State,
  source: State,
  entries: Entry[],
): State {
  const blankProfile = !hasCustomSettings(account.settings);
  let settings = blankProfile
    ? { ...source.settings, updatedAt: nextTime(account.settings.updatedAt) }
    : account.settings;
  if (!blankProfile && source.settings.habits?.length) {
    const existing = settings.habits ?? [];
    const missing = source.settings.habits.filter(
      (h) => !existing.some((old) => old.id === h.id),
    );
    if (missing.length)
      settings = {
        ...settings,
        habits: [...existing, ...missing],
        updatedAt: nextTime(settings.updatedAt),
      };
  }
  let result: State = { ...account, settings, days: { ...account.days } };
  for (const [date, day] of Object.entries(source.days)) {
    const current = result.days[date];
    if (current) {
      if (!current.warmup && day.warmup)
        result = editDay(result, date, { warmup: day.warmup });
      if (!current.skills && day.skills)
        result = editDay(result, date, { skills: day.skills });
      continue;
    }
    const when = nextTime();
    result.days[date] = {
      ...day,
      updatedAt: when,
      workoutAt: when,
      completedAt: day.checked.training ? (day.completedAt ?? when) : undefined,
    };
  }
  for (const entry of entries)
    if (!result.checkins?.[entry.date])
      result = checkin(result, entry.date, entry);
  return addMissingChecks(result, source);
}
export function restoreState(prior: State, data: Backup) {
  let state: State = {
    settings: {
      ...data.state.settings,
      updatedAt: nextTime(prior.settings.updatedAt),
    },
    days: {},
    checkins: prior.checkins,
  };
  for (const date of new Set([
    ...Object.keys(prior.days),
    ...Object.keys(data.state.days),
  ])) {
    const day = data.state.days[date] ?? emptyDay();
    const stamp = nextTime(
      Math.max(
        prior.days[date]?.updatedAt ?? 0,
        prior.days[date]?.workoutAt ?? 0,
      ),
    );
    state.days[date] = {
      ...day,
      updatedAt: stamp,
      workoutAt: stamp,
      completedAt: day.checked.training
        ? (day.completedAt ?? stamp)
        : undefined,
    };
  }
  for (const date of Object.keys(prior.checkins ?? {}))
    state = checkin(state, date);
  for (const entry of data.entries) state = checkin(state, entry.date, entry);
  return state;
}

const iso = (ms: number) => new Date(ms).toISOString();
const stamp = (r?: Row) => (r ? Date.parse(r.updated_at) : 0);
const object = (v: unknown) => v as Record<string, unknown>;
export function merge(local: State, remote: Snapshot, uid: string) {
  const pending = blank();
  const state: State = {
    ...local,
    days: { ...local.days },
    checkins: { ...local.checkins },
  };
  const profile = remote.user_profiles[0];
  if (profile && stamp(profile) >= (state.settings.updatedAt ?? 0)) {
    const { compact, reminders, url } = state.settings;
    state.settings = {
      ...object(profile.settings),
      compact,
      reminders,
      url,
      updatedAt: stamp(profile),
    } as State["settings"];
  }
  for (const r of remote.daily_logs) {
    const date = r.date!,
      d = state.days[date] ?? emptyDay();
    if (stamp(r) < (d.updatedAt ?? 0)) continue;
    const {
      skills,
      weights,
      reps,
      swaps,
      exercises,
      active,
      timer,
      workoutAt,
      completedAt,
    } = d;
    state.days[date] = daySchema.parse({
      ...object(r.details),
      skills,
      weights,
      reps,
      swaps,
      exercises,
      active,
      timer,
      workoutAt,
      completedAt,
      updatedAt: stamp(r),
      checked: {
        ...object(r.completed_blocks),
        ...(workoutAt && d.checked.training !== undefined
          ? { training: d.checked.training }
          : r.workout_done
            ? { training: true }
            : {}),
      },
      sleep: r.morning_sleep_hours ?? undefined,
      energy: r.morning_energy_1_to_5 ?? undefined,
      studyMinutes: r.study_minutes,
      notes: r.notes,
    });
  }
  for (const r of remote.workout_sessions) {
    const date = r.date!,
      d = state.days[date] ?? emptyDay();
    if (stamp(r) < (d.workoutAt ?? 0)) continue;
    const x = object(r.exercises_json);
    state.days[date] = {
      ...d,
      skills: x.skills,
      weights: x.weights,
      exercises: x.exercises,
      reps: x.reps,
      swaps: x.swaps,
      active: x.active,
      timer: x.timer,
      workoutAt: stamp(r),
      completedAt: r.completed_at
        ? Date.parse(String(r.completed_at))
        : undefined,
      checked: {
        ...d.checked,
        ...(r.completed_at || d.checked.training !== undefined
          ? { training: !!r.completed_at }
          : {}),
      },
    } as Day;
  }
  for (const r of remote.progress_checkins) {
    if (stamp(r) >= (state.checkins![r.date!]?.updatedAt ?? 0))
      state.checkins![r.date!] = {
        weight: String(r.weight_kg ?? ""),
        waist: String(r.waist_cm ?? ""),
        notes: String(r.notes),
        deleted: !!r.deleted,
        updatedAt: stamp(r),
      };
  }
  const parsed = stateSchema.parse(state);
  const today = dateKey(),
    month = today.slice(0, 7);
  const stats = consistency(parsed, today);
  const counters = {
    current_streak: stats.current,
    best_streak: stats.best,
    lifetime_days: stats.total,
    freeze_month: month,
    freeze_tokens: parsed.settings.freezes?.[month] ? 0 : 1,
  };
  if (!profile || Object.entries(counters).some(([k, v]) => profile[k] !== v)) {
    parsed.settings.updatedAt = nextTime(parsed.settings.updatedAt);
  }
  const { url, reminders, compact, updatedAt, ...settings } = parsed.settings;
  if ((updatedAt ?? 0) > stamp(profile)) {
    pending.user_profiles.push({
      user_id: uid,
      settings,
      updated_at: iso(updatedAt!),
      language: settings.ar ? "ar" : "en",
      targets: {
        water: settings.water,
        energy: settings.energy,
        protein: settings.protein,
        rest: settings.rest,
      },
      calendar_overrides: {
        manual: settings.holiday,
        imported: settings.synced,
      },
      ...counters,
    });
  }
  const logs = new Map(remote.daily_logs.map((r) => [r.date, r]));
  const sessions = new Map(remote.workout_sessions.map((r) => [r.date, r]));
  for (const [date, day] of Object.entries(parsed.days)) {
    const {
      skills,
      weights,
      exercises,
      active,
      timer,
      swaps,
      reps,
      completedAt,
      workoutAt,
      updatedAt,
      checked,
      sleep,
      energy,
      studyMinutes,
      notes,
      ...details
    } = day;
    const log = logs.get(date);
    if (log && log.workout_done !== !!checked.training)
      day.updatedAt = nextTime(updatedAt);
    if ((day.updatedAt ?? 0) > stamp(log)) {
      pending.daily_logs.push({
        user_id: uid,
        date,
        updated_at: iso(day.updatedAt!),
        details,
        water_ml: day.water.reduce((a, b) => a + b, 0),
        calories: day.meals.reduce((a, b) => a + b.kcal, 0),
        protein_g: day.meals.reduce((a, b) => a + b.protein, 0),
        completed_blocks: checked,
        workout_done: !!checked.training,
        morning_sleep_hours: sleep ?? null,
        morning_energy_1_to_5: energy ?? null,
        study_minutes: studyMinutes ?? 0,
        notes: notes ?? "",
      });
    }
    if ((workoutAt ?? 0) > stamp(sessions.get(date))) {
      pending.workout_sessions.push({
        user_id: uid,
        date,
        split_day: weekday(date) + 1,
        updated_at: iso(workoutAt!),
        exercises_json: {
          skills,
          weights,
          exercises,
          active,
          timer,
          swaps,
          reps,
        },
        completed_at: completedAt ? iso(completedAt) : null,
        prs_hit_json: records(parsed, date),
      });
    }
  }
  const checkins = new Map(remote.progress_checkins.map((r) => [r.date, r]));
  for (const [date, m] of Object.entries(parsed.checkins ?? {})) {
    if (m.updatedAt > stamp(checkins.get(date)))
      pending.progress_checkins.push({
        user_id: uid,
        date,
        month_key: date.slice(0, 7),
        updated_at: iso(m.updatedAt),
        weight_kg: m.weight ? +m.weight : null,
        waist_cm: m.waist ? +m.waist : null,
        notes: m.notes,
        photo_paths_json: [],
        deleted: m.deleted,
      });
  }
  return { state: parsed, pending };
}
