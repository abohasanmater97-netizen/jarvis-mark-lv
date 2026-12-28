// Render the same local dates, translations and edits as Forma's Timeline.
// Input is a projection of the signed-in user's schedule, never auth material.
import { existsSync } from "node:fs";
import { isHoliday, routineOn, schedule, sessionIndex, shift, weekday } from "./forma/src/plan.ts";
import { personalSchedule } from "./forma/src/personal.ts";
import { applySchedule } from "./forma/src/timeline.ts";

// Support both the published planner and builds with the extended planner.
const plans = existsSync(new URL("./forma/src/planning.ts", import.meta.url))
  ? await import("./forma/src/planning.ts") : null;
const workouts = existsSync(new URL("./forma/src/workouts.ts", import.meta.url))
  ? await import("./forma/src/workouts.ts") : null;

function timeline(settings, day, date) {
  const t = (en, ar) => settings.ar ? ar : en;
  const routine = routineOn(date, settings.routine);
  const off = [...(settings.holiday ?? []), ...(settings.synced ?? [])];
  const holiday = routine
    ? (day.mode ? day.mode === "holiday" : weekday(date) > 4 || off.includes(date))
    : isHoliday(date, off, day.mode);
  const index = sessionIndex(date, settings.routine);
  const subjects = day.subjects ?? {};
  const base = routine
    ? personalSchedule(routine, holiday, index, weekday(date), t, subjects, settings.habits, date)
    : schedule(holiday, index, t, subjects, settings.ar ? settings.schoolAr : settings.school);
  const custom = workouts?.assigned({ settings, days: { [date]: day } }, date);
  for (const block of base) {
    if (block.key === "school") block.end = routine?.end ?? "15:35";
    if (custom && block.key === "training") {
      block.name = custom.name;
      block.detail = custom.minutes + t(" min", " د");
    }
  }
  const rows = applySchedule(plans ? plans.addPlans(base, settings, date, t) : base,
                             settings.scheduleChanges, date, t);
  const wake = rows.find(r => r.key === "wake")?.time ?? "04:00";
  const bed = rows.find(r => r.key === "bed")?.time;
  return rows.flatMap(({key, name, time, hidden}) => {
    const done = key.startsWith("habit-") ? day.habits?.[key.slice(6)] : day.checked[key];
    if (hidden || (!includeDone && done) || !name || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return [];
    const nextDay = bed && bed < wake && time < "04:00" && time < wake;
    return [{id: [date, key, time].join("/"), at: (nextDay ? shift(date, 1) : date) + " " + time,
             ...(done ? {done: true} : {}),
             ...(forCompletion && key === "training" && custom ? {workout: custom} : {}),
             name: name.replace(/[\x00-\x1f\x7f]/g, " ").trim().slice(0, 160)}];
  });
}

let input = "";
for await (const chunk of process.stdin.setEncoding("utf8")) input += chunk;
const {settings, logs, sessions, start, end, includeDone = false, forCompletion = false} = JSON.parse(input);
const result = [];
for (let date = start; date <= end; date = shift(date, 1)) {
  const log = logs.find(r => r.date === date) ?? {};
  const session = sessions.find(r => r.date === date);
  const checked = {...log.completed_blocks};
  if (log.workout_done) checked.training = true;
  if (session) checked.training = !!session.completed_at;
  const day = {...log, checked, workout: session?.workout};
  result.push(...timeline(settings, day, date));
}
process.stdout.write(JSON.stringify(result.sort((a, b) => a.at.localeCompare(b.at))));
