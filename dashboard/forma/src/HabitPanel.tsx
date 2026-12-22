import { useState } from "react";
import {
  Activity,
  Check,
  Flame,
  Plus,
  Settings2,
  Share2,
  Sparkles,
  Target,
  Trophy,
  Archive,
} from "lucide-react";
import { useApp, Modal } from "./context";
import {
  habitWeek,
  habitId,
  titleOf,
  visibleOn,
  suggestion,
  trend,
  measures,
  type Habit,
  type Measure,
} from "./habits";
import { shareUrl } from "./Welcome";
import type { Pair } from "./plan";
import "./habits.css";

const ideas: Pair[] = [
  ["Read 10 pages", "قراءة 10 صفحات"],
  ["Walk outside", "المشي في الخارج"],
  ["Plan tomorrow", "التخطيط للغد"],
  ["Practise a skill", "التدرّب على مهارة"],
];
function HabitEditor({ item, close }: { item?: Habit; close: () => void }) {
  const { t, today, settings, configure } = useApp();
  const [label, set] = useState(item ? titleOf(item, t) : "");
  const [target, aim] = useState(item?.target ?? 4);
  const habits = settings.habits ?? [];
  const duplicate = habits.some(
    (h) =>
      h.id !== item?.id &&
      !h.archived &&
      titleOf(h, t).toLowerCase() === label.trim().toLowerCase(),
  );
  function save(archive = false) {
    const id = item?.id ?? habitId();
    const replacement: Habit =
      archive && item
        ? { ...item, archived: today }
        : {
            ...item,
            id,
            start: item?.start ?? today,
            label: label.trim(),
            target,
            translations:
              item && label.trim() === titleOf(item, t)
                ? item.translations
                : undefined,
          };
    configure({
      habits: item
        ? habits.map((h) => (h.id === id ? replacement : h))
        : [...habits, replacement],
    });
    close();
  }
  return (
    <Modal
      close={close}
      title={
        item ? t("Edit habit", "تعديل العادة") : t("New habit", "عادة جديدة")
      }
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          if (!duplicate && label.trim()) save();
        }}
      >
        <label>
          {t("Habit name", "اسم العادة")}
          <input
            maxLength={48}
            required
            dir="auto"
            value={label}
            onChange={(e) => set(e.currentTarget.value)}
            placeholder={t(...ideas[0])}
          />
        </label>
        {duplicate && (
          <p role="alert">
            {t("You already track this habit.", "هذه العادة موجودة بالفعل.")}
          </p>
        )}
        {!item && (
          <div className="flex flex-wrap gap-2">
            {ideas.map((pair) => (
              <button
                className="btn"
                key={pair[0]}
                type="button"
                onClick={() => set(t(...pair))}
              >
                {t(...pair)}
              </button>
            ))}
          </div>
        )}
        <fieldset className="stack">
          <legend>{t("Days per week", "أيام في الأسبوع")}</legend>
          <div className="habit-target">
            {[1, 2, 3, 4, 5, 6, 7].map((n) => (
              <button
                type="button"
                className={"btn " + (target === n ? "selected" : "")}
                aria-pressed={target === n}
                key={n}
                onClick={() => aim(n)}
              >
                {n}
              </button>
            ))}
          </div>
          <small>
            {t(
              "Any days count. Your goal resets each Monday.",
              "اختر أي أيام تناسبك. يبدأ أسبوع جديد كل اثنين.",
            )}
          </small>
        </fieldset>
        <button className="btn primary" disabled={duplicate || !label.trim()}>
          <Check />
          {t("Save habit", "حفظ العادة")}
        </button>
        {item && (
          <button
            className="btn"
            type="button"
            onClick={() => {
              if (
                confirm(
                  t(
                    "Archive this habit? Previous checks stay in Progress.",
                    "أرشفة العادة؟ ستبقى الإنجازات السابقة في صفحة التقدم.",
                  ),
                )
              )
                save(true);
            }}
          >
            <Archive />
            {t("Archive habit", "أرشفة العادة")}
          </button>
        )}
      </form>
    </Modal>
  );
}

export function Habits() {
  const { t, state, settings, day, date, today, edit, locked, fmt } = useApp();
  const [editor, open] = useState<Habit | "add" | null>(null);
  const active = (settings.habits ?? []).filter((h) => visibleOn(h, date));
  const isToday = date === today;
  if (!isToday && !active.length) return null;
  const add = (
    <button className="btn" onClick={() => open("add")}>
      <Plus size={15} />
      {t("Add habit", "أضف عادة")}
    </button>
  );
  return (
    <section className="card stack habit-card">
      <div className="row">
        <h2 className="inline">
          <Target className="accent" />
          {t("My habits", "عاداتي")}
        </h2>
        {isToday && active.length > 0 && add}
      </div>
      {isToday && (
        <div className="habit-tip">
          <Sparkles size={17} />
          <p>{suggestion(state, date, t)}</p>
        </div>
      )}
      {!active.length && add}
      {active.map((h) => {
        const { days, count, streak } = habitWeek(h, state, date, today);
        const done = !!day.habits?.[h.id];
        return (
          <div className="habit-line" key={h.id}>
            <div className="row">
              <button
                role="checkbox"
                aria-checked={done}
                aria-label={titleOf(h, t)}
                disabled={locked}
                className="habit-toggle"
                onClick={() =>
                  edit({ habits: { ...day.habits, [h.id]: !done } })
                }
              >
                <span>{done && <Check size={16} />}</span>
                <bdi>{titleOf(h, t)}</bdi>
              </button>
              {isToday && (
                <button
                  className="icon"
                  aria-label={
                    t("Edit habit", "تعديل العادة") + " " + titleOf(h, t)
                  }
                  onClick={() => open(h)}
                >
                  <Settings2 />
                </button>
              )}
            </div>
            <div className="habit-days">
              {days.map((d) => (
                <span
                  key={d.date}
                  className={
                    (d.done ? "hit " : !d.available ? "off " : "") +
                    (date === d.date ? "now" : "")
                  }
                  title={fmt(d.date)}
                >
                  {fmt(d.date, { weekday: "narrow" })}
                </span>
              ))}
            </div>
            <div className="row">
              <small
                className={"inline " + (count >= h.target ? "accent" : "")}
              >
                {count >= h.target && <Trophy size={14} />}
                <bdi>
                  {count} / {h.target}
                </bdi>
                {count >= h.target
                  ? t("Goal reached", "تحقق الهدف")
                  : t("this week", "هذا الأسبوع")}
              </small>
              {streak > 0 && (
                <small className="inline">
                  <Flame size={14} color="var(--gold)" />
                  {streak} {t(streak === 1 ? "day" : "days", "أيام")}
                </small>
              )}
            </div>
          </div>
        );
      })}
      {editor && (
        <HabitEditor
          item={editor === "add" ? undefined : editor}
          close={() => open(null)}
        />
      )}
    </section>
  );
}

export function Trends() {
  const { state, t, fmt, today } = useApp();
  const [metric, change] = useState<Measure>("training");
  const [preview, show] = useState(false);
  const [copied, status] = useState("");
  const { current, previous, values, max } = trend(state, today, metric);
  const names: Record<Measure, string> = {
    training: t("Sessions", "التمارين"),
    habits: t("Habits", "العادات"),
    focus: t("Focus", "التركيز"),
    water: t("Water", "الماء"),
  };
  const value = (n: number) =>
    metric === "water"
      ? Number((n / 1000).toFixed(3)) + t(" L", " لتر")
      : metric === "focus"
        ? n + t(" min", " د")
        : String(n);
  const range = (a: number, b: number) =>
    fmt(values[a].date, { month: "short", day: "numeric" }) +
    " – " +
    fmt(values[b].date, { month: "short", day: "numeric" });
  const caption =
    metric === "training"
      ? t("Training sessions", "حصص التمرين")
      : metric === "habits"
        ? t("Habit checkmarks", "مرات إكمال العادات")
        : metric === "focus"
          ? t("Focus time", "وقت التركيز")
          : t("Water logged", "الماء المسجّل");
  const summary =
    "Forma · " + range(7, 13) + "\n" + caption + " · " + value(current);
  const delta = current - previous;
  async function send() {
    try {
      if (navigator.share)
        await navigator.share({ title: "Forma", text: summary, url: shareUrl });
      else {
        await navigator.clipboard.writeText(summary + "\n" + shareUrl);
        status(t("Copied", "تم النسخ"));
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError")
        status(
          t("Select and copy the preview above.", "حدّد النص أعلاه وانسخه."),
        );
    }
  }
  return (
    <section className="card stack trend">
      <div className="row">
        <h2 className="inline">
          <Activity className="accent" />
          {t("Last 7 days", "آخر 7 أيام")}
        </h2>
        <button
          className="btn"
          onClick={() => {
            status("");
            show(true);
          }}
        >
          <Share2 size={15} />
          {t("Share", "مشاركة")}
        </button>
      </div>
      <div className="trend-options">
        {measures.map((k) => (
          <button key={k} aria-pressed={metric === k} onClick={() => change(k)}>
            {names[k]}
          </button>
        ))}
      </div>
      <div className="trend-inner">
        <div aria-live="polite" className="stack">
          <div>
            <p>{caption}</p>
            <strong dir="auto">{value(current)}</strong>
          </div>
          <small>
            {t("Previous 7 days", "الأيام السبعة السابقة")} · {value(previous)}{" "}
            {delta !== 0 && (
              <bdi className="accent">
                ({delta > 0 ? "+" : "−"}
                {value(Math.abs(delta))})
              </bdi>
            )}
          </small>
        </div>
        <div className="trend-plot">
          {[0, 7].map((i) => (
            <div key={i}>
              <div className="trend-bars">
                {values.slice(i, i + 7).map((row) => (
                  <div
                    key={row.date}
                    title={fmt(row.date) + " · " + value(row.value)}
                  >
                    <strong>{value(row.value).split(" ")[0]}</strong>
                    <span
                      style={{
                        height: Math.max(3, (row.value / max) * 68) + "px",
                      }}
                    />
                    <small>{fmt(row.date, { weekday: "narrow" })}</small>
                  </div>
                ))}
              </div>
              <small>{range(i, i + 6)}</small>
            </div>
          ))}
        </div>
      </div>
      {preview && (
        <Modal
          title={t("Share progress", "مشاركة التقدم")}
          close={() => show(false)}
        >
          <p>
            {t(
              "Only this summary and the Forma link will be shared.",
              "ستشارك هذا الملخص ورابط Forma فقط.",
            )}
          </p>
          <div className="share-summary">
            <strong>{summary}</strong>
            <p dir="ltr">{shareUrl}</p>
          </div>
          <button className="btn primary" onClick={send}>
            <Share2 />
            {t("Share or copy", "مشاركة أو نسخ")}
          </button>
          {copied && <p role="status">{copied}</p>}
        </Modal>
      )}
    </section>
  );
}
