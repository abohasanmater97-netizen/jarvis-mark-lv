import { ids } from "./skills.ts";
import { openDB } from "idb";
import { z } from "zod";
import { dateKey } from "./plan.ts";
const number = z.number().nonnegative().max(1000000);
const text = z.string().max(5000);
const record = <T extends z.ZodType>(value: T) =>
  z.record(z.string().regex(/^[a-zA-Z0-9_-]{1,40}$/), value);
const stamp = z.number().int().nonnegative().max(8640000000000000);
const level = z.number().int().min(0).max(2);
const hold = z.object({
  id: z.enum(ids),
  level,
  side: z.enum(["left", "right"]).optional(),
});
const skillSession = z.object({
  levels: z.partialRecord(z.enum(ids), level).optional(),
  sets: z
    .array(
      hold.extend({
        seconds: z.number().int().positive().max(3600),
        at: stamp,
      }),
    )
    .optional(),
  timer: hold.extend({ start: stamp, stop: stamp.optional() }).optional(),
});
export const daySchema = z.object({
  habits: record(z.boolean()).optional(),
  warmup: z.array(z.boolean()).length(3).optional(),
  skills: skillSession.optional(),
  updatedAt: stamp.optional(),
  workoutAt: stamp.optional(),
  completedAt: stamp.optional(),
  skipReadiness: z.boolean().optional(),
  sleep: z.number().min(0).max(24).optional(),
  energy: z.number().int().min(1).max(5).optional(),
  notes: text.optional(),
  studyMinutes: number.optional(),
  focus: z
    .object({
      slot: z.enum(["study1", "study2"]),
      minutes: z.union([z.literal(25), z.literal(50)]),
      end: stamp,
      phase: z.enum(["focus", "break"]),
      remaining: stamp.optional(),
    })
    .optional(),
  swaps: record(z.number().int().min(0).max(2)).optional(),
  reps: record(text).optional(),
  checked: record(z.boolean()),
  weights: record(text),
  exercises: record(z.boolean()),
  subjects: record(z.number().int().min(0).max(9)),
  water: z.array(number),
  meals: z.array(
    z.object({
      name: text,
      kcal: number,
      protein: number,
      idea: z.number().int().min(0).max(4).optional(),
    }),
  ),
  mode: z.enum(["school", "holiday"]).optional(),
  active: z.boolean().optional(),
  timer: z.object({ end: z.number(), index: number }).optional(),
});
export type Day = z.infer<typeof daySchema>;
export const emptyDay = (): Day => ({
  checked: {},
  weights: {},
  exercises: {},
  subjects: {},
  water: [],
  meals: [],
});
const date = z.iso.date();
const time = z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/);
const baseRoutine = z.object({
  life: z.enum(["school", "work", "flex"]),
  focus: z.enum(["gcse", "focus", "none"]),
  wake: time,
  bed: time,
  start: time,
  end: time,
  train: time,
  weekly: z.array(z.number().int().min(0).max(8)).length(7),
});
export const routineSchema = baseRoutine.extend({
  past: z
    .array(z.object({ until: date, plan: baseRoutine.nullable() }))
    .optional(),
});
export type Routine = z.infer<typeof routineSchema>;
const scheduleChange = z.object({
  from: date,
  repeat: z.enum(["daily", "weekly", "once"]),
  reset: z.boolean().optional(),
  blocks: record(
    z.object({
      time: time.optional(),
      end: time.optional(),
      name: z.string().trim().min(1).max(100).optional(),
      hidden: z.boolean().optional(),
    }),
  ),
});
export type ScheduleChange = z.infer<typeof scheduleChange>;
export const config = z.object({
  scheduleChanges: z.array(scheduleChange).optional(),
  habits: z
    .array(
      z.object({
        id: z.string().regex(/^h[a-f0-9]{16}$/),
        label: z.string().trim().min(1).max(48),
        translations: z
          .tuple([z.string().max(48), z.string().max(48)])
          .optional(),
        period: z.enum(["morning", "evening"]).optional(),
        target: z.number().int().min(1).max(7),
        start: date,
        archived: date.optional(),
      }),
    )
    .optional(),
  routine: routineSchema.optional(),
  welcomed: z.boolean().optional(),
  setupAnswered: z.boolean().optional(),
  updatedAt: stamp.optional(),
  freezes: record(date).optional(),
  name: text,
  ar: z.boolean(),
  compact: z.boolean(),
  first: date,
  holiday: z.array(date),
  synced: z.array(date),
  url: text,
  water: number.positive(),
  energy: number,
  rest: number,
  protein: number,
  reminders: z.boolean(),
  dismissed: date.optional(),
  school: text,
  schoolAr: text,
  age: text,
  height: text,
  weight: text,
  sex: text,
  location: text,
  locationAr: text,
});
export type Config = z.infer<typeof config>;
export const stateSchema = z.object({
  settings: config,
  checkins: z
    .record(
      date,
      z.object({
        weight: text,
        waist: text,
        notes: text,
        deleted: z.boolean(),
        updatedAt: stamp,
      }),
    )
    .optional(),
  days: z.record(date, daySchema),
});
export type State = z.infer<typeof stateSchema>;
export const key = "forma.state.v1";
export function initial(scoped = false): State {
  const v = scoped ? ({} as ImportMetaEnv) : import.meta.env;
  return {
    settings: {
      name: v.VITE_NAME || "Athlete",
      ar: false,
      compact: false,
      first: dateKey(),
      holiday: [],
      synced: [],
      url: "",
      water: 2750,
      energy: 0,
      rest: 0,
      protein: 0,
      reminders: false,
      school: v.VITE_SCHOOL || "School",
      schoolAr: v.VITE_SCHOOL_AR || "المدرسة",
      age: v.VITE_AGE || "",
      height: v.VITE_HEIGHT || "",
      weight: v.VITE_WEIGHT || "",
      sex: v.VITE_SEX || "",
      location: v.VITE_LOCATION || "",
      locationAr: v.VITE_LOCATION_AR || "",
    },
    days: {},
  };
}
export function read(scope = "") {
  const json = localStorage.getItem(key + scope);
  return json ? stateSchema.parse(JSON.parse(json)) : initial(!!scope);
}
const photo = z
  .string()
  .max(8000000)
  .regex(/^data:image\/jpeg;base64,[A-Za-z0-9+/]+=*$/);
const entry = z.object({
  date,
  weight: text,
  waist: text,
  notes: text,
  photos: z.array(z.union([photo, z.literal("")])).length(4),
});
export type Entry = z.infer<typeof entry>;
const backup = z.object({
  version: z.literal(1),
  state: stateSchema,
  entries: z.array(entry),
});
export type Backup = z.infer<typeof backup>;
const db = (scope: string) =>
  openDB("forma-history" + scope, 1, {
    upgrade(db) {
      db.createObjectStore("entries", { keyPath: "date" });
    },
  });
export async function history(scope = ""): Promise<Entry[]> {
  return (await db(scope)).getAll("entries");
}
export async function writeEntry(item: Entry, scope = "") {
  await (await db(scope)).put("entries", entry.parse(item));
}
export async function removeEntry(date: string, scope = "") {
  await (await db(scope)).delete("entries", date);
}
export async function parseBackup(file: File) {
  const data = backup.parse(JSON.parse(await file.text()));
  if (new Set(data.entries.map((e) => e.date)).size !== data.entries.length)
    throw Error();
  return data;
}
export async function replace(data: Backup, scope = "") {
  const storageKey = key + scope;
  const json = JSON.stringify(data.state);
  const old = localStorage.getItem(storageKey);
  const tx = (await db(scope)).transaction("entries", "readwrite");
  try {
    await tx.store.clear();
    for (const item of data.entries) await tx.store.add(item);
    localStorage.setItem(storageKey, json);
    await tx.done;
  } catch (e) {
    try {
      tx.abort();
    } catch {}
    await tx.done.catch(() => {});
    if (old === null) localStorage.removeItem(storageKey);
    else localStorage.setItem(storageKey, old);
    throw e;
  }
}
export async function download(state: State, entries: Entry[]) {
  const payload: Backup = {
    version: 1,
    state: {
      ...state,
      settings: { ...state.settings, url: "", reminders: false },
    },
    entries,
  };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(payload)], { type: "application/json" }),
  );
  a.download = "forma-" + dateKey() + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
export async function toPhoto(file: File) {
  if (
    file.size > 30000000 ||
    !/^image\/(jpeg|webp|png|heic|heif)$/.test(file.type)
  )
    throw Error();
  const image = await createImageBitmap(file);
  const scale = Math.min(1, 1280 / Math.max(image.width, image.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.width * scale));
  canvas.height = Math.max(1, Math.round(image.height * scale));
  const context = canvas.getContext("2d");
  if (!context) throw Error();
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  image.close();
  return photo.parse(canvas.toDataURL("image/jpeg", 0.85));
}
