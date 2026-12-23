import { useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  Target,
  BookOpen,
  Check,
  Coffee,
  Droplet,
  Dumbbell,
  GraduationCap,
  Moon,
  Pencil,
  ShowerHead,
  Sunrise,
  Sunset,
  Utensils,
} from "lucide-react";
import { Modal, useApp } from "./context";
import { personalSchedule } from "./personal";
import {
  sessions as plan,
  routineOn,
  schedule,
  subjects,
  weekday,
} from "./plan";
import { FocusControl } from "./Routine";
import { Week } from "./Training";
import { ScheduleEditor } from "./ScheduleEditor";
import { applySchedule } from "./timeline";

const icons: Record<string, typeof Coffee> = {
  wake: Sunrise,
  water: Droplet,
  breakfast: Coffee,
  training: Dumbbell,
  school: GraduationCap,
  shower: ShowerHead,
  study1: BookOpen,
  study2: BookOpen,
  wind: Sunset,
  bed: Moon,
  free: Coffee,
};
export function Timeline() {
  const {
    today,
    date,
    holiday,
    idx,
    day,
    t,
    edit,
    page,
    go,
    pop,
    settings,
    openSetup,
    locked,
  } = useApp();
  const [editing, setEditing] = useState(false);
  const home = page === "today";
  const effective = routineOn(date, settings.routine);
  const base = effective
    ? personalSchedule(
        effective,
        holiday,
        idx,
        weekday(date),
        t,
        day.subjects,
        settings.habits,
        date,
      )
    : schedule(
        holiday,
        idx,
        t,
        day.subjects,
        settings.ar ? settings.schoolAr : settings.school,
      );
  const blocks = applySchedule(
    base.map((b) =>
      b.key === "school" ? { ...b, end: effective?.end ?? "15:35" } : b,
    ),
    settings.scheduleChanges,
    date,
    t,
  );
  const rows = blocks.filter((b) => !b.hidden);
  const doneFor = (key: string) =>
    key.startsWith("habit-") ? day.habits?.[key.slice(6)] : day.checked[key];
  const count = rows.filter((r) => doneFor(r.key)).length;
  function toggle(key: string) {
    if (key.startsWith("habit-")) {
      edit({ habits: { ...day.habits, [key.slice(6)]: !doneFor(key) } });
      return;
    }
    const done = !day.checked[key];
    const checked = { ...day.checked, [key]: done };
    if (key === "training") {
      if (
        !done &&
        Object.values(day.exercises).some(Boolean) &&
        !confirm(
          t(
            "Reopen this session and clear exercise ticks? Weights will be kept.",
            "إعادة فتح الحصة ومسح علامات التمارين مع حفظ الأوزان؟",
          ),
        )
      )
        return;
      edit({
        checked,
        exercises: done ? day.exercises : {},
        active: false,
        timer: undefined,
      });
    } else edit({ checked });
  }
  return (
    <div className="stack">
      {!home && <Week />}
      <section className="card timeline">
        <div className="row pb-4">
          <h2>
            {home && date === today
              ? t("Today’s schedule", "جدول اليوم")
              : t("Daily timeline", "الجدول اليومي")}{" "}
            <span className="counter">
              {count}/{rows.length}
            </span>
          </h2>
          {home && (
            <button className="inline link" onClick={() => go("schedule")}>
              {t("View all", "عرض الكل")}
              <ArrowRight size={15} />
            </button>
          )}
        </div>
        <div className="schedule-actions py-3">
          <button className="btn" onClick={() => setEditing(true)}>
            <Pencil />
            {t("Edit schedule", "تعديل الجدول")}
          </button>
          {!home && (
            <button className="btn" onClick={openSetup}>
              <CalendarDays />
              {t("Weekly routine", "الروتين الأسبوعي")}
            </button>
          )}
        </div>
        {editing && (
          <ScheduleEditor
            key={date}
            rows={blocks}
            close={() => setEditing(false)}
          />
        )}
        {!rows.length && (
          <small>
            {t(
              "No activities. Edit your schedule to add or show one.",
              "لا توجد أنشطة. عدّل الجدول لإضافة نشاط أو إظهاره.",
            )}
          </small>
        )}
        {(home ? rows.slice(0, 6) : rows).map(({ time, key, name, detail }) => {
          const Icon =
            key.startsWith("habit-") || key.startsWith("custom-")
              ? Target
              : icons[key] || Utensils;
          const checked = doneFor(key);
          const study = key === "study1" || key === "study2";
          return (
            <div className={"event " + (checked ? "checked" : "")} key={key}>
              <time dir="ltr">{time}</time>
              <div className="node">
                <Icon size={17} />
              </div>
              <div className="grow min-w-0">
                <div>{name}</div>
                {detail && <small>{detail}</small>}
                {study && <FocusControl slot={key} />}
              </div>
              {study && (!effective || effective.focus === "gcse") && (
                <button
                  className="icon"
                  aria-label={t("Change subject", "تغيير المادة")}
                  onClick={() => pop(key)}
                >
                  <Pencil size={15} />
                </button>
              )}
              {key === "training" && !home && (
                <button
                  className="icon"
                  title={t(...plan[idx].name)}
                  onClick={() => go("training")}
                >
                  <ArrowRight />
                </button>
              )}
              <button
                className="tick"
                aria-label={name}
                role="checkbox"
                disabled={locked}
                aria-checked={!!checked}
                onClick={() => toggle(key)}
              >
                <span>{checked && <Check size={14} />}</span>
              </button>
            </div>
          );
        })}
        {!home && (
          <div className="stack py-4">
            <small>
              {t("Focused today", "دقائق التركيز")} · {day.studyMinutes ?? 0}{" "}
              {t("min", "د")}
            </small>
            <label>
              {t("Daily notes", "ملاحظات اليوم")}
              <textarea
                maxLength={3000}
                disabled={locked}
                value={day.notes ?? ""}
                onChange={(e) => edit({ notes: e.target.value })}
              />
            </label>
          </div>
        )}
      </section>
    </div>
  );
}
export function SubjectModal({ slot }: { slot: "study1" | "study2" }) {
  const { day, t, edit, pop } = useApp();
  return (
    <Modal title={t("Revision subject", "مادة المراجعة")}>
      <div className="grid grid-cols-2 gap-2">
        {subjects.map((s, i) => (
          <button
            className="btn"
            key={i}
            onClick={() => {
              edit({ subjects: { ...day.subjects, [slot]: i } });
              pop(null);
            }}
          >
            {t(...s)}
          </button>
        ))}
      </div>
    </Modal>
  );
}
