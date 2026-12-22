import { useState, useEffect } from "react";
import {
  ArrowRight,
  Camera,
  CalendarDays,
  Check,
  CloudOff,
  Share2,
  X,
  Dumbbell,
  ShieldCheck,
  Languages,
} from "lucide-react";
import { buildWeek, defaultRoutine, problem, type Activity } from "./personal";
import { sessions, type Translate, type Pair } from "./plan";
import { toPhoto, type Config, type Routine } from "./storage";
import { useAccount } from "./Account";
import { client } from "./cloud";

export const shareUrl = "https://forma-daily.ribbedimage7.chatgpt.site/";
export function ShareForma({ t }: { t: Translate }) {
  const [message, set] = useState("");
  async function share() {
    const data = {
      title: "Forma",
      text: t(
        "Plan your day and workouts with Forma.",
        "نظّم يومك وتمارينك مع Forma.",
      ),
      url: shareUrl,
    };
    try {
      if (navigator.share) {
        await navigator.share(data);
        return;
      }
      await navigator.clipboard.writeText(shareUrl);
      set(t("Link copied", "تم نسخ الرابط"));
    } catch (e) {
      if ((e as Error).name !== "AbortError") set(shareUrl);
    }
  }
  return (
    <div className="share-forma">
      <button className="btn" onClick={share}>
        <Share2 />
        {t("Share Forma", "شارك Forma")}
      </button>
      {message && <small role="status">{message}</small>}
    </div>
  );
}
type Setup = { name: string; ar: boolean; routine?: Routine; photos: string[] };
const days: Pair[] = [
  ["Monday", "الاثنين"],
  ["Tuesday", "الثلاثاء"],
  ["Wednesday", "الأربعاء"],
  ["Thursday", "الخميس"],
  ["Friday", "الجمعة"],
  ["Saturday", "السبت"],
  ["Sunday", "الأحد"],
];
const activities: Record<Activity, Pair> = {
  home: ["Home", "المنزل"],
  gym: ["Gym", "النادي"],
  football: ["Football", "كرة القدم"],
  rest: ["Recovery", "استشفاء"],
};
const presets: Record<Activity, Activity[]> = {
  home: ["home", "rest", "home", "rest", "home", "rest", "rest"],
  gym: ["gym", "gym", "rest", "gym", "gym", "rest", "rest"],
  football: ["rest", "rest", "football", "rest", "rest", "football", "rest"],
  rest: ["rest", "rest", "rest", "rest", "rest", "rest", "rest"],
};
export function Welcome({
  finish,
  editing,
  cancel,
  hasLog,
}: {
  editing?: Config;
  cancel?: () => void;
  hasLog?: boolean;
  finish: (data: Setup) => Promise<void>;
}) {
  const { user, signIn, register } = useAccount();
  const [ar, language] = useState(
    () =>
      editing?.ar ??
      (navigator.language.startsWith("ar") ||
        document.documentElement.lang === "ar"),
  );
  const t: Translate = (a, b) => (ar ? b : a);
  const [step, change] = useState(editing || user ? 1 : 0);
  const [name, rename] = useState(editing?.name ?? "");
  const base =
    editing?.routine ??
    (editing
      ? {
          ...defaultRoutine,
          wake: "06:45",
          bed: "21:45",
          start: "08:10",
          end: "15:35",
          train: "16:30",
          weekly: [0, 1, 2, 3, 4, 5, 6],
        }
      : defaultRoutine);
  const [values, set] = useState(base);
  const [week, choose] = useState<Activity[]>(() =>
    base.weekly.map((i) =>
      i === 7
        ? "home"
        : i === 6
          ? "rest"
          : i === 2 || i === 5
            ? "football"
            : "gym",
    ),
  );
  const [keep, keepPlan] = useState(!!editing);
  function update(patch: Partial<Routine>) {
    set({ ...values, ...patch });
    keepPlan(false);
  }
  function changeWeek(next: Activity[]) {
    choose(next);
    keepPlan(false);
  }
  const [photos, replace] = useState(["", "", "", ""]);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const routine = { ...values, weekly: buildWeek(week) };
  const issue = keep ? "" : problem(routine, t);
  function go(n: number) {
    fail("");
    change(n);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    const root = document.documentElement;
    root.dir = ar ? "rtl" : "ltr";
    root.lang = ar ? "ar" : "en";
  }, [ar]);
  async function save(standard = false) {
    wait(true);
    fail("");
    try {
      await finish({
        ar,
        name: name.trim() || t("Athlete", "رياضي"),
        routine: standard || keep ? undefined : routine,
        photos,
      });
    } catch (error) {
      fail(
        (error as Error).message === "Photo kept"
          ? t(
              "Existing photo kept. Remove the new photo to continue.",
              "احتفظنا بالصورة الحالية. أزل الصورة الجديدة للمتابعة.",
            )
          : t(
              "Could not save on this device. Check storage or remove the photos and try again.",
              "تعذّر الحفظ. تحقق من المساحة أو أزل الصور وأعد المحاولة.",
            ),
      );
      wait(false);
    }
  }
  function time(k: "wake" | "bed" | "train" | "start" | "end", label: string) {
    return (
      <label>
        {label}
        <input
          type="time"
          dir="ltr"
          required
          value={values[k]}
          onChange={(e) => update({ [k]: e.target.value })}
        />
      </label>
    );
  }
  return (
    <main className="welcome" dir={ar ? "rtl" : "ltr"}>
      <div className="row welcome-nav">
        <div className="brand" dir="ltr">
          <img src="./mark.svg" alt="" />
          Forma
        </div>
        <div className="inline">
          <button className="btn" onClick={() => language(!ar)}>
            <Languages />
            {ar ? "EN" : "عربي"}
          </button>
          {client && !user && !step && (
            <button className="btn" onClick={signIn}>
              {t("Sign in", "تسجيل الدخول")}
            </button>
          )}
        </div>
      </div>
      {!step ? (
        <div className="welcome-landing">
          <section className="welcome-banner">
            <div className="eyebrow">
              {t("YOUR DAILY PLANNER", "مخطط يومك")}
            </div>
            <h1>
              {t("Your day.", "يومك.")}
              <br />
              <span className="accent">{t("Your routine.", "روتينك.")}</span>
            </h1>
            <p>
              {t(
                "Build a week around school, work and training. Follow each exercise, track your progress and take your plan offline.",
                "خطط لأسبوع يناسب دراستك وعملك وتمارينك. تعلّم الحركات وتابع تقدّمك حتى بدون إنترنت.",
              )}
            </p>
            <div className="welcome-actions">
              {client && !user && (
                <button className="btn primary" onClick={register}>
                  {t("Create account", "إنشاء حساب")}
                </button>
              )}
              <button
                disabled={busy}
                className="btn primary"
                onClick={() => go(1)}
              >
                {t("Build my plan", "أنشئ خطتي")}
                <ArrowRight />
              </button>
              <button
                disabled={busy}
                className="btn"
                onClick={() => save(true)}
              >
                {t("Use standard plan", "استخدم الخطة الجاهزة")}
              </button>
            </div>
            <small>
              {t(
                "No account required. The standard plan includes GCSE study, four gym days and football.",
                "لا تحتاج إلى حساب. تتضمن الخطة الجاهزة مراجعة GCSE وأربعة أيام في النادي وكرة القدم.",
              )}
            </small>
          </section>
          <div className="welcome-features">
            <article>
              <CalendarDays />
              <h2>{t("A day that fits", "يوم يناسبك")}</h2>
              <p>
                {t(
                  "Set your hours and choose when to focus or train.",
                  "حدّد ساعاتك واختر وقت التركيز والتدريب.",
                )}
              </p>
            </article>
            <article>
              <Dumbbell />
              <h2>{t("A guide for every move", "دليل لكل حركة")}</h2>
              <p>
                {t(
                  "See the equipment, steps and alternatives before you start.",
                  "شاهد المعدات والخطوات والبدائل قبل أن تبدأ.",
                )}
              </p>
            </article>
            <article>
              <CloudOff />
              <h2>{t("Start on this device", "ابدأ على هذا الجهاز")}</h2>
              <p>
                {t(
                  "Use Forma in your browser or add it to your home screen. Sign in for optional sync.",
                  "استخدم المتصفح أو أضف التطبيق لشاشتك الرئيسية. سجّل الدخول للمزامنة الاختيارية.",
                )}
              </p>
            </article>
          </div>
        </div>
      ) : (
        <form
          className="card stack welcome-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (issue) {
              fail(issue);
              return;
            }
            if (step === 3) void save();
            else go(step + 1);
          }}
        >
          <div className="row">
            <button
              type="button"
              className="link"
              disabled={busy}
              onClick={() => (step === 1 && cancel ? cancel() : go(step - 1))}
            >
              {step === 1 && cancel ? t("Cancel", "إلغاء") : t("Back", "رجوع")}
            </button>
            <small>{step} / 3</small>
          </div>
          <div className="track">
            <div style={{ width: (step * 100) / 3 + "%" }} />
          </div>
          {editing && (
            <div className="welcome-privacy">
              <ShieldCheck size={18} />
              <small>
                {keep
                  ? t(
                      "Your schedule stays the same unless you edit times or training days.",
                      "يبقى جدولك كما هو ما لم تعدّل الأوقات أو أيام التدريب.",
                    )
                  : hasLog
                    ? t(
                        "Your new routine starts tomorrow. Today's log stays as it is.",
                        "يبدأ روتينك الجديد غدًا وسجل اليوم محفوظ.",
                      )
                    : t(
                        "Your new routine starts today. Previous logs stay the same.",
                        "يبدأ روتينك الجديد اليوم وسجلاتك السابقة محفوظة.",
                      )}
              </small>
            </div>
          )}
          {step === 1 ? (
            <>
              <h1>{t("What does your day look like?", "كيف يبدو يومك؟")}</h1>
              <label>
                {t("First name or nickname", "الاسم الأول أو اللقب")}
                <input
                  placeholder={t("Optional", "اختياري")}
                  maxLength={40}
                  autoComplete="nickname"
                  value={name}
                  onChange={(e) => rename(e.target.value)}
                />
              </label>
              <div className="welcome-two">
                <label>
                  {t("Weekdays", "أيام الأسبوع")}
                  <select
                    value={values.life}
                    onChange={(e) => {
                      const life = e.target.value as Routine["life"];
                      update({
                        life,
                        focus: life === "school" ? "gcse" : "focus",
                        start: life === "work" ? "09:00" : "08:30",
                        end: life === "work" ? "17:00" : "15:30",
                      });
                    }}
                  >
                    <option value="school">{t("School", "مدرسة")}</option>
                    <option value="work">{t("Work", "عمل")}</option>
                    <option value="flex">{t("Flexible", "مرن")}</option>
                  </select>
                </label>
                <label>
                  {t("Daily focus", "التركيز اليومي")}
                  <select
                    value={values.focus}
                    onChange={(e) =>
                      update({
                        focus: e.target.value as Routine["focus"],
                      })
                    }
                  >
                    <option value="gcse">GCSE</option>
                    <option value="focus">
                      {t("Focus timer", "مؤقّت تركيز")}
                    </option>
                    <option value="none">{t("None", "بدون")}</option>
                  </select>
                </label>
                {time("wake", t("Wake up", "الاستيقاظ"))}
                {time("bed", t("Bedtime", "النوم"))}
                {values.life !== "flex" && (
                  <>
                    {time("start", t("Leave home", "بداية الدوام"))}
                    {time("end", t("Back home", "نهاية الدوام"))}
                  </>
                )}
              </div>
              {time("train", t("Training time", "وقت التدريب"))}
            </>
          ) : step === 2 ? (
            <>
              <h1>{t("How do you want to train?", "كيف تحب أن تتمرّن؟")}</h1>
              <p>
                {t(
                  "Start with a template, then change any day. Leave time for recovery.",
                  "اختر نموذجًا ثم غيّر أي يوم. خصّص وقتًا للتعافي.",
                )}
              </p>
              <div className="welcome-actions">
                {(Object.keys(presets) as Activity[]).slice(0, 3).map((k) => (
                  <button
                    className="btn"
                    key={k}
                    type="button"
                    aria-pressed={week === presets[k]}
                    onClick={() => changeWeek(presets[k])}
                  >
                    {t(...activities[k])}
                  </button>
                ))}
              </div>
              <div>
                {days.map((day, i) => (
                  <label className="welcome-day" key={i}>
                    <span>
                      {t(...day)}
                      <small>
                        {t(...sessions[routine.weekly[i]].name)} ·{" "}
                        {sessions[routine.weekly[i]].minutes} {t("min", "د")}
                      </small>
                    </span>
                    <select
                      aria-label={t(...day)}
                      value={week[i]}
                      onChange={(e) =>
                        changeWeek(
                          week.map((d, j) =>
                            i === j ? (e.target.value as Activity) : d,
                          ),
                        )
                      }
                    >
                      {Object.entries(activities).map(([key, label]) => (
                        <option key={key} value={key}>
                          {t(...label)}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              {week.filter((v) => v === "gym").length > 4 && (
                <p role="alert">
                  {t(
                    "Choose up to four gym days for this split.",
                    "اختر أربعة أيام نادي على الأكثر لهذا البرنامج.",
                  )}
                </p>
              )}
            </>
          ) : (
            <>
              <h1>{t("Your starting point", "نقطة البداية")}</h1>
              <p>
                {t(
                  "Would you like to add progress photos? This is optional. Your answers alone determine the plan.",
                  "هل ترغب بإضافة صور لتتبّع التقدم؟ هذا اختياري. تعتمد خطتك على إجاباتك فقط.",
                )}
              </p>
              <div className="welcome-privacy">
                <ShieldCheck size={19} />
                <small>
                  {t(
                    "Fully clothed only. Photos stay in this browser and appear in Progress and your exported backups. Anyone using this browser profile may see them. Skip on a shared device.",
                    "صور بملابس كاملة فقط. تبقى الصور في المتصفح وتظهر في التقدم والنسخ المصدّرة. قد يراها من يستخدم هذا المتصفح. تخطّها على جهاز مشترك.",
                  )}
                </small>
              </div>
              <div className="welcome-two">
                {[t("Front", "الأمام"), t("Side", "الجانب")].map((angle, n) => {
                  const i = n === 0 ? 0 : 2;
                  return photos[i] ? (
                    <button
                      type="button"
                      key={i}
                      className="welcome-photo"
                      disabled={busy}
                      onClick={() =>
                        replace(photos.map((p, j) => (i === j ? "" : p)))
                      }
                    >
                      <img src={photos[i]} alt={angle} />
                      <X size={16} />
                      {t("Remove", "إزالة")}
                    </button>
                  ) : (
                    <div className="welcome-photo" key={i}>
                      <strong>{angle}</strong>
                      {[true, false].map((camera) => (
                        <label
                          key={String(camera)}
                          className="btn setup-picker"
                        >
                          {camera && <Camera />}
                          {camera
                            ? t("Take photo", "التقط صورة")
                            : t("Choose file", "اختر صورة")}
                          <input
                            type="file"
                            disabled={busy}
                            capture={camera ? "user" : undefined}
                            aria-label={
                              angle +
                              " · " +
                              (camera
                                ? t("Take photo", "التقط صورة")
                                : t("Choose file", "اختر صورة"))
                            }
                            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
                            onChange={async (e) => {
                              const file = e.target.files?.[0];
                              e.target.value = "";
                              if (!file) return;
                              wait(true);
                              fail("");
                              try {
                                const url = await toPhoto(file);
                                replace(
                                  photos.map((p, j) => (i === j ? url : p)),
                                );
                              } catch {
                                fail(
                                  t(
                                    "Try a JPEG or PNG under 30 MB, or skip photos.",
                                    "جرّب صورة JPEG أو PNG أقل من 30 ميغابايت أو تخطّ الصور.",
                                  ),
                                );
                              } finally {
                                wait(false);
                              }
                            }}
                          />
                        </label>
                      ))}
                    </div>
                  );
                })}
              </div>
              {editing && (
                <label className="inline">
                  <input
                    className="keep-check"
                    type="checkbox"
                    checked={keep}
                    onChange={(e) => keepPlan(e.target.checked)}
                  />
                  {t("Keep my existing schedule", "احتفظ بجدولي الحالي")}
                </label>
              )}
              {!keep && (
                <div className="welcome-preview">
                  <strong>{name || t("Your plan", "خطتك")}</strong>
                  <small dir="ltr">
                    {routine.wake} — {routine.bed}
                  </small>
                  <p>
                    {t("Training days", "أيام التدريب")} ·{" "}
                    {week.filter((v) => v !== "rest").length} / 7 ·{" "}
                    {routine.train}
                  </p>
                </div>
              )}
              <small>
                {user
                  ? t(
                      "Your schedule syncs with this account.",
                      "يتزامن جدولك مع هذا الحساب.",
                    )
                  : t(
                      "Saved in this browser. To sync later, sign in and tick “This local plan is mine”.",
                      "تُحفظ الخطة في هذا المتصفح. للمزامنة لاحقًا سجّل الدخول وحدد «هذه خطتي المحلية».",
                    )}
              </small>
            </>
          )}
          {issue && <p role="alert">{issue}</p>}
          <button
            disabled={
              busy ||
              !!issue ||
              (step === 2 && week.filter((v) => v === "gym").length > 4)
            }
            className="btn primary"
          >
            {step === 3
              ? editing
                ? t("Save profile", "حفظ الملف")
                : photos.some(Boolean)
                  ? t("Save my plan", "احفظ خطتي")
                  : t("Skip photos & start", "تخطَّ الصور وابدأ")
              : t("Continue", "متابعة")}
            <Check size={16} />
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="row welcome-foot">
        <div className="flex flex-wrap gap-3">
          <small dir="ltr">© 2026 Matar</small>
          <a
            className="link"
            href={shareUrl + "privacy"}
            target="_blank"
            rel="noreferrer"
          >
            {t("Privacy policy", "سياسة الخصوصية")}
          </a>
        </div>
        <ShareForma t={t} />
      </div>
    </main>
  );
}
