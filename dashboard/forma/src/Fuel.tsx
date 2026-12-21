import { useState } from "react";
import {
  ArrowUpRight,
  Droplet,
  Plus,
  Trash2,
  Utensils,
  Undo2,
} from "lucide-react";
import { Modal, useApp } from "./context";
import type { Pair } from "./plan";

const ideas: { name: Pair; kcal: number; protein: number }[] = [
  { name: ["Chicken rice bowl", "طبق أرز بالدجاج"], kcal: 540, protein: 36 },
  { name: ["Eggs on toast", "بيض على خبز محمص"], kcal: 340, protein: 19 },
  {
    name: ["Greek yoghurt & oats", "زبادي يوناني بالشوفان"],
    kcal: 310,
    protein: 20,
  },
  { name: ["Tuna wrap", "لفافة تونة"], kcal: 420, protein: 28 },
  {
    name: ["Banana & milk shake", "مخفوق الموز والحليب"],
    kcal: 245,
    protein: 10,
  },
];
export function Hydration() {
  const { day, settings, edit, t, pop, locked, go, page } = useApp();
  const ml = day.water.reduce((a, b) => a + b, 0);
  const pct = Math.min(100, Math.floor((100 * ml) / settings.water));
  const unit = t("ml", "مل");
  return (
    <section className="card stack hydration">
      <div className="row">
        <h2 className="inline">
          <Droplet className="accent" />
          {t("Hydration", "الترطيب")}
        </h2>
        {page === "today" ? (
          <button
            className="icon"
            aria-label={t("View hydration", "عرض الترطيب")}
            onClick={() => go("nutrition")}
          >
            <ArrowUpRight />
          </button>
        ) : (
          <button
            className="icon"
            disabled={!day.water.length || locked}
            onClick={() => edit({ water: day.water.slice(0, -1) })}
            aria-label={t("Undo last drink", "تراجع عن آخر مشروب")}
          >
            <Undo2 />
          </button>
        )}
      </div>
      <div className="row">
        <div>
          <div className="inline items-baseline!">
            <strong className="metric">
              {(ml / 1000).toLocaleString("en-GB", {
                minimumFractionDigits: 1,
                maximumFractionDigits: 3,
              })}{" "}
              {t("L", "ل")}
            </strong>
            <span className="muted">
              / {settings.water / 1000} {t("L", "ل")}
            </span>
          </div>
          <p className="mt-1">
            {ml >= settings.water
              ? t("Target reached", "وصلت إلى الهدف")
              : ((settings.water - ml) / 1000)
                  .toFixed(3)
                  .replace(/0+$/, "")
                  .replace(/\.$/, "") + t(" L to go", " ل متبقية")}
          </p>
        </div>
        <div className="water-ring">
          <svg viewBox="0 0 80 80">
            <circle cx="40" cy="40" r="35" />
            <circle
              cx="40"
              cy="40"
              r="35"
              pathLength="100"
              strokeDasharray={pct + " 100"}
              strokeLinecap={pct ? "round" : "butt"}
            />
          </svg>
          <b>{pct}%</b>
        </div>
      </div>
      <div className="quick">
        {[250, 500, 1000].map((n) => (
          <button
            className="btn"
            disabled={locked}
            key={n}
            onClick={() => edit({ water: [...day.water, n] })}
          >
            +{n === 1000 ? t("1 L", "١ ل") : n + " " + unit}
          </button>
        ))}
        <button
          className="btn"
          disabled={locked}
          onClick={() => pop("water")}
          aria-label={t("Custom amount", "كمية مخصصة")}
        >
          <Plus />
        </button>
      </div>
      {page === "nutrition" && day.water.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {day.water.map((n, i) => (
            <button
              className="btn"
              key={i}
              onClick={() =>
                edit({ water: day.water.filter((_, j) => j !== i) })
              }
            >
              {n} {unit}
              <Trash2 />
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
export function Food() {
  const { t, day, idx, pop, settings, locked, page, go, edit } = useApp();
  return (
    <section className="card stack">
      <div className="row">
        <h2 className="inline">
          <Utensils className="accent" />
          {t("Nutrition", "التغذية")}
        </h2>
        {page === "today" ? (
          <button
            className="icon"
            aria-label={t("View nutrition", "عرض التغذية")}
            onClick={() => go("nutrition")}
          >
            <ArrowUpRight />
          </button>
        ) : (
          <small>
            {day.meals.length} {t("meals", "وجبات")}
          </small>
        )}
      </div>
      <div className="food-stats">
        {(["kcal", "protein"] as const).map((k) => {
          const amount = day.meals.reduce((sum, m) => sum + m[k], 0);
          const goal =
            k === "kcal"
              ? idx === 6
                ? settings.rest
                : settings.energy
              : settings.protein;
          return (
            <div key={k}>
              <small>
                {k === "kcal"
                  ? t("Calories", "السعرات")
                  : t("Protein", "البروتين")}
              </small>
              <div className="mt-1">
                <strong>{Math.round(amount * 10) / 10}</strong>
                <span className="muted text-sm">
                  {goal ? " / " + goal : ""}{" "}
                  {k === "kcal" ? t("kcal", "سعرة") : t("g", "غ")}
                </span>
              </div>
              {goal > 0 && (
                <div className="track mt-3">
                  <div
                    style={{
                      width: Math.min(100, (100 * amount) / goal) + "%",
                    }}
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>
      <button className="btn" disabled={locked} onClick={() => pop("meal")}>
        <Plus />
        {t("Log meal", "تسجيل وجبة")}
      </button>
      {page === "nutrition" && (
        <>
          {day.meals.map((m, i) => (
            <div key={i} className="row">
              <div className="break-all">
                {m.idea !== undefined ? t(...ideas[m.idea].name) : m.name}
                <small className="block">
                  {m.kcal} {t("kcal", "سعرة")} · {m.protein}{" "}
                  {t("g protein", "غ بروتين")}
                </small>
              </div>
              <button
                className="icon"
                aria-label={t("Remove meal", "حذف الوجبة")}
                onClick={() =>
                  edit({ meals: day.meals.filter((_, j) => j !== i) })
                }
              >
                <Trash2 />
              </button>
            </div>
          ))}
          <p>
            {t(
              "Eat regularly and fuel your training and growth. Numbers are optional. Ask a dietitian about individual needs.",
              "تناول وجبات منتظمة لدعم النمو والتدريب. الأرقام اختيارية. استشر اختصاصي تغذية لمعرفة احتياجاتك.",
            )}
          </p>
        </>
      )}
    </section>
  );
}
export function FuelPopup({ water }: { water: boolean }) {
  const { day, edit, pop, t, toast } = useApp();
  const [meal, set] = useState({
    name: "",
    kcal: "",
    protein: "",
    idea: undefined as number | undefined,
  });
  const [amount, change] = useState("350");
  return (
    <Modal
      title={water ? t("Add water", "إضافة ماء") : t("Log meal", "تسجيل وجبة")}
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          if (water) edit({ water: [...day.water, +amount] });
          else {
            if (!meal.name.trim()) return;
            edit({
              meals: [
                ...day.meals,
                {
                  ...meal,
                  name: meal.name.trim(),
                  kcal: +meal.kcal,
                  protein: +meal.protein,
                },
              ],
            });
          }
          pop(null);
          toast(t("Saved", "تم الحفظ"));
        }}
      >
        {water ? (
          <label>
            {t("Amount (ml)", "الكمية بالمل")}
            <input
              autoFocus
              required
              type="number"
              min="1"
              max="5000"
              value={amount}
              onChange={(e) => change(e.target.value)}
            />
          </label>
        ) : (
          <>
            <div className="flex flex-wrap gap-2">
              {ideas.map((m, i) => (
                <button
                  type="button"
                  className="btn"
                  key={i}
                  onClick={() =>
                    set({
                      idea: i,
                      name: t(...m.name),
                      kcal: String(m.kcal),
                      protein: String(m.protein),
                    })
                  }
                >
                  {t(...m.name)}
                </button>
              ))}
            </div>
            <small>
              {t(
                "Estimates vary by portion. Adjust as needed.",
                "القيم تقديرية وتعتمد على الكمية. عدّلها حسب الحاجة.",
              )}
            </small>
            <label>
              {t("Meal name", "اسم الوجبة")}
              <input
                required
                maxLength={120}
                pattern=".*\S.*"
                value={meal.name}
                onChange={(e) =>
                  set({ ...meal, name: e.target.value, idea: undefined })
                }
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              {(["kcal", "protein"] as const).map((k) => (
                <label key={k}>
                  {k === "kcal"
                    ? t("Energy (kcal)", "الطاقة (سعرة)")
                    : t("Protein (g)", "البروتين (غ)")}
                  <input
                    type="number"
                    min="0"
                    max="10000"
                    step=".1"
                    value={meal[k]}
                    onChange={(e) => set({ ...meal, [k]: e.target.value })}
                  />
                </label>
              ))}
            </div>
          </>
        )}
        <button className="btn primary">{t("Save", "حفظ")}</button>
      </form>
    </Modal>
  );
}
