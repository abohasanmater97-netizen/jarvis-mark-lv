import { useState } from "react";
import { Eye, EyeOff, Plus, RotateCcw, X } from "lucide-react";
import { Modal, useApp } from "./context";
import { saveSchedule, type Block } from "./timeline";
import type { ScheduleChange } from "./storage";

export function ScheduleEditor({
  rows,
  close,
}: {
  rows: Block[];
  close: () => void;
}) {
  const { date, today, fmt, t, settings, configure } = useApp();
  const [repeat, choose] = useState<ScheduleChange["repeat"]>(
    date < today ? "once" : "daily",
  );
  const [initial] = useState(rows);
  const [draft, setDraft] = useState(initial);
  const when = fmt(date, { weekday: "long", day: "numeric", month: "short" });
  function patch(key: string, change: Partial<Block>) {
    setDraft(draft.map((b) => (b.key === key ? { ...b, ...change } : b)));
  }
  function save(reset = false) {
    const blocks: ScheduleChange["blocks"] = {};
    if (!reset)
      for (const row of draft) {
        const prior = initial.find((b) => b.key === row.key);
        const fields: ScheduleChange["blocks"][string] = {};
        if (row.time !== prior?.time) fields.time = row.time;
        if (row.end !== prior?.end) fields.end = row.end;
        if (row.name.trim() !== prior?.name.trim())
          fields.name = row.name.trim();
        if (!!row.hidden !== !!prior?.hidden) fields.hidden = !!row.hidden;
        if (Object.keys(fields).length) blocks[row.key] = fields;
      }
    if (reset || Object.keys(blocks).length)
      configure({
        scheduleChanges: saveSchedule(settings.scheduleChanges, {
          from: date,
          repeat,
          blocks,
          ...(reset ? { reset: true } : {}),
        }),
      });
    close();
  }
  return (
    <Modal title={t("Edit schedule", "تعديل الجدول")} close={close}>
      <form
        className="schedule-editor"
        onSubmit={(e) => {
          e.preventDefault();
          save();
        }}
      >
        <label>
          {t("Apply changes to", "تطبيق التعديلات على")}
          <select
            value={repeat}
            onChange={(e) => choose(e.target.value as ScheduleChange["repeat"])}
          >
            {date >= today && (
              <>
                <option value="daily">{t("Every day", "كل يوم")}</option>
                <option value="weekly">
                  {t("Every ", "كل يوم ") + fmt(date, { weekday: "long" })}
                </option>
              </>
            )}
            <option value="once">
              {t("This date only", "هذا التاريخ فقط")}
            </option>
          </select>
        </label>
        <small>
          {repeat === "once" ? when : t("Starting ", "بدءًا من ") + when} ·{" "}
          {t("Your checkmarks stay saved.", "تبقى علامات الإنجاز محفوظة.")}
        </small>
        <div className="schedule-fields">
          {draft.map((row) => {
            const added = !initial.some((b) => b.key === row.key);
            const title =
              initial.find((b) => b.key === row.key)?.name ??
              t("New activity", "نشاط جديد");
            const linked =
              ["training", "study1", "study2"].includes(row.key) ||
              row.key.startsWith("habit-");
            return (
              <div
                key={row.key}
                className={
                  "schedule-field" + (row.hidden ? " muted-block" : "")
                }
              >
                {linked ? (
                  <span>{row.name}</span>
                ) : (
                  <input
                    aria-label={added ? title : t("Name of ", "اسم ") + title}
                    maxLength={100}
                    required
                    pattern=".*\S.*"
                    disabled={row.hidden}
                    value={row.name}
                    placeholder={t("Activity name", "اسم النشاط")}
                    onChange={(e) => patch(row.key, { name: e.target.value })}
                  />
                )}
                <input
                  type="time"
                  dir="ltr"
                  required
                  aria-label={t("Time for ", "وقت ") + title}
                  disabled={row.hidden}
                  value={row.time}
                  onChange={(e) => patch(row.key, { time: e.target.value })}
                />
                {added ? (
                  <button
                    type="button"
                    className="icon"
                    aria-label={t("Remove activity", "حذف النشاط")}
                    onClick={() => setDraft(draft.filter((b) => b !== row))}
                  >
                    <X size={17} />
                  </button>
                ) : (
                  <button
                    type="button"
                    className="icon"
                    aria-label={
                      (row.hidden
                        ? t("Show ", "إظهار ")
                        : t("Hide ", "إخفاء ")) + title
                    }
                    onClick={() =>
                      patch(
                        row.key,
                        row.hidden
                          ? { hidden: false }
                          : {
                              ...initial.find((b) => b.key === row.key),
                              hidden: true,
                            },
                      )
                    }
                  >
                    {row.hidden ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                )}
                {row.end !== undefined && (
                  <>
                    <span>{t("Ends at", "ينتهي عند")}</span>
                    <input
                      type="time"
                      dir="ltr"
                      aria-label={t("End time for ", "وقت انتهاء ") + title}
                      required
                      disabled={row.hidden}
                      value={row.end}
                      onChange={(e) => patch(row.key, { end: e.target.value })}
                    />
                  </>
                )}
              </div>
            );
          })}
          {!!settings.scheduleChanges?.length && (
            <button
              type="button"
              className="link inline"
              onClick={() => {
                if (
                  confirm(
                    t(
                      "Restore the original schedule for the selected dates? This removes custom activities from the timeline and keeps your logs.",
                      "استعادة الجدول الأصلي للتواريخ المحددة؟ ستختفي الأنشطة المضافة من الجدول وتبقى السجلات محفوظة.",
                    ),
                  )
                )
                  save(true);
              }}
            >
              <RotateCcw size={14} />
              {t("Restore original schedule", "استعادة الجدول الأصلي")}
            </button>
          )}
        </div>
        <div className="schedule-actions">
          <button
            className="btn"
            type="button"
            onClick={() => {
              const key = "custom-" + crypto.randomUUID().replaceAll("-", "");
              setDraft([
                ...draft,
                { name: "", time: "12:00", detail: "", key },
              ]);
              requestAnimationFrame(() =>
                document
                  .querySelector<HTMLInputElement>(
                    ".schedule-field:last-of-type input",
                  )
                  ?.focus(),
              );
            }}
          >
            <Plus />
            {t("Add activity", "إضافة نشاط")}
          </button>
          <button className="btn primary" type="submit">
            {t("Save changes", "حفظ التعديلات")}
          </button>
        </div>
      </form>
    </Modal>
  );
}
