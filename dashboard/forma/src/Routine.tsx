import { useEffect, useState } from "react";
import {
  BarChart3,
  Check,
  Pause,
  Play,
  RotateCcw,
  Snowflake,
  Sunrise,
  Timer,
  X,
} from "lucide-react";
import { Modal, useApp } from "./context";
import { digest } from "./metrics";
import { shift, week } from "./plan";
export function Readiness() {
  const { t, today, date, day, edit } = useApp();
  const [hours, set] = useState(String(day.sleep ?? 8));
  const [open, show] = useState(false);
  useEffect(() => set(String(day.sleep ?? 8)), [day.sleep]);
  if (date !== today) return null;
  const low =
    day.energy !== undefined && (day.energy <= 2 || (day.sleep ?? 8) < 7);
  if (!open && (day.energy || day.skipReadiness))
    return (
      <div className="ready-done row">
        <button className="inline" onClick={() => show(true)}>
          <Sunrise size={16} />
          {day.energy
            ? day.sleep +
              t(" h sleep · Energy ", " س نوم · الطاقة ") +
              day.energy +
              "/5"
            : t("Daily check-in", "المتابعة اليومية")}
        </button>
        {low && (
          <small>
            {t(
              "Take it easy today. Try mobility or rest.",
              "خفف المجهود اليوم. جرّب تمارين المرونة أو الراحة.",
            )}
          </small>
        )}
      </div>
    );
  const valid = hours !== "" && +hours >= 0 && +hours <= 24;
  return (
    <section className="readiness row">
      <div className="inline">
        <Sunrise size={18} className="accent" />
        <b>{t("Morning check-in", "متابعة الصباح")}</b>
      </div>
      <label className="inline">
        {t("Sleep (h)", "النوم (س)")}
        <input
          type="number"
          inputMode="decimal"
          step=".5"
          value={hours}
          min="0"
          max="24"
          onChange={(e) => set(e.target.value)}
        />
      </label>
      <div className="inline energy">
        <small>{t("Energy", "الطاقة")}</small>
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            disabled={!valid}
            aria-label={t("Energy ", "الطاقة ") + n}
            className={"btn " + (day.energy === n ? "selected" : "")}
            onClick={() => {
              edit({ energy: n, sleep: +hours, skipReadiness: false });
              show(false);
            }}
          >
            {n}
          </button>
        ))}
      </div>
      <button
        className="icon"
        aria-label={t("Skip check-in", "تخطي المتابعة")}
        onClick={() => {
          if (!day.energy) edit({ skipReadiness: true });
          show(false);
        }}
      >
        <X size={16} />
      </button>
    </section>
  );
}
export function FocusControl({ slot }: { slot: "study1" | "study2" }) {
  const { t, day, locked, edit } = useApp();
  const [open, show] = useState(false);
  const [now, tick] = useState(Date.now);
  const f = day.focus;
  const active = f?.slot === slot;
  useEffect(() => {
    if (active) {
      tick(Date.now());
      const id = setInterval(() => tick(Date.now()), 500);
      return () => clearInterval(id);
    }
  }, [active]);
  const remaining = f ? Math.max(0, f.remaining ?? f.end - now) : 0;
  const seconds = Math.ceil(remaining / 1000);
  const clock =
    String(Math.floor(seconds / 60)).padStart(2, "0") +
    ":" +
    String(seconds % 60).padStart(2, "0");
  return (
    <div className="study-tools">
      {active ? (
        <>
          <span className="accent">
            {f.phase === "break" ? t("Break", "راحة") : t("Focus", "تركيز")}{" "}
            <bdi>{clock}</bdi>
          </span>
          <button
            className="icon"
            aria-label={
              f.remaining !== undefined
                ? t("Resume", "متابعة")
                : t("Pause", "إيقاف مؤقت")
            }
            disabled={remaining === 0}
            onClick={() =>
              edit({
                focus:
                  f.remaining !== undefined
                    ? {
                        ...f,
                        end: Date.now() + f.remaining,
                        remaining: undefined,
                      }
                    : { ...f, remaining: Math.max(0, f.end - Date.now()) },
              })
            }
          >
            {f.remaining !== undefined ? (
              <Play size={14} />
            ) : (
              <Pause size={14} />
            )}
          </button>
          <button
            className="icon"
            aria-label={t("Cancel timer", "إلغاء المؤقت")}
            onClick={() => edit({ focus: undefined })}
          >
            <RotateCcw size={14} />
          </button>
        </>
      ) : open && !f ? (
        <>
          {([25, 50] as const).map((minutes) => (
            <button
              className="btn"
              key={minutes}
              onClick={() => {
                show(false);
                tick(Date.now());
                edit({
                  focus: {
                    slot,
                    minutes,
                    end: Date.now() + minutes * 60000,
                    phase: "focus",
                  },
                });
              }}
            >
              <bdi>
                {minutes}/{minutes / 5}
              </bdi>
            </button>
          ))}
          <button
            className="icon"
            aria-label={t("Close", "إغلاق")}
            onClick={() => show(false)}
          >
            <X size={14} />
          </button>
        </>
      ) : (
        <button
          className="link inline"
          disabled={locked || !!f}
          onClick={() => show(true)}
        >
          <Timer size={14} />
          {t("Focus timer", "مؤقت التركيز")}
        </button>
      )}
    </div>
  );
}
export function Weekly() {
  const { t, state, date, today, fmt } = useApp();
  const [show, set] = useState(false);
  const stats = digest(state, date, today),
    days = week(date);
  const items = [
    [
      state.settings.routine
        ? t("Strength workouts", "تمارين القوة")
        : t("Gym workouts", "تمارين النادي"),
      stats.workouts,
    ],
    [t("Football sessions", "حصص كرة القدم"), stats.football],
    [
      t("Daily water average", "متوسط الماء اليومي"),
      stats.water + t(" ml", " مل"),
    ],
    [
      state.settings.routine && state.settings.routine.focus !== "gcse"
        ? t("Focus time", "وقت التركيز")
        : t("GCSE study", "دراسة GCSE"),
      Number((stats.study / 60).toFixed(2)) + t(" h", " س"),
    ],
    [t("Personal records", "أرقام شخصية"), stats.prs],
  ];
  return (
    <>
      <button className="btn w-full" onClick={() => set(true)}>
        <BarChart3 />
        {t("Weekly summary", "ملخص الأسبوع")}
      </button>
      {show && (
        <Modal
          title={t("Weekly summary", "ملخص الأسبوع")}
          close={() => set(false)}
        >
          <p>
            {fmt(days[0])} – {fmt(days[6])}
          </p>
          {items.map(([label, value]) => (
            <div className="row summary-stat" key={label}>
              <span>{label}</span>
              <strong>{value}</strong>
            </div>
          ))}
          <small>
            {t(
              "Water includes all elapsed days this week, including days with no drinks logged.",
              "يشمل متوسط الماء الأيام المنقضية من الأسبوع بما فيها الأيام دون تسجيل.",
            )}
          </small>
        </Modal>
      )}
    </>
  );
}
export function Freeze() {
  const { date, settings, state, t, today, configure, fmt } = useApp();
  const [open, show] = useState(false);
  const eligible =
    date === today &&
    !state.days[today]?.checked.training &&
    state.days[shift(today, -2)]?.checked.training &&
    !state.days[shift(today, -1)]?.checked.training
      ? shift(today, -1)
      : date;
  const [selected, pick] = useState(eligible);
  const month = selected.slice(0, 7),
    used = settings.freezes?.[month];
  const free = !used;
  return (
    <>
      <button
        className="inline link freeze"
        onClick={() => {
          pick(eligible);
          show(true);
        }}
      >
        <Snowflake size={15} />
        {t("Streak freeze", "تجميد التتابع")} ·{" "}
        {settings.freezes?.[date.slice(0, 7)] ? 0 : 1}/1
      </button>
      {open && (
        <Modal
          title={t("Streak freeze", "تجميد التتابع")}
          close={() => show(false)}
        >
          <p>
            {t(
              "Protect one day per calendar month. It keeps your streak without counting as training.",
              "احمِ يومًا واحدًا في كل شهر. يحافظ التجميد على التتابع دون احتساب تمرين.",
            )}
          </p>
          <label>
            {t("Day to protect", "اليوم المراد حمايته")}
            <input
              type="date"
              value={selected}
              max={today}
              onChange={(e) => {
                if (e.target.value) pick(e.target.value);
              }}
            />
          </label>
          {used ? (
            <p>{t("Used on ", "استُخدم في ") + fmt(used)}</p>
          ) : state.days[selected]?.checked.training ? (
            <p>{t("Already completed", "مكتمل بالفعل")}</p>
          ) : null}
          <button
            className="btn primary"
            disabled={
              free &&
              (selected > today || !!state.days[selected]?.checked.training)
            }
            onClick={() => {
              const freezes = { ...settings.freezes };
              if (used) delete freezes[month];
              else freezes[month] = selected;
              configure({ freezes });
              show(false);
            }}
          >
            <Check />
            {free
              ? t("Use freeze", "استخدام التجميد")
              : t("Undo freeze", "إلغاء التجميد")}
          </button>
        </Modal>
      )}
    </>
  );
}
