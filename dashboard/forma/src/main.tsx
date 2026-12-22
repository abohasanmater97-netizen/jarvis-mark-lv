import { changeRoutine } from "./personal";
import { Welcome } from "./Welcome";
import { watchUpdates } from "./updates";
import { Access, LocalNotice, SyncIndicator } from "./Account";
import { client, connect, type Status } from "./cloud";
import {
  hasCustomSettings,
  addMissingChecks,
  checkin,
  editDay,
  nextTime,
  visibleEntries,
} from "./replica";
import { finishFocus } from "./metrics";
import { Readiness } from "./Routine";
import { createRoot } from "react-dom/client";
import { Habits } from "./HabitPanel";
import { useCallback, useEffect, useRef, useState } from "react";
import { motion, MotionConfig } from "framer-motion";
import {
  Bell,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Dumbbell,
  GraduationCap,
  LayoutDashboard,
  PanelLeft,
  Settings2,
  Sun,
  Utensils,
  X,
} from "lucide-react";
import { Context, Modal, useApp, type Page, type Popup } from "./context";
import {
  emptyDay,
  writeEntry,
  removeEntry,
  history,
  initial,
  key,
  read,
  type Day,
  type Entry,
  type State,
} from "./storage";
import {
  dateKey,
  isHoliday,
  localDay,
  shift,
  weekday,
  sessionIndex,
  routineOn,
  type Translate,
} from "./plan";
import { Hero, Streak, Training } from "./Training";
import { Food, Hydration, FuelPopup } from "./Fuel";
import { Timeline, SubjectModal } from "./Schedule";
import { Progress, EntryForm } from "./Progress";
import { Reminders, Settings } from "./Settings";
import "@fontsource-variable/inter/index.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "./style.css";

function navigation(t: Translate) {
  return [
    ["today", LayoutDashboard, t("Overview", "الرئيسية")],
    ["schedule", CalendarDays, t("Schedule", "الجدول")],
    ["training", Dumbbell, t("Training", "التدريب")],
    ["nutrition", Utensils, t("Nutrition", "التغذية")],
    ["progress", ChartNoAxesCombined, t("Progress", "التقدم")],
    ["settings", Settings2, t("Settings", "الإعدادات")],
  ] as const;
}
function Side() {
  const { page, go, t, settings: s, configure } = useApp();
  return (
    <aside>
      <div className="brand" dir="ltr">
        <img src="./mark.svg" alt="" />
        Forma
      </div>
      <nav>
        {navigation(t).map(([id, Icon, name]) => (
          <button
            key={id}
            className={page === id ? "active" : ""}
            aria-current={page === id ? "page" : undefined}
            title={name}
            aria-label={name}
            onClick={() => go(id)}
          >
            <Icon />
            <span>{name}</span>
          </button>
        ))}
      </nav>
      <button className="profile" onClick={() => go("settings")}>
        <span className="avatar">
          {s.name.slice(0, 1).toUpperCase() || "F"}
        </span>
        <span className="grow truncate">
          {s.name}
          <small className="block">{t("My profile", "ملفي الشخصي")}</small>
        </span>
        <ChevronRight size={16} />
      </button>
      <button
        className="fold-nav icon"
        aria-label={t("Toggle sidebar", "تبديل الشريط الجانبي")}
        onClick={() => configure({ compact: !s.compact })}
      >
        <PanelLeft />
      </button>
    </aside>
  );
}
function Header() {
  const {
    t,
    today,
    date,
    fmt,
    select,
    pop,
    due,
    settings: s,
    configure,
  } = useApp();
  return (
    <header>
      <div className="row container-in">
        <div className="inline datebar">
          <img className="phone-mark" src="./mark.svg" alt="Forma" />
          <button
            aria-label={t("Previous day", "اليوم السابق")}
            className="icon"
            onClick={() => select(shift(date, -1))}
          >
            <ChevronLeft />
          </button>
          <button className="inline" onClick={() => pop("dates")}>
            <CalendarDays size={17} />
            <span className="full-date">
              {fmt(date, {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric",
              })}
            </span>
            <span className="short-date">
              {fmt(date, { weekday: "short", day: "numeric", month: "short" })}
            </span>
          </button>
          <button
            aria-label={t("Next day", "اليوم التالي")}
            className="icon"
            onClick={() => select(shift(date, 1))}
          >
            <ChevronRight />
          </button>
          {date !== today && (
            <button className="link back-today" onClick={() => select(today)}>
              {t("Today", "اليوم")}
            </button>
          )}
        </div>
        <div className="inline tools">
          <SyncIndicator />
          <div className="language" dir="ltr">
            <button
              aria-pressed={!s.ar}
              onClick={() => configure({ ar: false })}
            >
              EN
            </button>
            <button
              lang="ar"
              aria-pressed={s.ar}
              onClick={() => configure({ ar: true })}
            >
              عربي
            </button>
          </div>
          <button
            className="icon relative"
            aria-label={t("Notifications", "الإشعارات")}
            onClick={() => pop("alerts")}
          >
            <Bell />
            {due && <i />}
          </button>
        </div>
      </div>
    </header>
  );
}
function Heading({ hour }: { hour: number }) {
  const {
    date,
    today,
    page,
    t,
    settings: s,
    holiday,
    day,
    edit,
    fmt,
  } = useApp();

  const greeting =
    hour < 12
      ? t("Good morning", "صباح الخير")
      : hour < 18
        ? t("Good afternoon", "طاب نهارك")
        : t("Good evening", "مساء الخير");
  const home = page === "today";
  const ModeIcon = holiday ? Sun : GraduationCap;
  return (
    <div className="heading row">
      <h1>
        {home
          ? date === today
            ? greeting + (s.name ? t(", ", "، ") + s.name : "")
            : fmt(date, { day: "numeric", month: "long", weekday: "long" })
          : navigation(t).find((n) => n[0] === page)![2]}
        {home && <span className="accent">.</span>}
      </h1>
      {(home || page === "schedule") &&
        routineOn(date, s.routine)?.life !== "flex" && (
          <label className="mode">
            <ModeIcon size={16} />
            {holiday
              ? t("Holiday mode", "وضع العطلة")
              : routineOn(date, s.routine)?.life === "work"
                ? t("Work day", "يوم عمل")
                : t("School mode", "وضع الدراسة")}
            <ChevronDown size={14} />
            <select
              aria-label={t("Schedule mode", "وضع الجدول")}
              value={day.mode ?? "auto"}
              onChange={(e) =>
                edit({
                  mode:
                    e.target.value === "auto"
                      ? undefined
                      : (e.target.value as Day["mode"]),
                })
              }
            >
              <option value="auto">{t("Automatic", "تلقائي")}</option>
              <option value="school">
                {routineOn(date, s.routine)?.life === "work"
                  ? t("Work day", "يوم عمل")
                  : t("School day", "يوم دراسي")}
              </option>
              <option value="holiday">{t("Holiday / weekend", "عطلة")}</option>
            </select>
          </label>
        )}
    </div>
  );
}
function Popups({ popup }: { popup: Popup }) {
  const { date, today, select, t, pop, due, configure } = useApp();
  switch (popup) {
    case "dates":
      return (
        <Modal title={t("Choose a date", "اختيار التاريخ")}>
          <input
            type="date"
            value={date}
            aria-label={t("Date", "التاريخ")}
            onChange={(e) => {
              if (e.target.value) select(e.target.value);
            }}
          />
          <button
            className="btn"
            onClick={() => {
              select(today);
              pop(null);
            }}
          >
            {t("Today", "اليوم")}
          </button>
          <button className="btn primary" onClick={() => pop(null)}>
            {t("Done", "تم")}
          </button>
        </Modal>
      );
    case "alerts":
      return (
        <Modal title={t("Notifications", "الإشعارات")}>
          {due && (
            <div className="stack">
              <div className="row">
                <b>{t("Monthly check-in ready", "موعد المتابعة الشهرية")}</b>
                <button
                  className="icon"
                  aria-label={t("Dismiss for 30 days", "تجاهل لمدة ٣٠ يومًا")}
                  onClick={() => configure({ dismissed: today })}
                >
                  <X />
                </button>
              </div>
              <button className="btn primary" onClick={() => pop("entry")}>
                {t("Check in", "سجّل المتابعة")}
              </button>
            </div>
          )}
          <Reminders />
        </Modal>
      );
    case "meal":
    case "water":
      return <FuelPopup water={popup === "water"} />;
    case "entry":
      return <EntryForm />;
    case "study1":
    case "study2":
      return <SubjectModal slot={popup} />;
    default:
      return null;
  }
}
function Content() {
  const { page, date } = useApp();
  if (page === "today")
    return (
      <div className="columns home">
        <Hero />
        <Hydration />
        <div className="timeline-cell">
          <Timeline />
        </div>
        <div className="stack side-stack">
          <Habits key={date} />
          <Food />
          <Streak />
        </div>
      </div>
    );
  if (page === "training") return <Training key={date} />;
  if (page === "schedule") return <Timeline />;
  if (page === "nutrition")
    return (
      <div className="columns">
        <Food />
        <Hydration />
      </div>
    );
  if (page === "progress") return <Progress />;
  return <Settings />;
}
function App({
  scope,
  uid,
  email,
}: {
  scope: string;
  uid: string;
  email?: string;
}) {
  const [status, setStatus] = useState<Status>(uid ? "syncing" : "offline");
  const connection = useRef<ReturnType<typeof connect> | null>(null);
  const [blocked, setBlocked] = useState(false);
  const [state, update] = useState<State>(() => {
    try {
      return read(scope);
    } catch {
      setBlocked(true);
      return initial(!!scope);
    }
  });
  const [editing, setEditing] = useState(false);
  function openSetup() {
    window.scrollTo(0, 0);
    setEditing(true);
  }
  const [pulled, pulledOnce] = useState(false);
  useEffect(() => {
    if (status === "synced") pulledOnce(true);
  }, [status]);
  const [fresh, setFresh] = useState(() => {
    try {
      return !localStorage.getItem(key + scope);
    } catch {
      return false;
    }
  });
  const live = useRef(state);
  const [photos, list] = useState<Entry[]>([]);
  const entries = visibleEntries(state, photos);
  const [today, roll] = useState(dateKey);
  const [hour, tick] = useState(() => new Date().getHours());
  const [chosen, choose] = useState("");
  const date = chosen || today;
  const [page, change] = useState<Page>("today");
  const [popup, pop] = useState<Popup>(null);
  const [message, say] = useState("");
  const timeout = useRef<number>(0);
  const toast = useCallback((text: string) => {
    say(text);
    clearTimeout(timeout.current);
    timeout.current = window.setTimeout(() => say(""), 3500);
  }, []);
  const settings = state.settings,
    ar = settings.ar;
  const t: Translate = (en, arabic) => (ar ? arabic : en);
  const fmt = (
    d: string,
    options: Intl.DateTimeFormatOptions = {
      day: "numeric",
      month: "short",
      year: "numeric",
    },
  ) =>
    localDay(d).toLocaleDateString(ar ? "ar-EG-u-nu-latn" : "en-GB", options);
  const day = state.days[date] ?? emptyDay();
  const locked = date > today;
  function save(next: State, local = true) {
    if (blocked) return;
    try {
      localStorage.setItem(key + scope, JSON.stringify(next));
      live.current = next;
      update(next);
      if (local) connection.current?.change();
    } catch (err) {
      if (!local) throw err;
      toast(
        t(
          "Save failed. Check available storage.",
          "تعذّر الحفظ. تحقق من المساحة المتاحة.",
        ),
      );
    }
  }
  function edit(patch: Partial<Day>) {
    save(editDay(live.current, date, patch));
  }
  const refresh = useCallback(async () => list(await history(scope)), [scope]);
  async function logEntry(d: string, item?: Entry) {
    if (item) await writeEntry(item, scope);
    else await removeEntry(d, scope);
    save(checkin(live.current, d, item));
    await refresh();
  }
  useEffect(() => {
    if (!uid || blocked) return;
    const c = connect(
      uid,
      () => live.current,
      (s) => save(s, false),
      setStatus,
      scope,
      email,
      refresh,
    );
    connection.current = c;
    return () => {
      c.close();
      connection.current = null;
    };
  }, [uid, blocked, email, scope, refresh]);
  useEffect(() => {
    const dates = Object.keys(state.days).filter((d) => !!state.days[d].focus);
    if (!dates.length) return;
    function settle() {
      for (const d of dates) {
        const patch = finishFocus(
          live.current.days[d] ?? emptyDay(),
          Date.now(),
        );
        if (!patch) continue;
        save(editDay(live.current, d, patch));
        if (patch.studyMinutes)
          toast(
            t("Focus complete · minutes saved", "اكتمل التركيز · حُفظت الدقائق"),
          );
      }
    }
    settle();
    const interval = setInterval(settle, 1000);
    document.addEventListener("visibilitychange", settle);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", settle);
    };
  }, [state]);
  useEffect(() => {
    document.documentElement.dir = ar ? "rtl" : "ltr";
    document.documentElement.lang = ar ? "ar" : "en";
    document.title = ar ? "Forma — مخطط اليوم" : "Forma — Daily planner";
  }, [ar, settings.welcomed, fresh, editing]);
  useEffect(() => {
    const reload = (e: StorageEvent) => {
      if (e.key !== key + scope) return;
      try {
        live.current = read(scope);
        update(live.current);
      } catch {
        setBlocked(true);
      }
    };
    const check = () => {
      const now = new Date(),
        d = dateKey(now);
      roll(d);
      tick(now.getHours());
      const config = live.current.settings;
      if (
        !config.reminders ||
        now.getHours() < 9 ||
        now.getHours() >= 21 ||
        !("Notification" in window) ||
        Notification.permission !== "granted" ||
        !navigator.serviceWorker
      )
        return;
      const water = live.current.days[d]?.water ?? [];
      if (water.reduce((a, b) => a + b, 0) >= config.water) return;
      const last = Number(localStorage.getItem("forma.last"));
      if (Date.now() - last < 7200000) return;
      localStorage.setItem("forma.last", String(Date.now()));
      navigator.serviceWorker.ready
        .then((reg) =>
          reg.showNotification("Forma", {
            body: config.ar
              ? "استراحة قصيرة لشرب الماء؟"
              : "Time for a water break?",
            tag: "forma-water",
            icon: "./icon-192.png",
          }),
        )
        .catch(() => {});
    };
    const sync = () => {
      check();
      refresh().catch(() =>
        toast(
          live.current.settings.ar
            ? "التخزين الخاص غير متاح"
            : "Photo storage unavailable",
        ),
      );
    };

    sync();
    const interval = setInterval(check, 15000);
    window.addEventListener("focus", sync);
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("storage", reload);
    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", sync);
      document.removeEventListener("visibilitychange", sync);
      window.removeEventListener("storage", reload);
    };
  }, [refresh, toast, blocked]);
  function go(p: Page) {
    change(p);
    pop(null);
    window.scrollTo(0, 0);
  }
  const last = [entries.at(-1)?.date, settings.dismissed]
    .filter((d): d is string => !!d)
    .sort()
    .at(-1);
  const due = !last || shift(last, 30) <= today;
  if (blocked)
    return (
      <div className="card">
        {t(
          "Storage unavailable or unreadable. Your data has not been overwritten. Enable site storage and reload.",
          "تعذّرت قراءة التخزين. لم نغيّر بياناتك. فعّل التخزين وأعد التحميل.",
        )}
      </div>
    );
  const emptyAccount =
    uid &&
    !settings.welcomed &&
    !hasCustomSettings(settings) &&
    !Object.keys(state.days).length &&
    !Object.keys(state.checkins ?? {}).length;
  if (emptyAccount && !pulled)
    return (
      <main className="access">
        <section className="card stack">
          <h1>Forma</h1>
          <p role="status">
            {status === "syncing"
              ? t("Loading your plan…", "جارٍ تحميل خطتك…")
              : t(
                  "Connect to check for an existing plan before setup.",
                  "اتصل بالإنترنت للتحقق من خطتك قبل الإعداد.",
                )}
          </p>
          {status !== "syncing" && (
            <button
              className="btn"
              onClick={() => connection.current?.refresh()}
            >
              {t("Try again", "حاول مجددًا")}
            </button>
          )}
          {status !== "syncing" && (
            <button
              className="link"
              onClick={() => void client?.auth.signOut({ scope: "local" })}
            >
              {t("Sign out", "تسجيل الخروج")}
            </button>
          )}
        </section>
      </main>
    );
  if (
    (!uid && fresh && !settings.welcomed && !Object.keys(state.days).length) ||
    editing ||
    (emptyAccount && pulled)
  ) {
    return (
      <Welcome
        editing={editing ? settings : undefined}
        cancel={editing ? () => setEditing(false) : undefined}
        hasLog={!!state.days[today]}
        finish={async ({ ar, name, routine, photos, habits }) => {
          const prior = live.current;
          if (
            prior !== state ||
            (!editing &&
              (prior.settings.welcomed || Object.keys(prior.days).length))
          )
            throw Error("Profile changed");
          const next: State = {
            ...prior,
            settings: {
              ...(uid || editing ? prior.settings : initial(true).settings),
              ar,
              name,
              habits: habits.length
                ? [...(prior.settings.habits ?? []), ...habits]
                : prior.settings.habits,
              routine: editing
                ? routine
                  ? changeRoutine(
                      prior.settings.routine,
                      routine,
                      prior.days[today] ? today : shift(today, -1),
                    )
                  : prior.settings.routine
                : routine,
              welcomed: true,
              setupAnswered: editing || !!routine,
              updatedAt: nextTime(prior.settings.updatedAt),
            },
          };
          let result = next;
          if (photos.some(Boolean)) {
            const existing = await history(scope);
            if (live.current !== prior) throw Error("Changed during setup");
            const old = visibleEntries(prior, existing).find(
              (e) => e.date === today,
            );
            if (
              old &&
              photos.some((p, i) => p && old.photos[i]) &&
              !confirm(
                t(
                  "Replace today's photo for the selected angle?",
                  "استبدال صورة اليوم للزاوية المختارة؟",
                ),
              )
            )
              throw new Error("Photo kept");
            const item = {
              date: today,
              weight: old?.weight ?? "",
              waist: old?.waist ?? "",
              notes: old?.notes ?? "",
              photos: photos.map((p, i) => p || old?.photos[i] || ""),
            };
            await writeEntry(item, scope);
            list([...existing.filter((e) => e.date !== today), item]);
            const latest = live.current;
            result = checkin(
              {
                ...latest,
                settings: {
                  ...latest.settings,
                  ...next.settings,
                  updatedAt: nextTime(latest.settings.updatedAt),
                },
              },
              today,
              item,
            );
          }
          save(result);
          if (live.current !== result) throw Error("Storage full");
          setFresh(false);
          setEditing(false);
          go("today");
          choose("");
        }}
      />
    );
  }
  return (
    <Context.Provider
      value={{
        scope,
        status,
        retry: () => connection.current?.refresh(),
        recoverChecks: (source) => {
          const merged = addMissingChecks(live.current, source);
          if (merged === live.current) return false;
          save(merged);
          if (live.current !== merged)
            throw Error("Could not save recovered checks");
          return true;
        },
        logEntry,
        today,
        date,
        select: (d) => choose(d === today ? "" : d),
        state,
        page,
        go,
        openSetup,
        t,
        settings,
        configure: (patch) =>
          save({
            ...live.current,
            settings: {
              ...live.current.settings,
              ...patch,
              updatedAt: Object.keys(patch).some(
                (k) => !["url", "compact", "reminders"].includes(k),
              )
                ? nextTime(live.current.settings.updatedAt)
                : live.current.settings.updatedAt,
            },
          }),
        day,
        edit,
        holiday: routineOn(date, settings.routine)
          ? day.mode
            ? day.mode === "holiday"
            : weekday(date) > 4 ||
              settings.holiday.includes(date) ||
              settings.synced.includes(date)
          : isHoliday(
              date,
              [...settings.holiday, ...settings.synced],
              day.mode,
            ),
        idx: sessionIndex(date, settings.routine),
        fmt,
        pop,
        toast,
        entries,
        refresh,
        due,
        locked,
        start: () => {
          edit({ active: true });
          go("training");
        },
      }}
    >
      <MotionConfig reducedMotion="user">
        <div className={"shell " + (settings.compact ? "compact" : "")}>
          <Side />
          <div className="workspace">
            <Header />
            <main
              className="container-in"
              data-update-safe={
                page === "today" &&
                date === today &&
                !blocked &&
                !popup &&
                !day.active &&
                !day.timer &&
                !day.skills?.timer &&
                !day.focus &&
                !message
              }
            >
              <Heading hour={hour} />
              {page !== "settings" && <LocalNotice />}
              {page === "today" &&
                !settings.setupAnswered &&
                (!uid || pulled) && (
                  <button
                    className="local-notice setup-notice"
                    onClick={openSetup}
                  >
                    <Settings2 size={17} />
                    <span>
                      {t(
                        "Your routine & optional photos",
                        "روتينك وصورك الاختيارية",
                      )}
                    </span>
                    <strong>{t("Personalise my plan", "تخصيص خطتي")}</strong>
                  </button>
                )}
              {page === "today" && <Readiness key={date} />}
              {locked && page !== "settings" && page !== "progress" && (
                <p className="mb-4">
                  {t(
                    "Preview only. Logging opens on this date.",
                    "للمعاينة فقط. يتاح التسجيل في هذا اليوم.",
                  )}
                </p>
              )}
              <motion.div
                key={page}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.16 }}
              >
                <Content />
              </motion.div>
              <footer className="credit" dir="ltr">
                © 2026 Matar ·{" "}
                <a
                  href="https://github.com/abohasanmater97-netizen/forma"
                  target="_blank"
                  rel="noreferrer"
                >
                  @abohasanmater97-netizen
                </a>
              </footer>
            </main>
          </div>
          <Popups popup={popup} />
          {message && (
            <div className="toast" role="status">
              {message}
            </div>
          )}
        </div>
      </MotionConfig>
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(
  <Access>
    {(scope, uid, email) => (
      <App key={scope} scope={scope} uid={uid} email={email} />
    )}
  </Access>,
);

if (import.meta.env.PROD) watchUpdates();
