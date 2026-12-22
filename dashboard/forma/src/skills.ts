import type { Pair } from "./plan.ts";
import type { State } from "./storage.ts";

export const ids = ["lever", "lsit", "handstand", "flag", "ninety"] as const;
export type Skill = (typeof ids)[number];
type Definition = {
  name: Pair;
  focus: Pair;
  steps: [Pair, Pair, Pair];
  goal: [number, number];
};
export const skills: Record<Skill, Definition> = {
  lever: {
    name: ["Elbow Lever", "الارتكاز على المرفقين"],
    focus: ["Push · Core", "الدفع · الجذع"],
    steps: [
      ["Knee-tucked elbow lever", "ارتكاز مع ضم الركبتين"],
      ["Straddle elbow lever", "ارتكاز مع فتح الساقين"],
      ["Full elbow lever", "ارتكاز كامل على المرفقين"],
    ],
    goal: [10, 15],
  },
  lsit: {
    name: ["L-Sit", "الجلوس بحرف L"],
    focus: ["Core · Compression", "الجذع · ضغط الفخذين نحو الجذع"],
    steps: [
      [
        "Tucked L-sit on parallettes or stable dumbbells",
        "ضم الركبتين على متوازي منخفض أو دمبلين ثابتين",
      ],
      ["One-leg extended L-sit", "مدّ ساق واحدة"],
      ["Full floor L-sit", "الجلوس الكامل بحرف L على الأرض"],
    ],
    goal: [15, 20],
  },
  handstand: {
    name: ["Handstand", "الوقوف على اليدين"],
    focus: ["Shoulders · Balance", "الكتفان · التوازن"],
    steps: [
      ["Wall plank or shoulder taps", "بلانك على الحائط أو لمس الكتفين"],
      ["Chest-to-wall handstand", "الوقوف على اليدين والصدر باتجاه الحائط"],
      ["Freestanding handstand", "الوقوف الحر على اليدين"],
    ],
    goal: [20, 30],
  },
  flag: {
    name: ["Human Flag", "العَلَم البشري"],
    focus: [
      "Obliques · Lats · Shoulder stability",
      "عضلات البطن الجانبية · الظهر العريضة · ثبات الكتفين",
    ],
    steps: [
      [
        "Vertical pole side plank or tuck flag",
        "بلانك جانبي على عمود رأسي أو العَلَم مع ضم الركبتين",
      ],
      ["Straddle flag", "العَلَم مع فتح الساقين"],
      ["Full human flag", "العَلَم البشري الكامل"],
    ],
    goal: [5, 10],
  },
  ninety: {
    name: ["90-Degree Hold", "الثبات بزاوية 90°"],
    focus: [
      "Push · Planche strength · Triceps",
      "الدفع · قوة البلانش · العضلة ثلاثية الرؤوس",
    ],
    steps: [
      ["Pseudo-planche lean", "الميل للأمام في وضع البلانش التحضيري"],
      ["Bent-arm tuck hold", "الثبات بذراعين مثنيتين مع ضم الركبتين"],
      ["Full 90-degree hold", "الثبات الكامل بزاوية 90°"],
    ],
    goal: [5, 10],
  },
};
export const split: readonly (readonly Skill[])[] = [
  ["lever", "ninety"],
  ["handstand"],
  [],
  ["flag", "lsit"],
  ["handstand"],
  [],
  [],
];
export const warmup: Pair[] = [
  ["Wrist circles", "تدوير الرسغين"],
  ["Gentle wrist rocks", "نقل الوزن برفق على الرسغين"],
  ["Shoulder circles & blade squeezes", "تدوير الكتفين وضم لوحي الكتف"],
];
export function levelFor(days: State["days"], date: string, id: Skill) {
  for (const d of Object.keys(days)
    .filter((d) => d <= date)
    .sort()
    .reverse()) {
    const level = days[d].skills?.levels?.[id];
    if (level !== undefined) return level;
  }
  return 0;
}
export function holdStats(
  days: State["days"],
  date: string,
  id: Skill,
  level: number,
  side?: "left" | "right",
) {
  let best = 0,
    pr = false;
  const sets: number[] = [];
  for (const d of Object.keys(days)
    .filter((d) => d <= date)
    .sort()) {
    for (const h of days[d].skills?.sets ?? []) {
      if (h.id !== id || h.level !== level || h.side !== side) continue;
      if (d === date) {
        sets.push(h.seconds);
        if (best && h.seconds > best) pr = true;
      }
      best = Math.max(best, h.seconds);
    }
  }
  return { best, pr, sets };
}
export function holdRecords(days: State["days"], date: string) {
  const records = new Set<string>();
  for (const h of days[date]?.skills?.sets ?? []) {
    if (holdStats(days, date, h.id, h.level, h.side).pr)
      records.add(
        [skills[h.id].name[0], h.level + 1, h.side].filter(Boolean).join(" · "),
      );
  }
  return [...records];
}
