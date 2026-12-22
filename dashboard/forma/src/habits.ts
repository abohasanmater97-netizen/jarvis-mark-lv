import { shift, sessionIndex, sessions, week, type Translate } from "./plan.ts";
import type { Config, State } from "./storage.ts";

export type Habit = NonNullable<Config["habits"]>[number];
export const habitId = () =>
  "h" +
  Array.from(crypto.getRandomValues(new Uint8Array(8)), (v) =>
    v.toString(16).padStart(2, "0"),
  ).join("");
export const titleOf = (h: Habit, t: Translate) =>
  h.translations ? t(...h.translations) : h.label;
export const visibleOn = (h: Habit, d: string) =>
  d >= h.start && (!h.archived || d < h.archived);
export function habitWeek(h: Habit, s: State, date: string, today: string) {
  const days = week(date).map((d) => ({
    date: d,
    available: visibleOn(h, d) && d <= today,
    done: d <= today && d >= h.start && !!s.days[d]?.habits?.[h.id],
  }));
  let streak = 0;
  let cursor = date > today ? today : date;
  if (cursor === today && !s.days[cursor]?.habits?.[h.id])
    cursor = shift(cursor, -1);
  while (cursor >= h.start && s.days[cursor]?.habits?.[h.id]) {
    streak++;
    cursor = shift(cursor, -1);
  }
  return { days, streak, count: days.filter((x) => x.done).length };
}

export function suggestion(s: State, date: string, t: Translate) {
  const d = s.days[date];
  if (d?.energy != null && d.energy <= 2)
    return t(
      "Low energy today? Pick one small task and leave room to rest.",
      "طاقتك منخفضة اليوم؟ اختر مهمة صغيرة واترك وقتًا للراحة.",
    );
  if (d?.active && !d.checked.training)
    return t(
      "Your session is still open. Log the sets you finished.",
      "تمرينك ما زال مفتوحًا. سجّل المجموعات التي أنهيتها.",
    );
  const habits = (s.settings.habits ?? []).filter((h) => visibleOn(h, date));
  if (habits.length && habits.every((h) => d?.habits?.[h.id]))
    return t(
      "All your habits are checked off today. See how the week is going in Progress.",
      "أكملت كل عادات اليوم. راجع حصيلة الأسبوع في صفحة التقدم.",
    );
  if (d?.checked.training && !d.water.length)
    return t(
      "Session complete. Log what you drank during training.",
      "أنهيت التمرين. سجّل كمية الماء التي شربتها أثناءه.",
    );
  const near = habits.find(
    (h) =>
      !d?.habits?.[h.id] && habitWeek(h, s, date, date).count === h.target - 1,
  );
  if (near)
    return (
      t(
        "One more check for your weekly goal",
        "تبقّت مرة واحدة لهدفك الأسبوعي",
      ) +
      " · " +
      titleOf(near, t)
    );
  if (habits.length)
    return t(
      "Pair your next habit with something you already do, like breakfast.",
      "اربط عادتك التالية بشيء تفعله يوميًا مثل تناول الفطور.",
    );
  return t(
    "Pick a small habit and choose how many days to do it each week.",
    "اختر عادة بسيطة وحدد عدد أيام تكرارها كل أسبوع.",
  );
}
export const measures = ["training", "habits", "focus", "water"] as const;
export type Measure = (typeof measures)[number];
export function trend(s: State, end: string, measure: Measure) {
  const values = Array.from({ length: 14 }, (_, i) => {
    const date = shift(end, i - 13),
      day = s.days[date];
    let value = 0;
    if (day) {
      if (measure === "habits")
        value = Object.values(day.habits ?? {}).filter(Boolean).length;
      if (measure === "training")
        value = Number(
          !!day.checked.training &&
            sessions[sessionIndex(date, s.settings.routine)].kind !== "rest",
        );
      if (measure === "focus") value = day.studyMinutes ?? 0;
      if (measure === "water") value = day.water.reduce((a, n) => a + n, 0);
    }
    return { date, value };
  });
  const total = (rows: typeof values) =>
    rows.reduce((sum, row) => sum + row.value, 0);
  return {
    values,
    current: total(values.slice(7)),
    previous: total(values.slice(0, 7)),
    max: Math.max(1, ...values.map((row) => row.value)),
  };
}
