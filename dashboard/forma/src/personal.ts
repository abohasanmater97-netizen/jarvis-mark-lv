import type { Routine } from "./storage.ts";
import { sessions, subjects, type Translate } from "./plan.ts";

export const defaultRoutine: Routine = {
  life: "school",
  focus: "gcse",
  wake: "07:00",
  bed: "22:30",
  start: "08:30",
  end: "15:30",
  train: "17:30",
  weekly: [7, 6, 7, 6, 7, 6, 6],
};
export type Activity = "gym" | "home" | "football" | "rest";
export function buildWeek(days: Activity[]) {
  let gym = 0,
    pitch = 0;
  const count = days.filter((d) => d === "gym").length;
  const split = count <= 2 ? [8, 8] : count === 3 ? [0, 1, 8] : [0, 1, 3, 4];
  return days.map((d) =>
    d === "gym"
      ? split[gym++ % split.length]
      : d === "home"
        ? 7
        : d === "football"
          ? pitch++ % 2 === 0
            ? 2
            : 5
          : 6,
  );
}
function mins(s: string) {
  const [h, m] = s.split(":").map(Number);
  return h * 60 + m;
}
const clock = (n: number) =>
  [Math.floor(n / 60) % 24, n % 60]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
function times(r: Routine) {
  const [wake, start, end, train, night] = [
    r.wake,
    r.start,
    r.end,
    r.train,
    r.bed,
  ].map(mins);
  return { wake, start, end, train, bed: night < 240 ? night + 1440 : night };
}
export function problem(r: Routine, t: Translate) {
  const { wake, start, end, train, bed } = times(r);
  if (
    ![wake, start, end, train, bed].every(Number.isFinite) ||
    wake + 360 > bed ||
    bed - wake >= 1440
  )
    return t("Check your wake and bed times.", "تحقق من وقت الاستيقاظ والنوم.");
  const duration = Math.max(...r.weekly.map((i) => sessions[i].minutes)) + 15;
  if (train < wake + 45 || train + duration > bed - 30)
    return t(
      "Leave 45 minutes after waking and time to finish before bed.",
      "اترك 45 دقيقة بعد الاستيقاظ ووقتًا كافيًا لإنهاء التدريب قبل النوم.",
    );
  if (
    r.life !== "flex" &&
    (start < wake + 45 ||
      end <= start ||
      end > bed - 30 ||
      (train < end && train + duration > start))
  )
    return t(
      "Check your daytime hours and choose a training time outside them.",
      "راجع ساعات الدوام واختر وقتًا للتمرين خارجها.",
    );
  return "";
}

export function personalSchedule(
  r: Routine,
  holiday: boolean,
  idx: number,
  day: number,
  t: Translate,
  chosen: Record<string, number>,
) {
  const { wake, start, end, train, bed } = times(r);
  const session = sessions[idx],
    busy = !holiday && r.life !== "flex";
  const rows: { at: number; key: string; name: string; detail: string }[] = [];
  function add(at: number, key: string, name: string, detail = "") {
    rows.push({ at, key, name, detail });
  }
  add(wake, "wake", t("Wake up", "الاستيقاظ"));
  add(wake + 10, "water", t("Morning hydration", "شرب الماء صباحًا"));
  add(wake + 25, "breakfast", t("Breakfast", "الفطور"));
  if (busy)
    add(
      start,
      "school",
      r.life === "school" ? t("School", "المدرسة") : t("Work", "العمل"),
      t("Until ", "حتى ") + r.end,
    );
  add(
    train,
    "training",
    t(...session.name),
    session.minutes + t(" min", " دقيقة"),
  );
  const after = train + session.minutes;
  add(after, "shower", t("Shower & reset", "الاستحمام والاستراحة"));
  add(bed - 30, "wind", t("Wind down", "الاسترخاء"));
  add(bed, "bed", t("Bedtime", "النوم"));
  // Place flexible blocks in the nearest free slot. Lunch can be a school or work break.
  function free(
    prefer: number,
    length: number,
    key: string,
    name: string,
    lunch = false,
  ) {
    const slots: number[] = [];
    for (let n = wake + 50; n + length <= bed - 30; n += 5) {
      if (n < after + 15 && n + length > train) continue;
      if (busy && !lunch && n < end && n + length > start) continue;
      if (
        rows.some(
          (row) =>
            row.key !== "school" && n < row.at + 25 && n + length > row.at,
        )
      )
        continue;
      slots.push(n);
    }
    slots.sort((a, b) => Math.abs(a - prefer) - Math.abs(b - prefer));
    if (slots.length)
      add(slots[0], key, name, key === "study1" ? t("25 min", "25 دقيقة") : "");
  }
  free(Math.max(wake + 210, 780), 25, "lunch", t("Lunch", "الغداء"), true);
  free(Math.max(wake + 480, 1140), 25, "dinner", t("Dinner", "العشاء"));
  if (r.focus !== "none")
    free(
      after + 35,
      25,
      "study1",
      r.focus === "gcse"
        ? t("GCSE revision", "مراجعة GCSE") +
            " · " +
            t(...subjects[chosen.study1 ?? day % 6])
        : t("Focus time", "وقت التركيز"),
    );
  return rows
    .sort((a, b) => a.at - b.at)
    .map(({ at, ...rest }) => ({ time: clock(at), ...rest }));
}

export function changeRoutine(
  current: Routine | undefined,
  next: Routine,
  until: string,
): Routine {
  const { past = [], ...old } = current ?? ({} as Routine);
  const { past: ignored, ...replacement } = next;
  if (current && JSON.stringify(old) === JSON.stringify(replacement))
    return current;
  // Repeated edits before a switch takes effect must keep the actual earlier schedule.
  const existing = past.find((item) => item.until >= until);
  const before = existing ? existing.plan : current ? old : null;
  return {
    ...replacement,
    past: [
      ...past.filter((item) => item.until < until),
      { until, plan: before },
    ],
  };
}
