import { createClient } from "@supabase/supabase-js";
import { blank, merge, tables, type Row, type Table } from "./replica";
import { prepareLink, wantsLink, forgetLink } from "./link";
import type { State } from "./storage";

export function validProject(url: string, key: string) {
  if (
    !/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(url) &&
    !/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(url)
  )
    return false;
  if (key.startsWith("sb_publishable_"))
    return key.length > 22 && !key.includes("replace_me");
  try {
    return (
      JSON.parse(atob(key.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")))
        .role === "anon"
    );
  } catch {
    return false;
  }
}
function project() {
  const v = import.meta.env;
  const url = v.VITE_SUPABASE_URL?.trim().replace(/\/$/, "") || "";
  const key = v.VITE_SUPABASE_PUBLISHABLE_KEY || v.VITE_SUPABASE_ANON_KEY || "";
  if (validProject(url, key)) return { url, key };
  try {
    const value = JSON.parse(localStorage.getItem("forma.project") || "null");
    if (value && validProject(value.url, value.key))
      return value as { url: string; key: string };
  } catch {}
}
const config = project();
export const authKey = "forma.auth." + (config ? new URL(config.url).host : "");
export const client = config
  ? createClient(config.url, config.key, {
      auth: {
        storageKey: authKey,
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
      global: {
        fetch: (input, init) =>
          fetch(input, {
            ...init,
            signal: init?.signal
              ? AbortSignal.any([init.signal, AbortSignal.timeout(18000)])
              : AbortSignal.timeout(18000),
          }),
      },
    })
  : null;
export type Status = "offline" | "syncing" | "synced" | "error";

export function connect(
  uid: string,
  get: () => State,
  apply: (s: State) => void,
  status: (status: Status) => void,
  scope: string,
  email: string | undefined,
  refresh: () => Promise<void>,
) {
  const db = client!;
  let closed = false,
    running = false,
    again = false,
    timer = 0;
  // Cache acknowledged server rows. Refresh on reconnect, focus or a missed update.
  const remote = blank();
  const dirty = new Set<Table>(tables);
  let subscribed = false;
  function remember(table: Table, rows: Row[]) {
    const byDate = new Map(remote[table].map((r) => [r.date, r]));
    for (const row of rows) {
      const prior = byDate.get(row.date);
      if (!prior || Date.parse(prior.updated_at) < Date.parse(row.updated_at))
        byDate.set(row.date, row);
    }
    remote[table] = Array.from(byDate.values());
  }
  const abort = new AbortController();
  function schedule(ms = 400) {
    if (closed) return;
    clearTimeout(timer);
    if (!navigator.onLine) {
      status("offline");
      return;
    }
    status("syncing");
    timer = window.setTimeout(run, ms);
  }
  async function run() {
    if (closed || !navigator.onLine) return;
    if (running) {
      again = true;
      return;
    }
    running = true;
    try {
      const pull = [...dirty];
      dirty.clear();
      await Promise.all(
        pull.map(async (table) => {
          const rows: Row[] = [];
          for (let n = 0; ; n += 500) {
            const { data, error } = await db
              .from(table)
              .select("*")
              .eq("user_id", uid)
              .order(table === "user_profiles" ? "user_id" : "date")
              .range(n, n + 499)
              .abortSignal(abort.signal);
            if (error) throw error;
            if (closed) return;
            rows.push(...(data as Row[]));
            if (data.length < 500) break;
          }
          remember(table, rows);
        }),
      );
      if (closed) return;
      // Pull first. A new device must never replace a real profile with defaults.
      if (wantsLink(authKey, email)) {
        const { data, error } = await db.auth.getUser();
        if (
          error ||
          !data.user ||
          data.user.id !== uid ||
          !wantsLink(authKey, data.user.email)
        )
          throw Error("Account verification failed");
        const link = await prepareLink(scope);
        if (closed) return;
        const { state: account } = merge(get(), remote, uid);
        apply(link(account));
        forgetLink(authKey);
        await refresh();
        if (closed) return;
      }
      const local = get();
      const { state, pending } = merge(local, remote, uid);
      if (JSON.stringify(local) !== JSON.stringify(state)) apply(state);
      for (const table of tables) {
        for (let i = 0; i < pending[table].length; i += 100) {
          if (closed) return;
          const batch = pending[table].slice(i, i + 100);
          const { error, data } = await db
            .from(table)
            .upsert(batch, {
              onConflict:
                table === "user_profiles" ? "user_id" : "user_id,date",
            })
            .select("updated_at")
            .abortSignal(abort.signal);
          if (error) throw error;
          if (data.length !== batch.length) {
            dirty.add(table);
            again = true;
          } else remember(table, batch);
        }
      }
      if (!closed && !again && (get() === state || get() === local))
        status(navigator.onLine ? "synced" : "offline");
    } catch {
      tables.forEach((t) => dirty.add(t));
      if (!closed) status(navigator.onLine ? "error" : "offline");
    } finally {
      running = false;
      if (again) {
        again = false;
        schedule(200);
      }
    }
  }
  const wake = () => {
    if (document.visibilityState !== "hidden") {
      tables.forEach((t) => dirty.add(t));
      schedule(50);
    }
  };
  const offline = () => status("offline");
  const channel = db.channel("forma-" + uid);
  for (const table of tables)
    channel.on(
      "postgres_changes",
      { event: "*", schema: "public", table, filter: "user_id=eq." + uid },
      (payload) => {
        const row = payload.new as Row;
        if (row.user_id !== uid || !row.updated_at) return;
        if (
          remote[table].some(
            (r) =>
              r.date === row.date &&
              Date.parse(r.updated_at) >= Date.parse(row.updated_at),
          )
        )
          return;
        // Re-fetch changed tables rather than assuming a complete Realtime payload.
        dirty.add(table);
        schedule(180);
      },
    );
  channel.subscribe((s) => {
    subscribed = s === "SUBSCRIBED";
    if (subscribed) wake();
  });
  window.addEventListener("focus", wake);
  window.addEventListener("online", wake);
  window.addEventListener("offline", offline);
  document.addEventListener("visibilitychange", wake);
  let checks = 0;
  const fallback = setInterval(() => {
    if (!subscribed || dirty.size || ++checks >= 2) {
      checks = 0;
      wake();
    }
  }, 60000);
  schedule(0);
  return {
    change: () => schedule(),
    refresh: wake,
    close: () => {
      closed = true;
      abort.abort();
      clearTimeout(timer);
      clearInterval(fallback);
      window.removeEventListener("focus", wake);
      window.removeEventListener("online", wake);
      window.removeEventListener("offline", offline);
      document.removeEventListener("visibilitychange", wake);
      void db.removeChannel(channel);
    },
  };
}
