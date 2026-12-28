import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useApp } from "../forma/src/context.tsx";
import { initial } from "../forma/src/storage.ts";
import { merge, tables } from "../forma/src/replica.ts";
import "./panel.css";
import "./hand.js";

// Only the embedded app uses this transport. No cloud credentials enter the renderer.
export const client = null;
export function watchUpdates() {}
export const useAccount = () => ({ user: { id: "holo" } });
export function LocalNotice() {
  return null;
}
export function Access({ children }) {
  return children(":holo", "holo");
}

const pending = new Map();
let channel,
  sequence = 0;
const ready = new Promise((resolve) => {
  new QWebChannel(qt.webChannelTransport, (q) => {
    channel = q.objects.forma;
    channel.response.connect((id, raw) => {
      const handler = pending.get(id);
      if (handler) {
        pending.delete(id);
        const result = JSON.parse(raw);
        if (result.error) handler.reject(new Error(result.error));
        else handler.resolve(result);
      }
    });
    resolve();
  });
});
async function request(body) {
  await ready;
  return new Promise((resolve, reject) => {
    pending.set(++sequence, { resolve, reject });
    channel.request(sequence, JSON.stringify(body));
  });
}
let detail = "",
  discard = null;
export function connect(uid, get, apply, status) {
  let remote,
    baseline,
    version = 0,
    saved = 0,
    timer,
    busy = false,
    closed = false,
    conflict = false;
  function report(value) {
    status(value);
    channel?.state(value, version !== saved);
  }
  function schedule(ms) {
    clearTimeout(timer);
    if (!closed) timer = setTimeout(run, ms);
  }
  async function run() {
    if (closed || busy || conflict) return;
    busy = true;
    const revision = version;
    try {
      if (revision !== saved) {
        // Only commit explicit edits. Never push calculated defaults during a pull.
        const current = get();
        const { pending: edits } = merge(current, remote, uid);
        const writes = [];
        for (const table of tables) {
          for (const row of edits[table]) {
            const previous = remote[table].find((r) => r.date === row.date);
            if (
              table === "user_profiles" &&
              current.settings.updatedAt === baseline.settings.updatedAt
            )
              continue;
            if (
              table === "daily_logs" &&
              current.days[row.date]?.updatedAt ===
                baseline.days[row.date]?.updatedAt
            )
              continue;
            writes.push({ table, row, expected: previous?.updated_at ?? null });
          }
        }
        if (writes.length) {
          const { changes } = await request({ action: "save", writes });
          for (const { table, row } of changes) {
            remote[table] = [
              ...remote[table].filter((r) => r.date !== row.date),
              row,
            ];
          }
        }
        baseline = current;
        saved = revision;
      } else {
        if (
          remote &&
          (document.querySelector("dialog[open],#holo-keys") ||
            document.activeElement?.matches("input,select,textarea"))
        )
          return;
        const snapshot = await request({ action: "load" });
        if (
          version !== revision ||
          closed ||
          (remote && document.querySelector("dialog[open],#holo-keys"))
        )
          return;
        if (!snapshot.user_profiles.length) throw Error("empty");
        const { state } = merge(initial(true), snapshot, uid);
        remote = snapshot;
        // Keep this panel's display preferences while updating shared data.
        state.settings.compact = get().settings.compact;
        if (JSON.stringify(state) !== JSON.stringify(get())) apply(state);
        baseline = state;
      }
      detail = "";
      if (!closed && saved === version) report("synced");
    } catch (err) {
      conflict = err.message === "conflict";
      detail = conflict
        ? "Changed on another device. Reload before editing."
        : err.message === "account"
          ? "Reconnect Forma in JARVIS."
          : "Sync failed. Tap to retry.";
      if (!closed) report("error");
    } finally {
      busy = false;
      if (!closed && !conflict)
        schedule(version !== revision ? 80 : detail ? 12000 : 30000);
    }
  }
  discard = () => {
    if (
      conflict &&
      !confirm(
        "Reload the latest Forma data and discard unsynced edits in this panel?",
      )
    )
      return;
    if (conflict) {
      saved = version;
      remote = null;
    }
    conflict = false;
    report("syncing");
    schedule(0);
  };
  window.formaRefresh = () => {
    if (!busy && !conflict && saved === version &&
        !document.querySelector("dialog[open],#holo-keys")) schedule(0);
  };
  schedule(0);
  return {
    change() {
      version++;
      report(conflict ? "error" : "syncing");
      if (!conflict) schedule(220);
    },
    refresh: discard,
    close() {
      delete window.formaRefresh;
      closed = true;
      clearTimeout(timer);
    },
  };
}

export function SyncIndicator() {
  const { status, go, t, toast, date, page } = useApp();
  const [water, showWater] = useState(false);
  useEffect(() => {
    const localOnly = (e) => {
      if (
        e.target.closest(
          "input[type=file],button:has(.lucide-camera),button:has(.lucide-download),a[target=_blank]",
        )
      ) {
        e.preventDefault();
        e.stopPropagation();
        toast(
          t(
            "Open Forma directly for photos, files and external links.",
            "افتح فورما مباشرة للصور والملفات والروابط الخارجية.",
          ),
        );
      }
    };
    document.addEventListener("click", localOnly, true);
    const main = document.querySelector(".workspace main");
    if (main) main.inert = water;
    window.formaGo = (page) => {
      if (document.querySelector("dialog[open]")) {
        toast(t("Close the editor first", "أغلق المحرر أولاً"));
        return;
      }
      showWater(page === "water");
      go(page === "water" ? "nutrition" : page);
    };
    channel?.section(water ? "water" : page);
    return () => {
      delete window.formaGo;
      if (main) main.inert = false;
      document.removeEventListener("click", localOnly, true);
    };
  });
  return (
    <>
      <button
        className={"sync-label inline " + status}
        onClick={() => discard?.()}
      >
        {status === "error"
          ? detail
          : status === "synced"
            ? t("Synced", "متزامن")
            : t("Saving…", "جارٍ الحفظ…")}
      </button>
      {water && createPortal(<Water key={date} />, document.body)}
    </>
  );
}

function Water() {
  const { day, settings, edit, locked, t, configure } = useApp();
  const [selected, select] = useState(-1);
  const [amount, setAmount] = useState("250");
  const [undo, setUndo] = useState(null);
  const drinks = day.water;
  const fingerprint = JSON.stringify(drinks);
  useEffect(() => {
    select(-1);
    setAmount("250");
  }, [fingerprint]);
  const total = drinks.reduce((a, b) => a + b, 0);
  const percent = Math.floor((100 * total) / settings.water);
  const goal = selected === -2;
  const ml = t("ml", "مل");
  const valid =
    Number.isInteger(+amount) &&
    +amount > 0 &&
    +amount <= (goal ? 1000000 : 5000);
  function choose(index) {
    select(index);
    setAmount(String(index === -2 ? settings.water : (drinks[index] ?? 250)));
  }
  function commit(next) {
    edit({ water: next });
    setUndo({ before: drinks, after: next });
    choose(-1);
  }
  const canUndo = undo && JSON.stringify(undo.after) === JSON.stringify(drinks);
  return (
    <div id="water-view">
      <section className="water-overview">
        <h1>{t("Water", "الماء")}</h1>
        <div
          className="water-gauge"
          style={{ "--fill": Math.min(percent, 100) + "%" }}
        >
          <strong>
            {total.toLocaleString("en-GB")} <small>{ml}</small>
          </strong>
          <span>
            {percent}% · {t("Goal", "الهدف")} {settings.water} {ml}
          </span>
        </div>
        <div className="water-buttons">
          {[250, 500, 1000].map((n) => (
            <button
              disabled={locked}
              key={n}
              onClick={() => commit([...drinks, n])}
            >
              +{n} {ml}
            </button>
          ))}
        </div>
        <div className="water-buttons">
          <button onClick={() => choose(-2)}>
            {t("Edit daily goal", "تعديل الهدف")}
          </button>
          <button
            disabled={!canUndo || locked}
            onClick={() => {
              edit({ water: undo.before });
              setUndo(null);
              choose(-1);
            }}
          >
            {t("Undo", "تراجع")}
          </button>
        </div>
      </section>
      <section>
        <h2>
          {goal
            ? t("Daily goal", "الهدف اليومي")
            : selected < 0
              ? t("Log a drink", "إضافة مشروب")
              : t("Edit drink", "تعديل مشروب") + " " + (selected + 1)}
        </h2>
        <div className="water-buttons">
          <button onClick={() => setAmount(String(Math.max(1, +amount - 50)))}>
            −50
          </button>
          <input
            value={amount}
            type="number"
            aria-label={t("Millilitres", "ملليلتر")}
            onChange={(e) => setAmount(e.target.value)}
          />
          <button onClick={() => setAmount(String(+amount + 50))}>+50</button>
          <button
            className="save-drink"
            disabled={!valid || (!goal && locked)}
            onClick={() => {
              if (goal) {
                configure({ water: +amount });
                choose(-1);
              } else
                commit(
                  selected < 0
                    ? [...drinks, +amount]
                    : drinks.map((v, i) => (i === selected ? +amount : v)),
                );
            }}
          >
            {selected === -1 ? t("Add", "إضافة") : t("Save", "حفظ")}
          </button>
        </div>
        {selected !== -1 && (
          <div className="water-buttons">
            <button onClick={() => choose(-1)}>{t("Cancel", "إلغاء")}</button>
            {!goal && (
              <button
                disabled={locked}
                onClick={() => commit(drinks.filter((_, i) => i !== selected))}
              >
                {t("Remove drink", "حذف المشروب")}
              </button>
            )}
          </div>
        )}
        <h2>
          {t("Drink history", "سجل المشروبات")} · {drinks.length}
        </h2>
        <p>
          {locked
            ? t("Preview only", "معاينة فقط")
            : drinks.length
              ? t("Select a drink to correct it.", "اختر مشروباً لتعديله.")
              : t(
                  "No drinks logged on this date.",
                  "لم تضف أي مشروب لهذا اليوم.",
                )}
        </p>
        {drinks.map((n, i) => (
          <button
            key={i}
            className="drink-entry"
            aria-pressed={selected === i}
            disabled={locked}
            onClick={() => choose(i)}
          >
            <span>{i + 1}</span> {n} {ml} <b>{t("Edit", "تعديل")}</b>
          </button>
        ))}
      </section>
    </div>
  );
}
export function CloudSettings() {
  const { t } = useApp();
  return (
    <section className="card">
      <h2>{t("Connected through JARVIS", "متصل عبر جارفيس")}</h2>
      <p>
        {t(
          "Edits sync to your Forma account. Use the Forma app for private photos, imports and account settings.",
          "تُحفظ التغييرات في حساب فورما. استخدم تطبيق فورما للصور الخاصة والاستيراد وإعدادات الحساب.",
        )}
      </p>
    </section>
  );
}
