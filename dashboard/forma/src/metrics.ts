import { guides } from "./guides.ts";
import { holdRecords } from "./skills.ts";
import {
  sessions as plan,
  shift,
  week,
  sessionIndex,
  type Pair,
} from "./plan.ts";
import type { Day, State, Routine } from "./storage.ts";

const swaps: Record<string, [Pair, Pair]> = {
  "Chest press": [
    ["Dumbbell bench press", "ضغط الدمبل على مقعد مستوٍ"],
    ["Standing cable chest press", "ضغط الصدر بالكابل واقفًا"],
  ],
  "Seated row": [
    ["Chest-supported dumbbell row", "تجديف بالدمبل مع إسناد الصدر"],
    ["Machine row", "تجديف بالجهاز"],
  ],
  "Lat pulldown": [
    ["Assisted pull-up machine", "عقلة بالجهاز المساعد"],
    ["Kneeling cable pulldown", "سحب الكابل العلوي على الركبتين"],
  ],
  "Lateral raise": [
    ["Cable lateral raise", "رفع جانبي بالكابل"],
    ["Machine lateral raise", "رفع جانبي بالجهاز"],
  ],
  "Hammer curl": [
    ["Rope cable curl", "ثني الذراعين بحبل الكابل"],
    ["Dumbbell curl", "ثني الذراعين بالدمبل"],
  ],
  "Triceps pushdown": [
    ["Dumbbell triceps extension", "مد الذراعين بالدمبل"],
    ["Cable overhead extension", "مد الذراعين بالكابل فوق الرأس"],
  ],
  "Kneeling cable crunch": [
    ["Ab crunch machine", "جهاز تمرين البطن"],
    ["Mat crunch", "كرنش على البساط"],
  ],
  "Forearm plank": [
    ["High plank on mat", "بلانك مرتفع على البساط"],
    ["Bench plank", "بلانك على مقعد"],
  ],
  "Leg press": [
    ["Dumbbell box squat", "قرفصاء بالدمبل إلى مقعد"],
    ["Hack squat machine", "قرفصاء بجهاز الهاك"],
  ],
  "Hamstring curl": [
    ["Lying leg curl machine", "ثني الساقين بالجهاز مستلقيًا"],
    ["Ankle strap cable curl", "ثني الركبة بكابل الكاحل"],
  ],
  "Glute bridge": [
    ["Machine glute bridge", "جسر الورك بالجهاز"],
    ["Dumbbell glute bridge", "جسر الورك بالدمبل"],
  ],
  "Reverse lunge": [
    ["Dumbbell split squat", "قرفصاء متباعدة بالدمبل"],
    ["Cable reverse lunge", "اندفاع خلفي بالكابل"],
  ],
  "Standing calf raise": [
    ["Seated calf machine", "جهاز السمانة جالسًا"],
    ["Dumbbell calf raise", "رفع السمانة بالدمبل"],
  ],
  "Dead bug": [
    ["Mat bird dog", "مد الذراع والساق المعاكسة على البساط"],
    ["Mat heel taps", "لمس الكعبين على البساط"],
  ],
  "Lying leg raise": [
    ["Mat reverse crunch", "كرنش عكسي على البساط"],
    ["Bench knee tuck", "ضم الركبتين على مقعد"],
  ],
  "Incline dumbbell press": [
    ["Incline chest press machine", "ضغط الصدر المائل بالجهاز"],
    ["Low-to-high cable press", "ضغط بالكابل من أسفل إلى أعلى"],
  ],
  "Single-arm cable row": [
    ["One-arm dumbbell row", "تجديف بذراع واحدة بالدمبل"],
    ["Single-arm machine row", "تجديف بذراع واحدة بالجهاز"],
  ],
  "Rear delt fly": [
    ["Reverse cable fly", "رفرفة خلفية بالكابل"],
    ["Bent-over dumbbell fly", "رفرفة خلفية بالدمبل مع الانحناء"],
  ],
  "Goblet squat": [
    ["Cable squat", "قرفصاء بالكابل"],
    ["Hack squat machine", "قرفصاء بجهاز الهاك"],
  ],
  "Romanian deadlift": [
    ["Cable pull-through", "سحب الكابل بين الساقين"],
    ["Dumbbell hip hinge", "ثني الورك بالدمبل"],
  ],
  "Controlled power step-up": [
    ["Low dumbbell step-up", "صعود درجة منخفضة بالدمبل"],
    ["Single-leg press machine", "دفع ساق واحدة بالجهاز"],
  ],
  "Hip thrust": [
    ["Hip thrust machine", "دفع الورك بالجهاز"],
    ["Dumbbell glute bridge", "جسر الورك بالدمبل"],
  ],
  "Pallof press": [
    ["Band Pallof press", "ضغط بالوف بشريط مقاومة"],
    ["Cable anti-rotation hold", "تثبيت الكابل لمقاومة الدوران"],
  ],
};
export function options(item: (typeof plan)[number]["items"][number]) {
  return [
    item,
    ...(swaps[item.name[0]] ?? []).map((name) => ({
      ...item,
      name,
      kit: guides[name[0]].kit ?? name,
      weighted: !/mat|bench plank|bench knee|band /i.test(name[0]),
    })),
  ];
}
export function exercise(day: Day, date: string, i: number, routine?: Routine) {
  const base = plan[sessionIndex(date, routine)].items[i];
  return options(base)[day.swaps?.[i] ?? 0] ?? base;
}
export function liftHistory(
  days: State["days"],
  date: string,
  index: number,
  routine?: Routine,
) {
  const current = days[date];
  if (!current) return {};
  const name = exercise(current, date, index, routine).name[0];
  let previous: { weight: number; reps: string } | undefined,
    best = 0,
    most = 0;
  for (const d of Object.keys(days)
    .filter((d) => d < date)
    .sort()
    .reverse()) {
    const day = days[d];
    if (plan[sessionIndex(d, routine)].kind !== "gym") continue;
    for (const [k, done] of Object.entries(day.exercises)) {
      if (
        !done ||
        !plan[sessionIndex(d, routine)].items[+k] ||
        exercise(day, d, +k, routine).name[0] !== name
      )
        continue;
      const weight = Number(day.weights[k]),
        reps = day.reps?.[k] || "";
      if (!(weight > 0)) continue;
      previous ??= { weight, reps };
      if (weight > best) {
        best = weight;
        most = 0;
      }
      if (weight === best) most = Math.max(most, +reps);
    }
  }
  const weight = Number(current.weights[index]);
  const pr =
    !!previous &&
    !!current.exercises[index] &&
    (weight > best ||
      (weight === best && most > 0 && Number(current.reps?.[index]) > most));
  return { previous, pr };
}
export function records(state: State, date: string) {
  return holdRecords(state.days, date).concat(
    plan[sessionIndex(date, state.settings.routine)].items.flatMap((_, i) =>
      state.days[date]?.exercises[i] &&
      liftHistory(state.days, date, i, state.settings.routine).pr
        ? [exercise(state.days[date], date, i, state.settings.routine).name[0]]
        : [],
    ),
  );
}
export function consistency(state: State, today: string) {
  const active = new Set(
    Object.keys(state.days).filter(
      (d) => d <= today && state.days[d].checked.training,
    ),
  );
  const frozen = new Set(
    Object.entries(state.settings.freezes ?? {})
      .filter(([m, d]) => d.startsWith(m + "-") && d <= today && !active.has(d))
      .map(([, d]) => d),
  );
  let best = 0,
    current = 0,
    last = "";
  for (const d of [...active, ...frozen].sort()) {
    if (!last || shift(last, 1) !== d) current = 0;
    if (active.has(d)) current++;
    best = Math.max(best, current);
    last = d;
  }
  return {
    current: last < shift(today, -1) ? 0 : current,
    best,
    total: active.size,
    frozen,
  };
}
export function digest(state: State, date: string, today: string) {
  const elapsed = week(date).filter((d) => d <= today);
  let workouts = 0,
    football = 0,
    water = 0,
    study = 0,
    prs = 0;
  for (const d of elapsed) {
    const day = state.days[d];
    if (!day) continue;
    if (day.checked.training) {
      if (plan[sessionIndex(d, state.settings.routine)].kind === "gym")
        workouts++;
      if (plan[sessionIndex(d, state.settings.routine)].kind === "pitch")
        football++;
    }
    water += day.water.reduce((sum, n) => sum + n, 0);
    study += day.studyMinutes ?? 0;
    prs += records(state, d).length;
  }
  return {
    workouts,
    football,
    water: Math.round(water / Math.max(1, elapsed.length)),
    study,
    prs,
  };
}
export function finishFocus(day: Day, now: number): Partial<Day> | undefined {
  const f = day.focus;
  if (!f || f.remaining !== undefined || f.end > now) return;
  if (f.phase === "break") return { focus: undefined };
  const end = f.end + (f.minutes / 5) * 60000;
  return {
    studyMinutes: (day.studyMinutes ?? 0) + f.minutes,
    focus: end > now ? { ...f, end, phase: "break" } : undefined,
  };
}
