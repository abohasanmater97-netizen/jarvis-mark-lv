import { ShareForma, shareUrl } from "./Welcome";
import { CloudSettings } from "./Account";
import { restoreState } from "./replica";
import { useState, useEffect } from "react";
import {
  Bell,
  CalendarDays,
  Download,
  ExternalLink,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";
import { useApp, FileButton } from "./context";
import { shift } from "./plan";
import { download, parseBackup, replace, type Config } from "./storage";

export function Reminders() {
  const { t, settings, configure, toast } = useApp();
  return (
    <>
      <button
        className={"btn " + (settings.reminders ? "selected" : "")}
        onClick={async () => {
          if (settings.reminders) {
            configure({ reminders: false });
            return;
          }
          try {
            if (
              !("Notification" in window) ||
              !("serviceWorker" in navigator) ||
              (await Notification.requestPermission()) !== "granted"
            )
              throw Error();
            configure({ reminders: true });
          } catch {
            toast(
              t(
                "Notifications unavailable. Check browser permissions.",
                "الإشعارات غير متاحة. تحقق من أذونات المتصفح.",
              ),
            );
          }
        }}
      >
        <Bell />
        {settings.reminders
          ? t("Disable water reminders", "إيقاف تذكير الماء")
          : t("Enable water reminders", "تفعيل تذكير الماء")}
      </button>
      <small>
        {t(
          "Every two hours from 09:00 until 21:00 while the app is open and below the water goal.",
          "كل ساعتين بين 09:00 و21:00 عند فتح التطبيق وقبل بلوغ هدف الماء.",
        )}
      </small>
    </>
  );
}
function Calendar() {
  const termsURL = import.meta.env.VITE_SCHOOL_CALENDAR_URL?.trim();
  const { t, settings: s, configure, today, fmt, toast } = useApp();
  const [from, setFrom] = useState(today),
    [end, setEnd] = useState("");
  const [url, link] = useState(s.url);
  const [syncing, wait] = useState(false);
  async function sync(file?: File) {
    wait(true);
    try {
      const { calendarDates, syncCalendar } = await import("./calendar");
      const synced = file
        ? calendarDates(await file.text())
        : await syncCalendar(url);
      configure({ synced, url: file ? "" : url.trim() });
      if (file) link("");
      toast(t("Calendar updated", "تم تحديث التقويم"));
    } catch {
      toast(
        t(
          "No closure dates found or access blocked. Try an .ics file.",
          "تعذّر الوصول أو لم نجد عطلات. جرّب ملف ‎.ics",
        ),
      );
    } finally {
      wait(false);
    }
  }
  return (
    <section className="card stack">
      <h2 className="inline">
        <CalendarDays />
        {t("School calendar", "التقويم المدرسي")}
      </h2>
      {termsURL?.startsWith("https://") && (
        <a
          href={termsURL}
          className="inline accent"
          target="_blank"
          rel="noreferrer"
        >
          {t("School term dates", "تواريخ الفصول الدراسية")}{" "}
          <ExternalLink size={15} />
        </a>
      )}
      <p>
        {t(
          "Weekends and school breaks switch automatically. Add a holiday or staff training day below.",
          "يتغير الجدول تلقائيًا في عطلة الأسبوع والعطل المدرسية. أضف إجازة أو يوم تدريب للمعلمين.",
        )}
      </p>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const days = [from];
          for (
            let d = shift(from, 1);
            end && d <= end && days.length < 366;
            d = shift(d, 1)
          )
            days.push(d);
          configure({ holiday: [...new Set([...s.holiday, ...days])].sort() });
          setEnd("");
        }}
      >
        <div className="date-pair">
          <label>
            {t("From", "من")}
            <input
              type="date"
              required
              value={from}
              onChange={(e) => setFrom(e.target.value)}
            />
          </label>
          <label>
            {t("To (optional)", "إلى (اختياري)")}
            <input
              type="date"
              min={from}
              max={from ? shift(from, 365) : undefined}
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>
        </div>
        <button className="btn">{t("Add days off", "إضافة عطلة")}</button>
      </form>
      {s.holiday.length > 0 && (
        <div className="flex flex-wrap gap-1 max-h-40 overflow-auto">
          {s.holiday.map((d) => (
            <button
              key={d}
              className="btn"
              onClick={() =>
                configure({ holiday: s.holiday.filter((x) => x !== d) })
              }
            >
              {fmt(d)}
              <X />
            </button>
          ))}
        </div>
      )}
      <label>
        {t("Calendar URL (.ics)", "رابط التقويم (.ics)")}
        <input
          type="url"
          dir="ltr"
          maxLength={4000}
          value={url}
          placeholder="https://…"
          onChange={(e) => link(e.target.value)}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <button
          disabled={!url || syncing}
          className="btn"
          onClick={() => sync()}
        >
          <RefreshCw />
          {t("Sync now", "مزامنة الآن")}
        </button>
        <FileButton
          label={t("Open .ics", "فتح ‎.ics")}
          accept=".ics,text/calendar"
          read={sync}
        />
      </div>
      <small>
        {t(
          "Sync replaces imported holiday, INSET and closure dates. HTTPS feeds must allow browser access.",
          "تستبدل المزامنة العطل وأيام التدريب والإغلاق المستوردة. يجب أن يسمح رابط HTTPS بوصول المتصفح.",
        )}
      </small>
      {s.synced.length > 0 && (
        <details>
          <summary>
            {s.synced.length} {t("imported dates", "تاريخًا مستوردًا")}
          </summary>
          <p className="max-h-36 overflow-auto my-2">
            {s.synced.map((d) => fmt(d)).join(" · ")}
          </p>
          <button
            className="btn"
            onClick={() => {
              configure({ synced: [], url: "" });
              link("");
            }}
          >
            {t("Clear imported dates", "حذف التواريخ المستوردة")}
          </button>
        </details>
      )}
    </section>
  );
}
export function Settings() {
  const {
    t,
    entries,
    scope,
    state,
    openSetup,
    recoverChecks,
    settings: s,
    configure,
    toast,
  } = useApp();
  const [values, set] = useState(s);
  useEffect(() => set(s), [s.energy, s.protein, s.water, s.rest]);
  const fields = ["water", "energy", "rest", "protein"] as const;
  const labels = [
    t("Water (ml)", "الماء (مل)"),
    t("Training (kcal)", "التدريب (سعرة)"),
    t("Recovery (kcal)", "الراحة (سعرة)"),
    t("Protein (g)", "البروتين (غ)"),
  ];
  const error = () =>
    toast(
      t(
        "Backup failed. Check the file and available storage.",
        "تعذّر إكمال النسخ. تحقق من الملف والمساحة المتاحة.",
      ),
    );
  return (
    <div className="columns">
      <div className="stack">
        <CloudSettings />
        <section className="card stack">
          <h2>{t("Your profile", "الملف الشخصي")}</h2>
          <label>
            {t("Name", "الاسم")}
            <input
              maxLength={40}
              value={s.name}
              onChange={(e) => configure({ name: e.target.value })}
            />
          </label>
          {s.routine ? (
            <div className="stack">
              <p>
                {t("Your day", "يومك")} ·{" "}
                <bdi>
                  {s.routine.wake} – {s.routine.bed}
                </bdi>
              </p>
              <p>
                {t("Training", "التدريب")} · {s.routine.train} ·{" "}
                {s.routine.weekly.filter((i) => i !== 6).length} / 7
              </p>
            </div>
          ) : (
            <>
              {" "}
              <p>
                {[
                  s.age && s.age + t(" years", " سنة"),
                  s.sex === "male" ? t("Male", "ذكر") : "",
                  s.height && s.height + t(" cm", " سم"),
                  s.weight && s.weight + t(" kg", " كغ"),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              {!s.welcomed && (
                <p>
                  {s.ar ? s.schoolAr : s.school} ·{" "}
                  {s.ar ? s.locationAr : s.location}
                </p>
              )}
              <p>
                {t(
                  "Football fitness, strength and agility · 4 gym days, 2 pitch sessions and 1 recovery day.",
                  "لياقة كرة القدم والقوة والرشاقة · ٤ أيام في النادي وحصتان في الملعب ويوم تعافٍ.",
                )}
              </p>
            </>
          )}
          <button className="btn primary" onClick={openSetup}>
            {t("Personalise my plan", "تخصيص خطتي")}
          </button>
          <small>
            {t(
              "Update your routine or add optional progress photos.",
              "عدّل روتينك أو أضف صور تقدم اختيارية.",
            )}
          </small>
          <ShareForma t={t} />
          <div className="flex flex-wrap gap-4">
            <a
              className="link"
              href={shareUrl + "privacy"}
              target="_blank"
              rel="noreferrer"
            >
              {t("Privacy policy", "سياسة الخصوصية")}
            </a>
            <a
              className="link"
              href={shareUrl + "delete-account"}
              target="_blank"
              rel="noreferrer"
            >
              {t("Request account deletion", "طلب حذف الحساب")}
            </a>
          </div>
        </section>
        <form
          className="card stack"
          onSubmit={(e) => {
            e.preventDefault();
            configure(
              Object.fromEntries(
                fields.map((k) => [k, values[k]]),
              ) as Partial<Config>,
            );
            toast(t("Targets saved", "تم حفظ الأهداف"));
          }}
        >
          <h2>{t("Daily targets", "الأهداف اليومية")}</h2>
          <p>
            {t(
              "During growth, avoid cutting calories. Leave nutrition targets blank unless agreed with a qualified dietitian. These are references, never limits.",
              "تجنّب خفض السعرات أثناء النمو. اترك أهداف التغذية فارغة إلا باتفاق مع اختصاصي تغذية. القيم مرجعية وليست حدودًا.",
            )}
          </p>
          <div className="grid grid-cols-2 gap-4">
            {fields.map((k, i) => (
              <label key={k}>
                {labels[i]}
                <input
                  type="number"
                  required={!i}
                  min="1"
                  max="100000"
                  value={values[k] || ""}
                  placeholder={t("Optional", "اختياري")}
                  onChange={(e) => set({ ...values, [k]: +e.target.value })}
                />
              </label>
            ))}
          </div>
          <button className="btn primary">
            {t("Save targets", "حفظ الأهداف")}
          </button>
        </form>
        <section className="card stack">
          <Reminders />
        </section>
      </div>
      <div className="stack">
        {(!s.routine || s.routine.life === "school") && <Calendar />}
        <section className="card stack">
          <h2>{t("Backup & restore", "النسخ والاستعادة")}</h2>
          <p>
            {t(
              "Private, unencrypted JSON includes photos and logs. Keep it safe. Calendar links and notification permission stay on this device.",
              "ملف JSON خاص غير مشفّر يتضمن الصور والسجل. احفظه بأمان. تبقى روابط التقويم وأذونات الإشعارات على الجهاز.",
            )}
          </p>
          <button
            className="btn"
            onClick={() => download(state, entries).catch(error)}
          >
            <Download />
            {t("Export JSON", "تصدير JSON")}
          </button>
          <FileButton
            label={
              <>
                <RefreshCw />
                {t(
                  "Recover missing checks from JSON",
                  "استعادة العلامات الناقصة من JSON",
                )}
              </>
            }
            accept=".json,application/json"
            read={async (file) => {
              try {
                const backup = await parseBackup(file);
                if (
                  !confirm(
                    t(
                      "Add missing schedule and exercise checks from this backup? Existing entries and unchecked items stay unchanged.",
                      "هل تريد إضافة علامات الجدول والتمارين الناقصة؟ ستبقى السجلات الحالية والعلامات التي ألغيتها كما هي.",
                    ),
                  )
                )
                  return;
                toast(
                  recoverChecks(backup.state)
                    ? t(
                        "Missing checks recovered",
                        "تمت استعادة العلامات الناقصة",
                      )
                    : t("No missing checks", "لا توجد علامات ناقصة"),
                );
              } catch {
                error();
              }
            }}
          />
          <FileButton
            label={
              <>
                <Upload />
                {t("Import JSON", "استيراد JSON")}
              </>
            }
            accept=".json,application/json"
            read={async (file) => {
              try {
                const data = await parseBackup(file);
                if (
                  !confirm(
                    t(
                      "Replace this profile’s logs, settings and photos? Changes sync to your signed-in account.",
                      "هل تريد استبدال السجلات والإعدادات والصور؟ ستتزامن التغييرات مع حسابك.",
                    ),
                  )
                )
                  return;
                data.state.settings.url = s.url;
                data.state.settings.reminders = s.reminders;
                await replace(
                  { ...data, state: restoreState(state, data) },
                  scope,
                );
                location.reload();
              } catch {
                error();
              }
            }}
          />
        </section>
      </div>
    </div>
  );
}
