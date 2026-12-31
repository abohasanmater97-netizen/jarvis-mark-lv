"""Session lifecycle. Never record arguments, user speech, paths or credentials."""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAUSE = ROOT / "config" / "privacy.pause"
LOG = ROOT / "logs" / "runtime.jsonl"


def event(name, **numbers):
    try:
        LOG.parent.mkdir(exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 256 * 1024:
            LOG.replace(LOG.with_suffix(".previous"))
        data = {"time": int(time.time()), "event": name, **numbers}
        with LOG.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(data) + "\n")
    except OSError:
        pass


def fault(origin, exc, trace):
    """Record numeric locations from known modules only. Never stringify an exception."""
    modules = ("main", "ui", "core.console_hud", "core.orbit_hud", "core.stage",
               "core.screen_watch", "core.live_voice", "dashboard.server", "dashboard.ambient")
    kinds = (TypeError, ValueError, AttributeError, RuntimeError, OSError, IndexError, KeyError)
    module = line = 0
    while trace:
        name = trace.tb_frame.f_globals.get("__name__")
        if name == "__main__" and Path(trace.tb_frame.f_code.co_filename).name == "main.py":
            name = "main"
        if name in modules:
            module, line = modules.index(name) + 1, trace.tb_lineno
        trace = trace.tb_next
    kind = next((i for i, cls in enumerate(kinds, 1) if isinstance(exc, cls)), 0)
    event(origin, module=module, line=line, kind=kind)


def install_callback_guard(restart):
    """Let Qt return from an isolated Python slot failure. Escalate repeat faults."""
    previous = sys.excepthook
    recent = []

    def handle(cls, exc, trace):
        if not isinstance(exc, Exception):
            previous(cls, exc, trace)
            return
        now = time.monotonic()
        recent[:] = [t for t in recent if t > now - 30]
        if len(recent) < 3:
            fault("callback_error", exc, trace)
            recent.append(now)
            if len(recent) == 3:
                restart.set()
        if sys.stderr is not None:
            previous(cls, exc, trace)

    sys.excepthook = handle


def recovery_status():
    cutoff = time.time() - 86400
    retry = callbacks = 0
    try:
        for row in LOG.read_text(encoding="utf-8").splitlines():
            try:
                sample = json.loads(row)
                if sample["time"] < cutoff:
                    continue
                retry += sample["event"] == "retry"
                callbacks += sample["event"] == "callback_error"
            except (ValueError, TypeError, KeyError):
                continue
    except (OSError, UnicodeError):
        return "Runtime · recovery history unavailable"
    return f"Runtime · last 24 hours · restart attempts {retry} · callback errors {callbacks}"


def hold():
    PAUSE.parent.mkdir(exist_ok=True)
    PAUSE.touch()
    event("privacy_hold")


def allow_start():
    if not PAUSE.exists():
        return True
    if sys.platform != "win32":
        return False
    import ctypes

    # Before Qt, the microphone, camera, jobs and the remote server start.
    accepted = ctypes.windll.user32.MessageBoxW(
        None,
        "Privacy stop is active. Resume JARVIS and its connected services?",
        "JARVIS • Privacy",
        0x104,  # Yes / No with No selected
    )
    if accepted != 6:
        return False
    PAUSE.unlink(missing_ok=True)
    event("resume")
    return True


def supervise(run, *, clock=time.monotonic, sleep=time.sleep):
    """Long healthy runs reset the crash budget. Never spin on a broken install."""
    failures = 0
    while True:
        start = clock()
        event("start", attempt=failures + 1)
        try:
            result = run()
        except OSError as exc:
            result = exc.errno or 1
        duration = clock() - start
        if result == 0 or PAUSE.exists():
            event("stop", seconds=int(duration))
            return 0
        failures = 1 if duration >= 300 else failures + 1
        if failures >= 6:
            event("crash_limit", code=int(result))
            return int(result)
        delay = min(60, 3 * 2 ** (failures - 1))
        event("retry", code=int(result), delay=delay)
        sleep(delay)
        if PAUSE.exists():
            return 0
