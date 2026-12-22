import { ExerciseInfo } from "./ExerciseInfo";
import { useState, useEffect } from "react";
import {
  ChevronDown,
  Timer,
  Check,
  Undo2,
  StopCircle,
  BookOpen,
  Target,
} from "lucide-react";
import { useApp, Modal } from "./context";
import {
  skills,
  ids,
  split,
  holdStats,
  levelFor,
  warmup,
  type Skill,
} from "./skills";

function Goal({ id }: { id: Skill }) {
  const { t } = useApp();
  return (
    <bdi>
      {skills[id].goal.join("–")}
      {t("s", " ث")}
      {id === "flag"
        ? t(" per side", " لكل جهة")
        : id === "handstand"
          ? t(" controlled", " بتحكّم")
          : t(" clean", " بإتقان")}
    </bdi>
  );
}
function Library({ close }: { close: () => void }) {
  const { t, state, date } = useApp();
  return (
    <Modal title={t("Calisthenics skills", "مهارات الكاليستنكس")} close={close}>
      {ids.map((id) => {
        const s = skills[id],
          level = levelFor(state.days, date, id);
        return (
          <section className="skill-guide" key={id}>
            <div className="row">
              <strong>{t(...s.name)}</strong>
              <small className="accent">
                <Goal id={id} />
              </small>
            </div>
            <small>{t(...s.focus)}</small>
            <ol>
              {s.steps.map((label, i) => {
                const best = (side?: "left" | "right") =>
                  holdStats(state.days, date, id, i, side).best;
                const record =
                  id === "flag"
                    ? t("Left ", "يسار ") +
                      best("left") +
                      t("s · Right ", " ث · يمين ") +
                      best("right")
                    : best();
                return (
                  <li key={i} className={i === level ? "accent" : ""}>
                    {t(...label)}
                    {(
                      id === "flag" ? best("left") || best("right") : record
                    ) ? (
                      <small>
                        {" "}
                        · {t("Best ", "الأفضل ")}
                        {record}
                        {t("s", " ث")}
                      </small>
                    ) : null}
                  </li>
                );
              })}
            </ol>
            <ExerciseInfo
              choices={[{ name: s.name, kit: s.focus }]}
              skill={id}
              level={level}
            />
          </section>
        );
      })}
    </Modal>
  );
}

export function Skills() {
  const { day, date, idx, t, edit, locked, state } = useApp();
  const pair: readonly Skill[] = split[idx] ?? ["handstand"],
    session = day.skills ?? {},
    timer = session.timer;
  const [open, expand] = useState(!day.active || !!timer);
  const [library, show] = useState(false);
  const [selection, select] = useState<Skill>(pair[0] ?? "lever");
  const [hand, setHand] = useState<"left" | "right">("left");
  const [manual, input] = useState<string | null>(null);
  const [now, tick] = useState(Date.now);
  const id = timer?.id ?? selection;
  const s = skills[id],
    level = timer?.level ?? levelFor(state.days, date, id);
  const side = id === "flag" ? (timer?.side ?? hand) : undefined;
  const stats = holdStats(state.days, date, id, level, side);
  const best = (which: "left" | "right") =>
    holdStats(state.days, date, id, level, which).best;
  const achieved =
    (side ? Math.min(best("left"), best("right")) : stats.best) >= s.goal[0];
  const warm = day.warmup ?? [false, false, false];
  const ready = warm.every(Boolean);
  const disabled = locked || !ready;
  const sec = t("s", " ث");
  const running = !!timer && !timer.stop;
  const elapsed = timer
    ? Math.floor(((timer.stop ?? now) - timer.start) / 1000)
    : 0;
  const value = manual ?? (timer?.stop ? String(Math.max(0, elapsed)) : "");
  const title = t("Calisthenics skills", "مهارات الكاليستنكس");
  useEffect(() => {
    if (timer) {
      expand(true);
      input(null);
    }
    if (!running) return;
    tick(Date.now());
    const token = window.setInterval(() => tick(Date.now()), 150);
    return () => clearInterval(token);
  }, [running, timer?.start]);
  function log() {
    const seconds = Number(value);
    if (
      disabled ||
      running ||
      !Number.isInteger(seconds) ||
      seconds < 1 ||
      seconds > 3600
    )
      return;
    const sets = [
      ...(session.sets ?? []),
      { id, level, side, seconds, at: Date.now() },
    ];
    edit({
      skills: {
        ...session,
        timer: undefined,
        levels: { ...session.levels, [id]: level },
        sets,
      },
    });
    select(id);
    if (side) setHand(side);
    input(null);
  }
  function undo() {
    const sets = [...(session.sets ?? [])];
    const index = sets.findLastIndex(
      (h) => h.id === id && h.level === level && h.side === side,
    );
    if (index >= 0) {
      sets.splice(index, 1);
      edit({ skills: { ...session, sets } });
    }
  }
  const timerReadout =
    elapsed < 0
      ? t("Get ready ", "استعد ") + -elapsed
      : Math.min(3600, elapsed) + sec;
  return (
    <section className="card skill-panel">
      <div className="row skill-top">
        <button
          className="skill-toggle"
          aria-expanded={pair.length ? open : undefined}
          onClick={() => (pair.length ? expand(!open) : show(true))}
        >
          <Target className="accent" size={21} />
          <span>
            <strong>{title}</strong>
            <small>
              {pair.length
                ? pair.map((k) => t(...skills[k].name)).join(" · ")
                : t("Practise on gym days", "التدريب في أيام الصالة")}
            </small>
          </span>
          {pair.length > 0 && (
            <ChevronDown className={open ? "turned" : ""} size={17} />
          )}
        </button>
        <button className="btn" onClick={() => show(true)}>
          <BookOpen />
          {t("All 5", "عرض الكل")}
        </button>
      </div>
      {library && <Library close={() => show(false)} />}
      {pair.length > 0 && open && (
        <>
          <div className="skill-plan">
            {id === "handstand"
              ? t(
                  "10 min of balance practice at the start, while wrists and shoulders are fresh.",
                  "تدرّب على التوازن لمدة 10 دقائق في البداية قبل إجهاد الرسغين والكتفين.",
                )
              : t(
                  "Before lifting or as a 10–12 min finisher · 3–4 sets per skill · 5–15s each · 60–90s rest",
                  "قبل الأوزان أو في آخر 10–12 دقيقة · 3–4 مجموعات لكل مهارة · 5–15 ث لكل ثبات · راحة 60–90 ث",
                )}
          </div>
          <div className="skill-grid">
            <div className="skill-prep">
              <strong>
                {t("Wrist & shoulder warm-up", "إحماء الرسغين والكتفين")}
              </strong>
              <small>
                {t("2–3 min", "2–3 دقائق")} ·{" "}
                <bdi>{warm.filter(Boolean).length}/3</bdi>
              </small>
              {warmup.map((w, i) => (
                <button
                  key={i}
                  role="checkbox"
                  aria-checked={warm[i]}
                  disabled={locked || !!timer}
                  onClick={() =>
                    edit({ warmup: warm.map((v, n) => (i === n ? !v : v)) })
                  }
                >
                  <span>{warm[i] && <Check size={14} />}</span>
                  {t(...w)}
                </button>
              ))}
              <small>
                {t(
                  "Practise with a qualified coach. Use stable equipment and stop if you feel pain.",
                  "تدرّب مع مدرّب مؤهل. استخدم معدات ثابتة وتوقف إذا شعرت بألم.",
                )}
              </small>
            </div>
            <div className="skill-work">
              <div className="skill-choice">
                {pair.map((k) => (
                  <button
                    className="btn"
                    aria-pressed={k === id}
                    key={k}
                    disabled={!!timer}
                    onClick={() => {
                      select(k);
                      input(null);
                    }}
                  >
                    {t(...skills[k].name)}
                  </button>
                ))}
              </div>
              <div className="row skill-info">
                <small>{t(...s.focus)}</small>
                <small className="accent">
                  {t("Goal", "الهدف")} · <Goal id={id} />
                </small>
              </div>
              <ExerciseInfo
                key={id}
                choices={[{ name: s.name, kit: s.focus }]}
                skill={id}
                level={level}
              />
              <label>
                {t("Progression level", "مستوى التدرّج")}
                <span className="skill-select">
                  <span aria-hidden="true">
                    {level + 1} · {t(...s.steps[level])}
                  </span>
                  <ChevronDown aria-hidden="true" size={16} />
                  <select
                    aria-label={t("Progression level", "مستوى التدرّج")}
                    disabled={locked || !!timer}
                    value={level}
                    onChange={(e) => {
                      input(null);
                      edit({
                        skills: {
                          ...session,
                          levels: {
                            ...session.levels,
                            [id]: Number(e.target.value),
                          },
                        },
                      });
                    }}
                  >
                    {s.steps.map((p, i) => (
                      <option key={i} value={i}>
                        {i + 1} · {t(...p)}
                      </option>
                    ))}
                  </select>
                </span>
              </label>
              {side && (
                <div className="skill-choice">
                  {(["left", "right"] as const).map((k) => (
                    <button
                      key={k}
                      className="btn"
                      aria-pressed={side === k}
                      disabled={!!timer}
                      onClick={() => {
                        setHand(k);
                        input(null);
                      }}
                    >
                      {k === "left"
                        ? t("Left", "اليسار")
                        : t("Right", "اليمين")}{" "}
                      · {best(k)}
                      {sec}
                    </button>
                  ))}
                </div>
              )}
              <div className="skill-line">
                <span>
                  {t("Best", "الأفضل")}{" "}
                  <bdi>
                    {stats.best}
                    {sec}
                  </bdi>
                  {stats.pr && (
                    <span
                      className="pr"
                      title={t("Personal record", "رقم شخصي")}
                    >
                      PR
                    </span>
                  )}
                </span>
                <small>
                  {t("Sets today", "مجموعات اليوم")} · {stats.sets.length}
                </small>
              </div>
              <div className="track">
                <div
                  style={{
                    width: Math.min(100, (stats.best / s.goal[0]) * 100) + "%",
                  }}
                />
              </div>
              {achieved && (
                <small className="accent">
                  {level === 2
                    ? t("Target reached", "تحقق الهدف")
                    : t(
                        "Time target reached. Review your form with a coach before advancing.",
                        "حققت الزمن المطلوب. راجع الأداء مع مدرّب قبل الانتقال للمستوى التالي.",
                      )}
                </small>
              )}
              {running ? (
                <button
                  className="btn primary hold-stop"
                  disabled={locked || elapsed < 0}
                  onClick={() => {
                    if (timer)
                      edit({
                        skills: {
                          ...session,
                          timer: {
                            ...timer,
                            stop: Math.min(Date.now(), timer.start + 3600000),
                          },
                        },
                      });
                  }}
                >
                  <StopCircle />
                  <bdi>{timerReadout}</bdi>{" "}
                  {elapsed >= 0 && t("Stop hold", "إيقاف الثبات")}
                </button>
              ) : (
                <form
                  className="skill-entry"
                  onSubmit={(e) => {
                    e.preventDefault();
                    log();
                  }}
                >
                  {!timer && (
                    <button
                      type="button"
                      className="btn"
                      disabled={disabled}
                      onClick={() => {
                        input(null);
                        const start = Date.now() + 3000;
                        tick(Date.now());
                        edit({
                          skills: {
                            ...session,
                            timer: { id, level, side, start },
                          },
                        });
                      }}
                    >
                      <Timer />
                      {t("Hold timer", "مؤقّت الثبات")}
                    </button>
                  )}
                  <input
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={3600}
                    step={1}
                    required
                    aria-label={t("Hold seconds", "مدة الثبات بالثواني")}
                    placeholder={t("Seconds", "ثوانٍ")}
                    disabled={disabled}
                    value={value}
                    onChange={(e) => input(e.target.value)}
                  />
                  <button
                    className="btn primary"
                    disabled={disabled || !(+value > 0)}
                  >
                    {t("Save set", "حفظ المجموعة")}
                  </button>
                </form>
              )}
              {timer && (
                <button
                  className="link"
                  disabled={locked}
                  onClick={() => {
                    select(id);
                    if (side) setHand(side);
                    input(null);
                    edit({ skills: { ...session, timer: undefined } });
                  }}
                >
                  {t("Discard timer", "إلغاء المؤقّت")}
                </button>
              )}
              {!ready && (
                <small>
                  {t(
                    "Check all three warm-up items to log holds.",
                    "أكمل عناصر الإحماء الثلاثة لتسجيل الثبات.",
                  )}
                </small>
              )}
              {!!stats.sets.length && (
                <div className="skill-sets">
                  {stats.sets.map((n, i) => (
                    <bdi key={i}>
                      {n}
                      {sec}
                    </bdi>
                  ))}
                  <button
                    className="link inline"
                    disabled={locked || !!timer}
                    onClick={undo}
                  >
                    <Undo2 size={14} />
                    {t("Undo last", "تراجع عن الأخيرة")}
                  </button>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
