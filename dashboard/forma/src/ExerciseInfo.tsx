import { useState, useEffect } from "react";
import { Images, ChevronRight, Dumbbell } from "lucide-react";
import { Modal, useApp } from "./context";
import { guides, credits } from "./guides";
import type { Pair } from "./plan";
import { skills, type Skill } from "./skills";

type Choice = { name: Pair; kit: Pair };
type Props = {
  choices: Choice[];
  selected?: number;
  onSwap?: (index: number) => void;
  skill?: Skill;
  level?: number;
};

export function ExerciseInfo(props: Props) {
  const { t } = useApp();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        className="guide-open"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <Images size={16} />
        {t("More information", "معلومات أكثر")}
      </button>
      {open && <GuideDialog {...props} close={() => setOpen(false)} />}
    </>
  );
}

function GuideDialog({
  choices,
  selected = 0,
  onSwap,
  skill,
  level = 0,
  close,
}: Props & { close: () => void }) {
  const { t, settings } = useApp();
  const [photos, setPhotos] = useState<Record<string, string>>({});
  const [preview, select] = useState(selected);
  const [failed, fail] = useState(false);
  useEffect(() => {
    import("./guidePhotos")
      .then((m) => setPhotos(m.photos))
      .catch(() => fail(true));
  }, []);
  const current = choices[preview] ?? choices[0];
  const guide = guides[current.name[0]];
  const starter =
    skill && level === 0
      ? (
          {
            lsit: "skillsheet7",
            handstand: "skillsheet8",
            ninety: "skillsheet6",
          } as Partial<Record<Skill, string>>
        )[skill]
      : undefined;
  const key = starter ?? guide.photo;
  const kit = guide.kit ?? current.kit;
  const credit = credits[key];
  const alt = t(...current.name);
  return (
    <Modal title={alt} close={close}>
      <div className="guide-body">
        <figure>
          {photos[key] && !failed ? (
            <img
              className="guide-photo"
              src={photos[key]}
              alt={alt + " · " + t(...kit)}
              onError={() => fail(true)}
            />
          ) : (
            <small>
              {failed
                ? t(
                    "Image unavailable. Follow the steps below.",
                    "الصورة غير متاحة. اتبع الخطوات أدناه.",
                  )
                : t("Loading image…", "جارٍ تحميل الصورة…")}
            </small>
          )}
          <figcaption>
            {skill && !starter
              ? t("Target position · ", "الشكل النهائي · ")
              : null}
            {credit ? (
              <>
                <a href={credit[1]} target="_blank" rel="noreferrer">
                  {credit[0]}
                </a>{" "}
                ·{" "}
                <a
                  href="https://creativecommons.org/licenses/by-sa/4.0/"
                  target="_blank"
                  rel="noreferrer"
                >
                  CC BY-SA 4.0
                </a>{" "}
                · {t("Adapted", "بتصرّف")}
              </>
            ) : (
              t(
                "AI reference · Equipment may vary",
                "صورة توضيحية بالذكاء الاصطناعي · قد تختلف الأجهزة",
              )
            )}
          </figcaption>
        </figure>
        <div className="guide-kit">
          <Dumbbell size={19} className="accent" />
          <div>
            <small>{t("Equipment", "المعدات")}</small>
            <strong>{t(...kit)}</strong>
            {settings.ar && <small dir="ltr">{kit[0]}</small>}
          </div>
        </div>
        {skill && (
          <small>
            {t("Your level", "مستواك")} · {t(...skills[skill].steps[level])}
          </small>
        )}
        <h3>
          {skill
            ? t("How to start", "كيف تبدأ")
            : t("How to do it", "طريقة الأداء")}
        </h3>
        <ol>
          <li>{t(...guide.setup)}</li>
          <li>{t(...guide.movement)}</li>
        </ol>
        {(choices.length > 1 || skill) && (
          <small>
            {t(
              "Ask a coach to check your setup. Stop if it hurts.",
              "اطلب من المدرب مراجعة وضعيتك وتوقف عند الشعور بألم.",
            )}
          </small>
        )}
        {preview !== selected && onSwap && (
          <button
            className="btn primary w-full"
            onClick={() => {
              onSwap(preview);
              close();
            }}
          >
            {t("Use this exercise", "استخدم هذا التمرين")}
          </button>
        )}
        {choices.length > 1 && (
          <div className="guide-alts">
            <h3>{t("Equipment unavailable?", "الجهاز غير متوفر؟")}</h3>
            <small>
              {t(
                "Preview another option without changing your log.",
                "عاين بديلًا دون تغيير سجلك.",
              )}
            </small>
            {choices.map((item, i) => {
              const g = guides[item.name[0]];
              return i === preview ? null : (
                <button
                  key={i}
                  onClick={(e) => {
                    const dialog = e.currentTarget.closest("dialog");
                    select(i);
                    fail(false);
                    dialog?.scrollTo(0, 0);
                    dialog
                      ?.querySelector("button")
                      ?.focus({ preventScroll: true });
                  }}
                >
                  {photos[g.photo] && <img alt="" src={photos[g.photo]} />}
                  <span>
                    {t(...item.name)}
                    {i === selected && (
                      <small className="accent">
                        {" "}
                        · {t("Current", "الحالي")}
                      </small>
                    )}
                    <small className="block">{t(...(g.kit ?? item.kit))}</small>
                  </span>
                  <ChevronRight size={16} />
                </button>
              );
            })}
          </div>
        )}
      </div>
    </Modal>
  );
}
