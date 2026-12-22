import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  BadgeCheck,
  Check,
  ChevronDown,
  Clock3,
  Dumbbell,
  Feather,
  Flame,
  Layers,
  Play,
  Timer,
  Trophy,
  Volleyball,
} from "lucide-react";
import { Freeze, Weekly } from "./Routine";
import { consistency, exercise, liftHistory, options } from "./metrics";
import {
  sessions as plan,
  prescription,
  week,
  sessionIndex,
  shift,
} from "./plan";
import { ExerciseInfo } from "./ExerciseInfo";
import { Skills } from "./SkillPanel";
import { useApp } from "./context";

export function Hero() {
  const { day, t, idx, start, locked, go, page } = useApp();
  const { kind, name, minutes, items } = plan[idx];
  const Icon =
    kind === "gym" ? Dumbbell : kind === "rest" ? Feather : Volleyball;
  const completed = day.checked.training;
  return (
    <section className={"hero " + kind}>
      {kind !== "gym" && <Icon className="hero-art" />}
      <div className="eyebrow flex items-center gap-2">
        <Icon size={17} />
        {kind === "rest"
          ? t("Recovery day", "يوم التعافي")
          : t("Daily workout", "تمرين اليوم")}
      </div>
      <h2>{t(...name)}</h2>
      <div className="flex items-center gap-2 meta">
        <Clock3 size={16} />
        {minutes} {t("min", "دقيقة")}
        <span className="dot" />
        <Layers size={16} />
        {items.length} {t("exercises", "تمارين")}
      </div>
      <div className="hero-actions">
        <button
          className="btn primary"
          onClick={() => (locked || completed ? go("training") : start())}
          disabled={page === "training" && (locked || completed)}
        >
          {completed ? <BadgeCheck /> : <Play fill="currentColor" />}
          {completed
            ? t("Session complete", "اكتملت الحصة")
            : locked
              ? t("Preview session", "معاينة الحصة")
              : day.active
                ? t("Resume workout", "متابعة التمرين")
                : t("Start workout", "بدء التمرين")}
        </button>
        {kind === "gym" && (!day.active || day.skills?.timer) && (
          <button className="btn" onClick={() => go("training")}>
            <Timer />
            {t("Skills", "المهارات")}
          </button>
        )}
      </div>
    </section>
  );
}
export function Week({ training = false }: { training?: boolean }) {
  const { date, select, t, fmt, state, today } = useApp();
  return (
    <div className={"week " + (training ? "split" : "")}>
      {week(date).map((d) => {
        const i = sessionIndex(d, state.settings.routine);
        const kind = plan[i].kind;
        const Icon = state.days[d]?.checked.training
          ? BadgeCheck
          : kind === "rest"
            ? Feather
            : kind === "gym"
              ? Dumbbell
              : Volleyball;
        return (
          <button
            key={d}
            className={d === date ? "selected" : ""}
            aria-pressed={date === d}
            onClick={() => select(d)}
            title={t(...plan[i].name)}
          >
            <small>{fmt(d, { weekday: "short" })}</small>
            <b className={d === today ? "accent" : ""}>{Number(d.slice(-2))}</b>
            {training && (
              <>
                <Icon size={17} />
                <span>{t(...plan[i].name)}</span>
              </>
            )}
          </button>
        );
      })}
    </div>
  );
}
export function Streak() {
  const { t, today, date, state, fmt, select, go, page } = useApp();
  const days = Object.keys(state.days).filter(
    (d) => state.days[d].checked.training,
  );
  const { current, best, total, frozen } = consistency(state, today);
  return (
    <section className="card stack">
      <div className="row">
        <h2 className="inline">
          <Flame className="accent" />
          {t("Training streak", "تتابع التدريب")}
        </h2>
        <span className="inline muted text-xs">
          <Trophy size={15} />
          {t("Best", "الأفضل")} {best}
        </span>
      </div>
      <div className="flex items-baseline gap-2">
        <strong className="metric">{current}</strong>
        {t(current === 1 ? "day" : "days", "أيام")}{" "}
        <span className="muted text-xs ms-auto">
          {total} {t("total days", "يومًا إجمالًا")}
        </span>
      </div>
      <div className="dots">
        {week(date).map((d) => {
          const done = days.includes(d),
            missed = d < today && d >= state.settings.first && !done;
          return (
            <button
              key={d}
              onClick={() => {
                select(d);
                go("training");
              }}
              title={
                fmt(d) +
                " · " +
                (done
                  ? t("Complete", "مكتمل")
                  : frozen.has(d)
                    ? t("Protected", "محمي")
                    : missed
                      ? t("Missed", "فائت")
                      : t("No log", "بدون تسجيل"))
              }
              className={
                done
                  ? "done"
                  : frozen.has(d)
                    ? "protected"
                    : missed
                      ? "missed"
                      : today === d
                        ? "now"
                        : ""
              }
            >
              <small>{fmt(d, { weekday: "short" })}</small>
              <span>
                {done ? (
                  <Check size={15} />
                ) : frozen.has(d) ? (
                  "❄"
                ) : missed ? (
                  "–"
                ) : (
                  Number(d.slice(-2))
                )}
              </span>
            </button>
          );
        })}
      </div>
      <Freeze />
      <Weekly />
      {best > 0 && !current && (
        <p>
          {t(
            "A fresh start. Your past sessions are still here.",
            "بداية جديدة. حصصك السابقة محفوظة.",
          )}
        </p>
      )}
      {page === "progress" && (
        <div className="row">
          <button className="btn" onClick={() => select(shift(date, -7))}>
            {t("Previous week", "الأسبوع السابق")}
          </button>
          <button className="btn" onClick={() => select(shift(date, 7))}>
            {t("Next week", "الأسبوع التالي")}
          </button>
        </div>
      )}
    </section>
  );
}
function RestTimer({ seconds, index }: { seconds: number; index: number }) {
  const { day, edit, t, locked } = useApp();
  const end = day.timer?.index === index ? day.timer.end : 0;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!end || end <= Date.now()) return;
    const id = setInterval(() => {
      setNow(Date.now());
      if (Date.now() >= end) clearInterval(id);
    }, 250);
    return () => clearInterval(id);
  }, [end]);
  const left = Math.max(0, Math.ceil((end - now) / 1000));
  return (
    <button
      className="btn"
      disabled={locked}
      onClick={() => {
        setNow(Date.now());
        edit({
          timer: left ? undefined : { index, end: Date.now() + seconds * 1000 },
        });
      }}
    >
      <Timer />
      {end && !left ? t("Ready · ", "جاهز · ") : ""}
      {left
        ? t("Stop", "إيقاف") + " " + left
        : t("Rest", "راحة") + " " + seconds}
      {t("s", " ث")}
    </button>
  );
}
export function Training() {
  const { state, t, day, idx, edit, locked, toast, start, date } = useApp();
  const session = plan[idx];
  const [open, setOpen] = useState(() =>
    day.active ? session.items.findIndex((_, i) => !day.exercises[i]) : -1,
  );
  const count = session.items.filter((_, i) => day.exercises[i]).length;
  function focus(i: number) {
    setOpen(i);
    if (i >= 0)
      setTimeout(
        () =>
          document
            .getElementById("exercise-" + i)
            ?.scrollIntoView({ behavior: "smooth", block: "center" }),
        120,
      );
  }
  useEffect(() => {
    if (day.active && open >= 0 && !day.skills?.timer) focus(open);
  }, [date]);
  function swap(i: number, choice: number) {
    if (locked || day.exercises[i]) return;
    const weights = { ...day.weights },
      reps = { ...day.reps };
    delete weights[i];
    delete reps[i];
    edit({
      swaps: { ...day.swaps, [i]: choice },
      weights,
      reps,
      timer: undefined,
    });
  }
  function mark(i: number) {
    const exercises: Record<number, boolean> = {
      ...day.exercises,
      [i]: !day.exercises[i],
    };
    const next = session.items.findIndex((_, n) => n > i && !exercises[n]);
    const remaining =
      next < 0 ? session.items.findIndex((_, n) => !exercises[n]) : next;
    const complete = remaining < 0;
    edit({
      exercises,
      active: !complete,
      timer: undefined,
      checked: { ...day.checked, training: complete },
    });
    if (exercises[i]) {
      navigator.vibrate?.(25);
      toast(
        complete
          ? t("Session complete", "اكتملت الحصة")
          : t("Exercise complete", "اكتمل التمرين"),
      );
      focus(remaining);
    }
  }
  return (
    <div className="stack">
      <Week training />
      <Skills />
      <div className="columns">
        <section className="card">
          <div className="row mb-3">
            <h2>{t(...session.name)}</h2>
            <small>
              {session.minutes} {t("min", "د")} · {count} /{" "}
              {session.items.length}
            </small>
          </div>
          <div className="track">
            <div
              style={{ width: (count / session.items.length) * 100 + "%" }}
            />
          </div>
          <p className="my-4">
            {idx === 7
              ? t(
                  "Clear a space, warm up gently and use a mat. Stop if it hurts.",
                  "أخلِ مساحة وأحمِ جسمك بلطف واستخدم بساطًا وتوقف عند الألم.",
                )
              : session.kind === "gym"
                ? t(
                    "Warm up for 5–10 min. Train with a qualified adult. Use light loads, lower for 2 seconds and lift smoothly. Stop if it hurts. Cool down gently.",
                    "أحمِ جسمك ٥–١٠ دقائق وتدرّب بإشراف مختص. استخدم أوزانًا خفيفة واخفضها خلال ثانيتين ثم ارفعها بسلاسة. توقف عند الألم واختتم بتهدئة خفيفة.",
                  )
                : session.kind === "pitch"
                  ? t(
                      "First 10 min to warm up, last 10 min to cool down. No running required.",
                      "أول عشر دقائق للإحماء وآخر عشر للتهدئة. الجري اختياري.",
                    )
                  : t(
                      "Keep it easy. A full day off counts too.",
                      "خذ الأمور بهدوء. الراحة التامة تُحتسب أيضًا.",
                    )}
          </p>
          {!day.active && !day.checked.training && !locked && (
            <button
              className="btn primary w-full mb-4"
              onClick={() => {
                start();
                focus(0);
              }}
            >
              <Play />
              {t("Start workout", "بدء التمرين")}
            </button>
          )}
          {day.checked.training && (
            <p className="accent mb-3">
              {t("Session logged ✓", "تم تسجيل الحصة ✓")}
            </p>
          )}
          {session.items.map((base, i) => {
            const item = exercise(day, date, i, state.settings.routine);
            const { previous, pr } = liftHistory(
              state.days,
              date,
              i,
              state.settings.routine,
            );
            return (
              <div
                key={i}
                id={"exercise-" + i}
                className={"exercise " + (open === i ? "open" : "")}
              >
                <button
                  aria-expanded={open === i}
                  className="row w-full text-start"
                  onClick={() => focus(i === open ? -1 : i)}
                >
                  <span className={"num " + (day.exercises[i] ? "filled" : "")}>
                    {day.exercises[i] ? <Check size={16} /> : i + 1}
                  </span>
                  <span className="grow">
                    {t(...item.name)}
                    {pr && (
                      <span
                        className="pr"
                        title={t("Personal record", "رقم شخصي")}
                      >
                        PR
                      </span>
                    )}
                    <small className="block mt-1">
                      {prescription(item, t)} · {item.rest}
                      {t("s rest", " ث راحة")}
                    </small>
                  </span>
                  <ChevronDown size={18} />
                </button>
                <ExerciseInfo
                  choices={idx === 7 ? [base] : options(base)}
                  selected={day.swaps?.[i] ?? 0}
                  onSwap={
                    locked ||
                    day.exercises[i] ||
                    day.weights[i] ||
                    day.reps?.[i] ||
                    day.timer
                      ? undefined
                      : (choice) => {
                          swap(i, choice);
                          setOpen(i);
                        }
                  }
                />
                {open === i && (
                  <motion.div
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="stack pt-4"
                  >
                    <p>
                      {t(...item.kit)} · {prescription(item, t)}
                    </p>
                    {session.kind === "gym" && (
                      <small>
                        {t(
                          "Rest between sets. Mark done after the last set.",
                          "استرح بين الجولات واضغط تم بعد الجولة الأخيرة.",
                        )}
                      </small>
                    )}
                    {session.kind === "gym" && idx !== 7 && (
                      <label className="swap inline">
                        {t("Swap", "تبديل")}
                        <select
                          disabled={locked || !!day.exercises[i]}
                          value={day.swaps?.[i] ?? 0}
                          onChange={(e) => swap(i, Number(e.target.value))}
                        >
                          {options(base).map((alt, n) => (
                            <option key={n} value={n}>
                              {t(...alt.name)}
                            </option>
                          ))}
                        </select>
                      </label>
                    )}
                    {item.weighted && (
                      <>
                        {previous && (
                          <small className="accent">
                            {t("Last session", "آخر حصة")} · {previous.weight}{" "}
                            {t("kg", "كغ")}
                            {previous.reps ? " × " + previous.reps : ""}
                          </small>
                        )}
                        <div className="grid grid-cols-2 gap-3">
                          <label>
                            {t("Weight (kg)", "الوزن (كغ)")}
                            <input
                              type="number"
                              inputMode="decimal"
                              min="0"
                              step="0.5"
                              disabled={locked}
                              value={day.weights[i] ?? ""}
                              onChange={(e) => {
                                if (+e.target.value >= 0)
                                  edit({
                                    weights: {
                                      ...day.weights,
                                      [i]: e.target.value,
                                    },
                                    active: true,
                                  });
                              }}
                            />
                          </label>
                          <label>
                            {t("Reps", "التكرارات")}
                            <input
                              type="number"
                              inputMode="numeric"
                              step="1"
                              min="1"
                              disabled={locked}
                              value={day.reps?.[i] ?? ""}
                              onChange={(e) => {
                                if (
                                  !e.target.value ||
                                  (+e.target.value > 0 &&
                                    Number.isInteger(+e.target.value))
                                )
                                  edit({
                                    reps: { ...day.reps, [i]: e.target.value },
                                  });
                              }}
                            />
                          </label>
                        </div>
                      </>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <RestTimer seconds={item.rest} index={i} />
                      <button
                        className="btn primary grow"
                        disabled={locked}
                        onClick={() => mark(i)}
                      >
                        {day.exercises[i]
                          ? t("Undo", "تراجع")
                          : t("Done", "تم")}
                        <Check />
                      </button>
                    </div>
                  </motion.div>
                )}
              </div>
            );
          })}
        </section>
        <div className="stack">
          <Streak />
          <section className="card stack">
            <h2>{t("This week", "هذا الأسبوع")}</h2>
            {week(date).map((d) => (
              <ProgramDay
                key={d}
                date={d}
                i={sessionIndex(d, state.settings.routine)}
              />
            ))}
            <p>
              {t(
                "Optional conditioning: easy cycling, a brisk walk or mobility. Rest whenever you need it.",
                "يمكنك ركوب الدراجة بهدوء أو المشي السريع أو تمارين المرونة. استرح عند الحاجة.",
              )}
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
function ProgramDay({ date, i }: { date: string; i: number }) {
  const { t, select, fmt, state, date: currentDate } = useApp();
  return (
    <button
      className={"row " + (date === currentDate ? "accent" : "")}
      onClick={() => {
        select(date);
        window.scrollTo(0, 0);
      }}
    >
      <small>{fmt(date, { weekday: "short" })}</small>
      {t(...plan[i].name)}
      {state.days[date]?.checked.training ? (
        <Check size={17} />
      ) : (
        <small>
          {plan[i].minutes} {t("min", "د")}
        </small>
      )}
    </button>
  );
}
