// A new worker claims the tab only after it has cached an entire release.
// Reload an idle overview. Editors and active sessions keep their current UI
// until the user returns to the overview or launches the app again.
export function watchUpdates() {
  if (!("serviceWorker" in navigator)) return;
  const workers = navigator.serviceWorker;
  let controlled = !!workers.controller;
  let pending = false,
    reloading = false,
    lastInput = 0,
    lastCheck = 0;
  const touched = () => {
    lastInput = Date.now();
  };
  for (const event of ["pointerdown", "keydown", "input", "scroll"])
    window.addEventListener(event, touched, { capture: true, passive: true });
  function apply() {
    if (
      !pending ||
      reloading ||
      document.visibilityState !== "visible" ||
      Date.now() - lastInput < 5000
    )
      return;
    if (
      !document.querySelector('[data-update-safe="true"]') ||
      document.querySelector("dialog[open],.sync-label.syncing,.access") ||
      document.activeElement?.matches("input,select,textarea,[contenteditable]")
    )
      return;
    reloading = true;
    location.reload();
  }
  workers.addEventListener("controllerchange", () => {
    if (controlled && workers.controller) {
      pending = true;
      document.documentElement.dataset.update = "ready";
      window.setInterval(apply, 2000);
    }
    controlled = !!workers.controller;
  });
  workers
    .register("./sw.js", { updateViaCache: "none" })
    .then((registration) => {
      async function check() {
        if (
          !navigator.onLine ||
          document.visibilityState !== "visible" ||
          Date.now() - lastCheck < 15000
        )
          return;
        lastCheck = Date.now();
        try {
          await registration.update();
        } catch {
          lastCheck = 0;
        }
      }
      window.addEventListener("online", check);
      window.addEventListener("focus", check);
      document.addEventListener("visibilitychange", check);
      window.setInterval(check, 5 * 60000);
      if (registration.active) void check();
    })
    .catch(() => {
      document.documentElement.dataset.offline = "unavailable";
    });
}
