import {
  createContext,
  useContext,
  useEffect,
  useRef,
  type ReactNode,
} from "react";
import { X } from "lucide-react";
import type { State, Day, Config, Entry } from "./storage";
import type { Translate } from "./plan";
export type Page =
  "today" | "schedule" | "training" | "nutrition" | "progress" | "settings";
export type Popup =
  "meal" | "water" | "alerts" | "entry" | "dates" | "study1" | "study2" | null;
export const Context = createContext<{
  scope: string;
  status: import("./cloud").Status;
  retry: () => void;
  recoverChecks: (source: State) => boolean;
  logEntry: (date: string, item?: Entry) => Promise<void>;
  t: Translate;
  today: string;
  date: string;
  select: (date: string) => void;
  page: Page;
  go: (page: Page) => void;
  openSetup: () => void;
  state: State;
  settings: Config;
  configure: (patch: Partial<Config>) => void;
  day: Day;
  edit: (patch: Partial<Day>) => void;
  holiday: boolean;
  idx: number;
  fmt: (d: string, options?: Intl.DateTimeFormatOptions) => string;
  pop: (popup: Popup) => void;
  toast: (message: string) => void;
  entries: Entry[];
  refresh: () => Promise<void>;
  due: boolean;
  locked: boolean;
  start: () => void;
}>(null!);
export const useApp = () => useContext(Context);
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close?: () => void;
}) {
  const { t, pop } = useApp();
  const ref = useRef<HTMLDialogElement>(null);
  const hide = () => (close ? close() : pop(null));
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={hide}
      onClick={(e) => {
        if (e.target === ref.current) hide();
      }}
    >
      <div className="stack p-6">
        <div className="row">
          <h2>{title}</h2>
          <button
            className="icon"
            aria-label={t("Close", "إغلاق")}
            onClick={hide}
          >
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function FileButton({
  label,
  read,
  accept,
}: {
  label: ReactNode;
  read: (file: File) => void;
  accept: string;
}) {
  return (
    <label className="btn file">
      {label}
      <input
        type="file"
        accept={accept}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) read(f);
          e.target.value = "";
        }}
      />
    </label>
  );
}
