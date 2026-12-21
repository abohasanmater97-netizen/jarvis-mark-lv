import { useState } from "react";
import { Camera, Check, LockKeyhole, Plus, Trash2, X } from "lucide-react";
import { FileButton, Modal, useApp } from "./context";
import { removeEntry, toPhoto, writeEntry, type Entry } from "./storage";
import { shift, type Pair } from "./plan";
import { Streak } from "./Training";
const angles: Pair[] = [
  ["Front", "الأمام"],
  ["Back", "الخلف"],
  ["Left side", "الجانب الأيسر"],
  ["Right side", "الجانب الأيمن"],
];
export function EntryForm() {
  const { t, today, entries, refresh, pop, toast } = useApp();
  const [item, set] = useState<Entry>(
    entries.find((e) => e.date === today) ?? {
      date: today,
      weight: "",
      waist: "",
      photos: ["", "", "", ""],
      notes: "",
    },
  );
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  function replacePhoto(i: number, url: string) {
    set((prev) => ({
      ...prev,
      photos: prev.photos.map((p, j) => (i === j ? url : p)),
    }));
  }
  return (
    <Modal title={t("Monthly check-in", "المتابعة الشهرية")}>
      <p>
        {t(
          "Optional, fully clothed photos only. Stored in this browser. Anyone with access to this profile can see them.",
          "الصور اختيارية وبملابس كاملة فقط. تُحفظ في هذا المتصفح ويمكن لمن يستخدم هذا الحساب رؤيتها.",
        )}
      </p>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault();
          wait(true);
          try {
            await writeEntry(item);
            await refresh();
            pop(null);
            toast(t("Check-in saved", "تم حفظ المتابعة"));
          } catch {
            fail(
              t(
                "Could not save. Check device storage.",
                "تعذّر الحفظ. تحقق من مساحة التخزين.",
              ),
            );
          } finally {
            wait(false);
          }
        }}
      >
        <fieldset className="grid grid-cols-2 gap-3" disabled={busy}>
          {angles.map((angle, i) => (
            <div className="slot" key={i}>
              {item.photos[i] ? (
                <>
                  <img src={item.photos[i]} alt={t(...angle)} />
                  <button
                    type="button"
                    className="icon"
                    aria-label={t("Remove", "إزالة")}
                    onClick={() => replacePhoto(i, "")}
                  >
                    <X />
                  </button>
                </>
              ) : (
                <FileButton
                  label={
                    <>
                      <Camera />
                      {t(...angle)}
                    </>
                  }
                  accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
                  read={async (f) => {
                    wait(true);
                    fail("");
                    try {
                      replacePhoto(i, await toPhoto(f));
                    } catch {
                      fail(
                        t(
                          "Try a JPEG or PNG under 30 MB.",
                          "جرّب صورة JPEG أو PNG أصغر من ٣٠ ميغابايت.",
                        ),
                      );
                    } finally {
                      wait(false);
                    }
                  }}
                />
              )}
            </div>
          ))}
        </fieldset>
        <div className="grid grid-cols-2 gap-3">
          {(["weight", "waist"] as const).map((k) => (
            <label key={k}>
              {k === "weight"
                ? t("Weight (kg)", "الوزن (كغ)")
                : t("Waist (cm)", "الخصر (سم)")}
              <input
                value={item[k]}
                type="number"
                step=".1"
                min="1"
                max="500"
                onChange={(e) => set({ ...item, [k]: e.target.value })}
              />
            </label>
          ))}
        </div>
        <label>
          {t("Core, energy & notes", "قوة الجذع والطاقة والملاحظات")}
          <textarea
            maxLength={2000}
            value={item.notes}
            onChange={(e) => set({ ...item, notes: e.target.value })}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button
          className="btn primary"
          disabled={
            busy ||
            !(
              item.notes.trim() ||
              item.photos.some(Boolean) ||
              item.weight ||
              item.waist
            )
          }
        >
          <Check />
          {t("Save check-in", "حفظ المتابعة")}
        </button>
      </form>
    </Modal>
  );
}
export function Progress() {
  const { entries, t, pop, due, today, fmt, refresh, toast } = useApp();
  const [angle, choose] = useState(0);
  const [first, compare] = useState("");
  const current = entries.at(-1);
  const previous = entries.slice(0, -1);
  return (
    <div className="columns">
      <section className="card stack">
        <div className="row">
          <h2>{t("Monthly check-in", "المتابعة الشهرية")}</h2>
          <LockKeyhole className="accent" />
        </div>
        <p>
          {due
            ? t(
                "Your 30-day check-in is ready. Add a note or compare up to four angles.",
                "حان موعد المتابعة كل ٣٠ يومًا. أضف ملاحظة أو قارن أربع زوايا.",
              )
            : current
              ? t("Next check-in · ", "المتابعة التالية · ") +
                fmt(shift(current.date, 30))
              : t("Start whenever you like.", "ابدأ حينما تشاء.")}
        </p>
        <button className="btn primary self-start" onClick={() => pop("entry")}>
          <Plus />
          {current?.date === today
            ? t("Edit check-in", "تعديل المتابعة")
            : t("New check-in", "متابعة جديدة")}
        </button>
        {current && (
          <>
            <div className="flex gap-2 flex-wrap">
              {angles.map((a, i) => (
                <button
                  key={i}
                  className={"btn " + (i === angle ? "selected" : "")}
                  onClick={() => choose(i)}
                >
                  {t(...a)}
                </button>
              ))}
            </div>
            {previous.length > 0 && (
              <label>
                {t("Compare with", "قارن مع")}
                <select value={first} onChange={(e) => compare(e.target.value)}>
                  {previous.map((e) => (
                    <option key={e.date} value={e.date}>
                      {fmt(e.date)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <div className="grid grid-cols-2 gap-3">
              {[previous.find((e) => e.date === first) ?? previous[0], current]
                .filter(Boolean)
                .map((e) => (
                  <div key={e.date} className="stack">
                    <small>{fmt(e.date)}</small>
                    {e.photos[angle] ? (
                      <img
                        className="rounded-xl w-full"
                        alt={t(...angles[angle])}
                        src={e.photos[angle]}
                      />
                    ) : (
                      <div className="blank">
                        <Camera />
                        {t("No photo", "لا توجد صورة")}
                      </div>
                    )}
                    <p>
                      {e.weight && e.weight + t(" kg", " كغ")}{" "}
                      {e.waist && e.waist + t(" cm waist", " سم للخصر")}
                    </p>
                    <div className="wrap-anywhere whitespace-pre-line">
                      {e.notes}
                    </div>
                    <button
                      className="btn"
                      onClick={async () => {
                        if (
                          !confirm(
                            t(
                              "Delete this check-in and its photos?",
                              "حذف هذه المتابعة وصورها؟",
                            ),
                          )
                        )
                          return;
                        try {
                          await removeEntry(e.date);
                          await refresh();
                          compare("");
                        } catch {
                          toast(t("Could not delete", "تعذّر الحذف"));
                        }
                      }}
                    >
                      <Trash2 />
                      {t("Delete", "حذف")}
                    </button>
                  </div>
                ))}
            </div>
          </>
        )}
        <p>
          {t(
            "Photos stay on this device unless you export a backup. Clearing site data removes your history.",
            "تبقى الصور على هذا الجهاز إلا عند تصدير نسخة. يؤدي مسح بيانات الموقع إلى حذف السجل.",
          )}
        </p>
      </section>
      <Streak />
    </div>
  );
}
