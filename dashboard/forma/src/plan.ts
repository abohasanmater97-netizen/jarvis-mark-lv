export type Translate = (english: string, arabic: string) => string;
export type Pair = [string, string];
export const dateKey = (d = new Date()) =>
  [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
export const localDay = (date: string) => new Date(date + "T12:00:00");
export function shift(date: string, n: number) {
  const d = localDay(date);
  d.setDate(d.getDate() + n);
  return dateKey(d);
}
export const weekday = (date: string) => (localDay(date).getDay() + 6) % 7;
export const week = (date: string) =>
  Array.from({ length: 7 }, (_, i) => shift(date, i - weekday(date)));
const breaks = [
  ["2026-07-23", "2026-09-02"],
  ["2026-09-25", "2026-09-25"],
  ["2026-10-26", "2026-10-30"],
  ["2026-12-21", "2027-01-04"],
  ["2027-02-15", "2027-02-19"],
  ["2027-03-26", "2027-04-12"],
  ["2027-05-03", "2027-05-03"],
  ["2027-05-31", "2027-06-04"],
  ["2027-07-22", "2027-08-31"],
];
export function isHoliday(
  date: string,
  extra: string[] = [],
  mode?: "school" | "holiday",
) {
  if (mode) return mode === "holiday";
  return (
    weekday(date) > 4 ||
    extra.includes(date) ||
    breaks.some(([start, end]) => date >= start && date <= end)
  );
}
export function streaks(days: string[], today: string) {
  const sorted = [...new Set(days.filter((day) => day <= today))].sort();
  let run = 0,
    best = 0;
  sorted.forEach((date, i) => {
    run = i > 0 && shift(sorted[i - 1], 1) === date ? run + 1 : 1;
    best = Math.max(run, best);
  });
  return {
    current: sorted.length && sorted.at(-1)! >= shift(today, -1) ? run : 0,
    best,
    total: sorted.length,
  };
}
const ex = (
  name: Pair,
  kit: Pair,
  sets = 2,
  reps = "10",
  rest = 60,
  weighted = true,
) => ({ name, kit, sets, reps, rest, weighted });
const floor: Pair = ["Exercise mat", "بساط التمرين"],
  db: Pair = ["Dumbbells", "دمبل"],
  cable: Pair = ["Cable station", "جهاز الكابل"];
const plank = ex(
  ["Forearm plank", "بلانك على الساعدين"],
  floor,
  2,
  "25s",
  45,
  false,
);
const dead = ex(
  ["Dead bug", "تمرين الحشرة الميتة"],
  floor,
  2,
  "8/side",
  45,
  false,
);
const curl = ex(["Hammer curl", "ثني الذراعين بقبضة المطرقة"], db, 2, "10", 45);
const leg = ex(
  ["Lying leg raise", "رفع الساقين مستلقيًا"],
  floor,
  2,
  "8",
  45,
  false,
);
const pull = ex(
  ["Lat pulldown", "سحب علوي للظهر"],
  ["Lat pulldown machine", "جهاز السحب العلوي"],
  2,
  "10",
  75,
);
const press = ex(
  ["Triceps pushdown", "دفع الكابل للأسفل للترايسبس"],
  ["Rope cable attachment", "حبل جهاز الكابل"],
  2,
  "12",
  45,
);
const calves = ex(
  ["Standing calf raise", "رفع السمانة واقفًا"],
  ["Low step with rail", "درجة منخفضة بمقبض"],
  2,
  "12",
  45,
  false,
);
const block = (en: string, ar: string, kit: Pair, time: number) =>
  ex([en, ar], kit, 1, time + "m", 45, false);
const pitch: Pair = ["Ball & pitch", "كرة وملعب"],
  space: Pair = ["Open space", "مساحة مفتوحة"];
const warm = [
  block("Joint circles & side steps", "تدوير المفاصل وخطوات جانبية", space, 5),
  block("Leg swings & ball touches", "أرجحة الساقين ولمسات الكرة", pitch, 5),
];
const cool = [
  block("Slow walk", "مشي هادئ", space, 5),
  block("Gentle leg stretches", "إطالات خفيفة للساقين", floor, 5),
];
function session(
  name: Pair,
  minutes: number,
  items: ReturnType<typeof ex>[],
  kind: "gym" | "pitch" | "rest" = "gym",
) {
  return { name, minutes, items, kind };
}
export const plan = [
  session(["Upper Body A", "الجزء العلوي (A)"], 50, [
    ex(
      ["Chest press", "ضغط الصدر"],
      ["Seated chest press machine", "جهاز ضغط الصدر جالسًا"],
      2,
      "10",
      75,
    ),
    ex(
      ["Seated row", "التجديف جالسًا"],
      ["Low cable row with V handle", "كابل منخفض بمقبض مثلث"],
      2,
      "10",
      75,
    ),
    pull,
    ex(["Lateral raise", "رفع جانبي"], db, 2, "12", 45),
    curl,
    press,
    ex(
      ["Kneeling cable crunch", "كرنش بالكابل على الركبتين"],
      ["High cable with rope", "كابل علوي بحبل"],
      2,
      "10",
      45,
    ),
    plank,
  ]),
  session(["Lower Body A", "الجزء السفلي (A)"], 45, [
    ex(
      ["Leg press", "دفع الساقين"],
      ["Seated leg press machine", "جهاز دفع الساقين جالسًا"],
      2,
      "10",
      75,
    ),
    ex(
      ["Hamstring curl", "ثني الركبتين"],
      ["Seated leg curl machine", "جهاز ثني الساقين جالسًا"],
    ),
    ex(["Glute bridge", "جسر الورك"], floor, 2, "12", 60, false),
    ex(["Reverse lunge", "اندفاع خلفي"], space, 2, "8/side", 60, false),
    calves,
    dead,
    leg,
  ]),
  session(
    ["Pitch session", "حصة الملعب"],
    60,
    [
      ...warm,
      block("Match play or passing", "مباراة أو تمرير الكرة", pitch, 40),
      ...cool,
    ],
    "pitch",
  ),
  session(["Upper Body B", "الجزء العلوي (B)"], 50, [
    ex(
      ["Incline dumbbell press", "ضغط الدمبل على مقعد مائل"],
      ["Incline bench & dumbbells", "مقعد مائل ودمبل"],
      2,
      "10",
      75,
    ),
    pull,
    ex(["Single-arm cable row", "سحب الكابل بذراع واحدة"], cable, 2, "8/side"),
    ex(
      ["Rear delt fly", "رفرفة خلفية"],
      ["Reverse pec deck", "جهاز الفراشة العكسي"],
      2,
      "12",
      45,
    ),
    curl,
    press,
    leg,
    dead,
  ]),
  session(["Lower Body B", "الجزء السفلي (B)"], 45, [
    ex(
      ["Goblet squat", "قرفصاء بدمبل أمام الصدر"],
      ["Single dumbbell", "دمبل واحد"],
      2,
      "10",
      75,
    ),
    ex(["Romanian deadlift", "الرفعة الرومانية"], db, 2, "8", 75),
    ex(
      ["Controlled power step-up", "صعود نشط ونزول متحكم به"],
      ["Low stable box", "صندوق منخفض وثابت"],
      2,
      "8/side",
      60,
      false,
    ),
    ex(
      ["Hip thrust", "دفع الورك"],
      ["Padded bench", "مقعد مبطّن"],
      2,
      "12",
      60,
      false,
    ),
    calves,
    ex(["Pallof press", "ضغط بالوف لمقاومة الدوران"], cable, 2, "8/side"),
    plank,
  ]),
  session(
    ["Ball work", "مهارات الكرة"],
    45,
    [
      ...warm,
      block("Close control & turns", "التحكم القريب والدوران", pitch, 10),
      block("Passing & first touch", "التمرير واللمسة الأولى", pitch, 15),
      ...cool,
    ],
    "pitch",
  ),
  session(
    ["Active recovery", "استشفاء نشط"],
    20,
    [
      block("Easy walk or quiet rest", "مشي خفيف أو راحة هادئة", space, 10),
      block("Hip & ankle mobility", "تحريك الورك والكاحل", floor, 5),
      block("Stretch & breathe", "إطالة وتنفّس", floor, 5),
    ],
    "rest",
  ),
];
// Keep the original seven session IDs stable for existing profiles.
export const sessions = [
  ...plan,
  session(["Home strength", "تمارين منزلية"], 25, [
    plan[1].items[2],
    plan[1].items[3],
    dead,
    plank,
  ]),
  session(["Full body", "الجسم كاملًا"], 35, [
    plan[1].items[0],
    plan[0].items[0],
    plan[0].items[1],
    plan[1].items[2],
    dead,
  ]),
];
export function routineOn(
  date: string,
  routine?: import("./storage.ts").Routine,
) {
  const archived = routine?.past?.find((p) => date <= p.until);
  return archived ? (archived.plan ?? undefined) : routine;
}
export function sessionIndex(
  date: string,
  routine?: import("./storage.ts").Routine,
) {
  const i = weekday(date);
  return routineOn(date, routine)?.weekly[i] ?? i;
}
export function prescription(item: ReturnType<typeof ex>, t: Translate) {
  const reps = item.reps
    .replace("m", t(" min", " د"))
    .replace(/s$/, t(" sec", " ث"))
    .replace("/side", t(" each side", " لكل جهة"));
  return item.sets === 1 ? reps : item.sets + " × " + reps;
}
export const subjects: Pair[] = [
  ["Maths", "الرياضيات"],
  ["English", "الإنجليزية"],
  ["Biology", "الأحياء"],
  ["Physics", "الفيزياء"],
  ["Chemistry", "الكيمياء"],
  ["Business", "الأعمال"],
  ["History", "التاريخ"],
  ["Geography", "الجغرافيا"],
  ["Computer science", "علوم الحاسوب"],
  ["Past papers", "نماذج الامتحانات"],
];
export function schedule(
  holiday: boolean,
  day: number,
  t: Translate,
  subjectsToday: Record<string, number>,
  school: string,
) {
  const training = plan[day];
  const block = (time: string, key: string, name: string, detail = "") => ({
    time,
    key,
    name,
    detail,
  });
  const study = (time: string, key: string, index: number) =>
    block(
      time,
      key,
      t("GCSE revision", "مراجعة GCSE") +
        " · " +
        t(...subjects[subjectsToday[key] ?? index]),
      (holiday ? 60 : 35) + t(" min", " دقيقة"),
    );
  const sessionAt = (time: string) =>
    block(
      time,
      "training",
      t(...training.name),
      training.minutes +
        t(" min", " دقيقة") +
        (training.kind === "gym"
          ? t(" · 5 min to gym", " · ٥ دقائق إلى النادي")
          : ""),
    );
  const morning = [
    block(holiday ? "08:30" : "06:45", "wake", t("Wake up", "الاستيقاظ")),
    block(
      holiday ? "08:40" : "06:55",
      "water",
      t("Morning hydration", "شرب الماء صباحًا"),
    ),
    block(
      holiday ? "09:00" : "07:15",
      "breakfast",
      holiday
        ? t("Pre-workout breakfast", "فطور قبل التمرين")
        : t("Breakfast", "الفطور"),
    ),
  ];
  const shower = (time: string) =>
    block(time, "shower", t("Shower & reset", "الاستحمام والاستراحة"));
  const free = (time: string) => block(time, "free", t("Free time", "وقت حر"));
  const dinner = block("19:00", "dinner", t("Dinner", "العشاء"));
  const middle = holiday
    ? [
        sessionAt("10:00"),
        shower("11:10"),
        study("11:45", "study1", day % 6),
        block("13:00", "lunch", t("Lunch", "الغداء")),
        free("13:45"),
        study("16:00", "study2", (day + 1) % 6),
        dinner,
      ]
    : [
        block(
          "08:10",
          "school",
          school,
          t("School & travel · until 15:35", "المدرسة والتنقّل حتى 15:35"),
        ),
        block("15:40", "snack", t("Pre-workout meal", "وجبة قبل التمرين")),
        sessionAt("16:30"),
        shower("17:40"),
        study("18:10", "study1", day % 6),
        dinner,
        study("19:45", "study2", (day + 1) % 6),
        free("20:25"),
      ];
  return [
    ...morning,
    ...middle,
    block(holiday ? "21:45" : "21:00", "wind", t("Wind down", "الاسترخاء")),
    block(holiday ? "22:30" : "21:45", "bed", t("Bedtime", "النوم")),
  ];
}
