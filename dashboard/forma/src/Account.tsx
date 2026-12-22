import {
  useEffect,
  useState,
  createContext,
  useContext,
  type ReactNode,
} from "react";
import {
  Cloud,
  CloudOff,
  LoaderCircle,
  LogOut,
  RefreshCw,
  UserRound,
} from "lucide-react";
import { authKey, client, validProject, type Status } from "./cloud";
import { useApp } from "./context";
import { hasCustomSettings } from "./replica";
import { read } from "./storage";
import { rememberLink, forgetLink } from "./link";

import type { Translate } from "./plan";
type Identity = { id: string; email?: string };
function cached(): Identity | null {
  try {
    return (
      (client && JSON.parse(localStorage.getItem(authKey) ?? "null")?.user) ||
      null
    );
  } catch {
    return null;
  }
}
const Account = createContext<{
  user: Identity | null;
  signIn: () => void;
  register: () => void;
}>({
  user: null,
  signIn: () => {},
  register: () => {},
});
export const useAccount = () => useContext(Account);
export function Access({
  children,
}: {
  children: (scope: string, uid: string, email?: string) => ReactNode;
}) {
  const [user, set] = useState(cached);
  const [login, show] = useState<boolean | "register">(false);
  useEffect(() => {
    const sub = client?.auth.onAuthStateChange((event, session) => {
      if (event === "INITIAL_SESSION" && !session && !navigator.onLine) return;
      set(session?.user ?? null);
      if (session) show(false);
      if (event === "SIGNED_OUT") show(true);
    });
    return () => sub?.data.subscription.unsubscribe();
  }, []);
  const uid = user?.id ?? "";
  const scope = uid ? ":" + authKey + ":" + uid : "";
  return (
    <Account.Provider
      value={{
        user,
        signIn: () => show(true),
        register: () => show("register"),
      }}
    >
      {login && !uid ? (
        <Login register={login === "register"} close={() => show(false)} />
      ) : (
        children(scope, uid, user?.email)
      )}
    </Account.Provider>
  );
}
function Login({ close, register }: { close: () => void; register: boolean }) {
  const [ar, lang] = useState(document.documentElement.lang === "ar");
  const t: Translate = (a, b) => (ar ? b : a);
  const [local] = useState(() => read());
  const hasProfile =
    hasCustomSettings(local.settings) ||
    !!Object.keys(local.days).length ||
    !!Object.keys(local.checkins ?? {}).length;
  const [linkLocal, allowLink] = useState(!local.settings.routine);
  const [password, usePassword] = useState(register);
  const [sent, markSent] = useState(false);
  const [signup, toggle] = useState(register),
    [busy, wait] = useState(false),
    [message, say] = useState("");
  useEffect(() => {
    document.documentElement.dir = ar ? "rtl" : "ltr";
    document.documentElement.lang = ar ? "ar" : "en";
  }, [ar]);
  return (
    <main className="access">
      <section className="card stack">
        <div className="row">
          <div className="brand" dir="ltr">
            <img src="./mark.svg" alt="" />
            Forma
          </div>
          <button className="btn" onClick={() => lang(!ar)}>
            {ar ? "EN" : "عربي"}
          </button>
        </div>
        <h1>
          {sent
            ? t("Check your email", "تحقق من بريدك")
            : signup
              ? t("Create your account", "أنشئ حسابك")
              : hasProfile && linkLocal
                ? t("Sync this profile", "مزامنة هذا الملف")
                : t("Sign in to Forma", "تسجيل الدخول إلى Forma")}
        </h1>
        {sent ? (
          <>
            <p role="status">
              {t(
                "Open the email link on this device in the same browser. Return here and wait for Synced before signing in on another device.",
                "افتح رابط البريد على هذا الجهاز في المتصفح نفسه. انتظر ظهور تمت المزامنة قبل تسجيل الدخول على جهاز آخر.",
              )}
            </p>
            <button
              className="btn"
              onClick={() => {
                forgetLink(authKey);
                markSent(false);
              }}
            >
              {t("Use another email", "استخدام بريد آخر")}
            </button>
          </>
        ) : (
          <>
            {hasProfile && (
              <div className="row link-summary">
                <strong>{local.settings.name}</strong>
                <small>
                  {Object.keys(local.days).length}{" "}
                  {t("saved days", "يوم محفوظ")}
                </small>
              </div>
            )}
            <p>
              {hasProfile && linkLocal
                ? t(
                    "Keep your plan and history. Signing in adds missing days and checks to your account and keeps the original copy on this device. Photos stay local.",
                    "احتفظ بجدولك وسجلّك. يضيف تسجيل الدخول الأيام والعلامات الناقصة إلى حسابك ويُبقي النسخة الأصلية على جهازك. الصور محلية.",
                  )
                : signup
                  ? t(
                      "Use your own email and a new password. Confirm your address, then sign in with the same details on your phone and laptop.",
                      "استخدم بريدك وكلمة مرور جديدة. أكّد بريدك ثم سجّل الدخول بالبيانات نفسها على هاتفك وحاسوبك.",
                    )
                  : t(
                      "Use the same email as your laptop to load your saved profile and schedule.",
                      "استخدم بريد الحاسوب نفسه لتحميل ملفك وجدولك المحفوظين.",
                    )}
            </p>
            <form
              className="stack"
              onSubmit={async (e) => {
                e.preventDefault();
                const form = new FormData(e.currentTarget);
                const credentials = {
                  email: String(form.get("email")).trim(),
                  password: String(form.get("password")),
                };
                wait(true);
                say("");
                try {
                  if (hasProfile && linkLocal)
                    rememberLink(authKey, credentials.email);
                  else forgetLink(authKey);
                  if (!password) {
                    const { error } = await client!.auth.signInWithOtp({
                      email: credentials.email,
                      options: {
                        emailRedirectTo: location.origin + location.pathname,
                        shouldCreateUser: true,
                      },
                    });
                    if (error) throw error;
                    markSent(true);
                    return;
                  }
                  const { error, data } = signup
                    ? await client!.auth.signUp({
                        ...credentials,
                        options: {
                          emailRedirectTo: location.origin + location.pathname,
                        },
                      })
                    : await client!.auth.signInWithPassword(credentials);
                  if (error) throw error;
                  if (!data.session) markSent(true);
                } catch (error) {
                  forgetLink(authKey);
                  const code = (error as { code?: string })?.code;
                  if (
                    code === "over_email_send_rate_limit" ||
                    code === "over_request_rate_limit"
                  ) {
                    say(
                      t(
                        "Too many attempts. Please wait before trying again.",
                        "محاولات كثيرة. انتظر قبل إعادة المحاولة.",
                      ),
                    );
                    return;
                  }
                  say(
                    !password
                      ? t(
                          "Email delivery is unavailable. Try your password or continue on this device.",
                          "تعذّر إرسال الرابط. جرّب كلمة المرور أو تابع على هذا الجهاز.",
                        )
                      : signup
                        ? t(
                            "Could not create account. Check your details and password requirements.",
                            "تعذّر إنشاء الحساب. تحقق من البيانات وشروط كلمة المرور.",
                          )
                        : t(
                            "Check your connection, email confirmation and password.",
                            "تحقق من الاتصال وتأكيد البريد وكلمة المرور.",
                          ),
                  );
                } finally {
                  wait(false);
                }
              }}
            >
              {hasProfile && local.settings.routine && (
                <label className="inline">
                  <input
                    style={{ width: 18, margin: 0 }}
                    type="checkbox"
                    checked={linkLocal}
                    onChange={(e) => allowLink(e.target.checked)}
                  />
                  {t(
                    "This local plan is mine. Add it to my account.",
                    "هذه خطتي المحلية. أضفها إلى حسابي.",
                  )}
                </label>
              )}
              <label>
                {t("Email", "البريد الإلكتروني")}
                <input
                  dir="ltr"
                  type="email"
                  name="email"
                  required
                  autoComplete="email"
                />
              </label>
              {password && (
                <label>
                  {t("Password", "كلمة المرور")}
                  <input
                    dir="ltr"
                    type="password"
                    name="password"
                    minLength={signup ? 8 : 1}
                    autoComplete={signup ? "new-password" : "current-password"}
                    required
                  />
                </label>
              )}
              {message && <p role="status">{message}</p>}
              <button disabled={busy} className="btn primary">
                {busy ? (
                  <LoaderCircle className="animate-spin" />
                ) : !password ? (
                  hasProfile && linkLocal ? (
                    t("Sync this profile", "مزامنة هذا الملف")
                  ) : (
                    t("Email me a sign-in link", "أرسل رابط الدخول")
                  )
                ) : signup ? (
                  t("Create account", "إنشاء حساب")
                ) : (
                  t("Sign in", "تسجيل الدخول")
                )}
              </button>
            </form>
            <button
              className="link"
              onClick={() => {
                usePassword(!password);
                toggle(false);
                say("");
              }}
            >
              {password
                ? t("Use an email link", "استخدام رابط البريد")
                : t("Use a password", "استخدام كلمة مرور")}
            </button>
            {password && (
              <button
                className="link"
                onClick={() => {
                  toggle(!signup);
                  say("");
                }}
              >
                {signup
                  ? t("Already registered? Sign in", "لديك حساب؟ سجّل الدخول")
                  : t("Create account", "إنشاء حساب")}
              </button>
            )}
          </>
        )}
        <button
          className="btn"
          onClick={() => {
            if (sent) forgetLink(authKey);
            close();
          }}
        >
          {t("Continue on this device", "متابعة على هذا الجهاز")}
        </button>
      </section>
    </main>
  );
}
const statusText = (s: Status, t: Translate) =>
  s === "synced"
    ? t("Synced", "تمت المزامنة")
    : s === "syncing"
      ? t("Syncing", "جارٍ التزامن")
      : s === "error"
        ? t("Retry sync", "إعادة المزامنة")
        : t("Offline", "غير متصل");
export function LocalNotice() {
  const { user, signIn } = useContext(Account);
  const { t, state } = useApp();
  if (
    !client ||
    user ||
    (!state.settings.routine &&
      !Object.keys(state.days).length &&
      !Object.keys(state.checkins ?? {}).length)
  )
    return null;
  return (
    <button className="local-notice" onClick={signIn}>
      <CloudOff size={16} />
      <span>{t("Saved only on this device", "محفوظ على هذا الجهاز فقط")}</span>
      <strong>{t("Sign in to sync", "سجّل الدخول للمزامنة")}</strong>
    </button>
  );
}
export function SyncIndicator() {
  const { status, t, go } = useApp();
  const { user, signIn } = useContext(Account);
  const Icon = user
    ? status === "syncing"
      ? RefreshCw
      : status === "synced"
        ? Cloud
        : CloudOff
    : client
      ? UserRound
      : CloudOff;
  const label = user
    ? statusText(status, t)
    : client
      ? t("Sign in", "تسجيل الدخول")
      : t("Local only", "محلي فقط");
  return (
    <button
      className={"sync-label inline " + status}
      aria-label={label}
      title={label}
      onClick={() => (user || !client ? go("settings") : signIn())}
    >
      <Icon size={16} />
      <span>{label}</span>
    </button>
  );
}
export function CloudSettings() {
  const { t, status, retry, toast } = useApp();
  const { user, signIn } = useContext(Account);
  return (
    <section className="card stack">
      <div className="row">
        <h2 className="inline">
          <Cloud className="accent" />
          {t("Cloud sync", "المزامنة السحابية")}
        </h2>
        {user && <small>{statusText(status, t)}</small>}
      </div>
      {!client ? (
        <>
          <p>
            {t(
              "Local only. After running the Forma SQL migration, connect the same Supabase project on each device.",
              "التخزين محلي. بعد تشغيل ملف SQL اربط مشروع Supabase نفسه على كل جهاز.",
            )}
          </p>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const url = String(f.get("url")).trim().replace(/\/$/, "");
              const key = String(f.get("key")).trim();
              if (!validProject(url, key))
                return toast(
                  t(
                    "Use your project URL and public publishable key.",
                    "استخدم رابط المشروع والمفتاح العام للنشر.",
                  ),
                );
              localStorage.setItem(
                "forma.project",
                JSON.stringify({ url, key }),
              );
              location.reload();
            }}
          >
            <label>
              {t("Project URL", "رابط المشروع")}
              <input
                type="url"
                name="url"
                placeholder="https://….supabase.co"
                dir="ltr"
                required
              />
            </label>
            <label>
              {t("Publishable key", "المفتاح العام للنشر")}
              <input
                autoComplete="off"
                name="key"
                placeholder="sb_publishable_…"
                dir="ltr"
                required
              />
            </label>
            <button className="btn">
              {t("Connect project", "ربط المشروع")}
            </button>
          </form>
        </>
      ) : !user ? (
        <>
          <p>
            {t(
              "Start on the device with your saved schedule. Use the same email on your second device.",
              "ابدأ بالجهاز الذي يحتوي على جدولك المحفوظ. استخدم البريد نفسه على جهازك الثاني.",
            )}
          </p>
          <button className="btn primary" onClick={signIn}>
            {t("Sync this profile", "مزامنة هذا الملف")}
          </button>
        </>
      ) : (
        <>
          <b className="wrap-anywhere">{user.email}</b>
          <p>
            {t(
              "Logs, settings and measurements sync. Photos, reminder permissions and calendar links stay local.",
              "تتزامن السجلات والإعدادات والقياسات. تبقى الصور وأذونات التذكير وروابط التقويم محلية.",
            )}
          </p>
          {status === "error" && (
            <p role="alert">
              {t(
                "Changes saved locally. Check your connection and Supabase migration.",
                "حُفظت التغييرات محليًا. تحقق من الاتصال وإعداد قاعدة البيانات.",
              )}
            </p>
          )}
          <button className="btn" onClick={retry}>
            <RefreshCw />
            {t("Sync now", "مزامنة الآن")}
          </button>
          <button
            className="btn"
            disabled={status !== "synced" || !user.email}
            onClick={() => {
              if (
                !user.email ||
                !confirm(
                  t(
                    "Add missing days and checks from this browser? Existing values stay unchanged.",
                    "هل تريد إضافة الأيام والعلامات الناقصة من هذا المتصفح مع الاحتفاظ بالأيام المحفوظة؟",
                  ),
                )
              )
                return;
              rememberLink(authKey, user.email);
              retry();
            }}
          >
            {t("Add missing local history", "إضافة السجل المحلي الناقص")}
          </button>
          <button
            className="btn"
            onClick={async () => {
              const { error } = await client!.auth.signOut({ scope: "local" });
              if (error)
                toast(t("Reconnect to sign out", "أعد الاتصال لتسجيل الخروج"));
            }}
          >
            <LogOut />
            {t("Sign out", "تسجيل الخروج")}
          </button>
        </>
      )}
      {!user && localStorage.getItem("forma.project") && (
        <button
          className="link"
          onClick={() => {
            localStorage.removeItem("forma.project");
            location.reload();
          }}
        >
          {t("Disconnect project", "فصل المشروع")}
        </button>
      )}
    </section>
  );
}
