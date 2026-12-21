"""JARVIS upgrade commands. Only the local HUD can approve execution and publication."""
import re
import threading

from core import confirm
from core import self_upgrade as engine
from core.upgrade_writer import UpgradeError

_lock = threading.Lock()
_progress = ""
_last_error = ""
_HELP = "Try /upgrade <specific improvement>, /upgrade status, review, publish, retry or install."


def upgrade_command(text):
    words = text.casefold()
    for operation, phrases in {
        "status": ("upgrade status", "check upgrade status", "حالة التحديث"),
        "review": ("review the upgrade", "show the upgrade", "اعرض التحديث"),
        "publish": ("publish the upgrade", "test and publish the upgrade", "انشر التحديث"),
        "install": ("install the upgrade", "ثبت التحديث"),
        "retry": ("retry the upgrade", "أعد محاولة التحديث"),
    }.items():
        if words in phrases:
            return "/upgrade " + operation
    match = re.fullmatch(r"(?:upgrade yourself|improve your code|upgrade jarvis|طور نفسك|طوّر نفسك)"
                         r"(?:[:,، ]+(?:(?:to|by) )?(.+))?", text, re.I)
    if match:
        return "/upgrade " + (match[1] or "status")
    return None


def command_args(value):
    if not value or value.casefold() in ("status", "review", "publish", "install", "retry"):
        return {"action": value.casefold() or "status"}
    return {"action": "prepare", "goal": value}


def _status(data):
    if _progress:
        return _progress
    if not data:
        return " ".join(filter(None, [_last_error, _HELP]))
    phase = data["phase"]
    instructions = {
        "review": "Read /upgrade review. Use /upgrade publish to test and publish a draft.",
        "failed": "Use /upgrade retry for a revised patch.",
        "branch": "The branch was pushed. Check GitHub for a draft.",
        "published": "Review on GitHub before /upgrade install.",
        "installed": "Restart JARVIS to load the new code.",
        "sync required": "GitHub main changed. Check the local checkout before syncing.",
    }
    return " ".join(filter(None, [f"Upgrade {data['sha'][:10]}: {phase}.", _last_error or data.get("error"),
                                  data.get("url"), instructions.get(phase)]))


def _start(action, data, player, goal=""):
    global _progress
    if not _lock.acquire(blocking=False):
        return "An upgrade is already running. Use /upgrade status."

    def notify(message):
        global _progress
        _progress = message
        if player:
            player.write_log("UPGRADE: " + message)

    def worker():
        global _progress, _last_error
        _last_error = ""
        try:
            if action == "prepare":
                draft = engine.prepare(goal, notify, feedback=data.get("error", ""))
                patch = engine.review(draft)
                if player:
                    player.show_content("UPGRADE • REVIEW BEFORE RUNNING", patch)
                notify("Patch ready. Review it, then use /upgrade publish to run tests and publish a draft.")
            else:
                if engine.current().get("sha") != data["sha"]:
                    raise UpgradeError("The reviewed patch changed. Review the new patch first.")
                if action == "publish":
                    try:
                        engine.verify(data, notify)
                    except UpgradeError as exc:
                        data.update(phase="failed", error=str(exc))
                        engine.save(data)
                        raise
                    engine.publish(data, notify)
                    notify(f"{data['count']} tests passed. Draft published: {data['url']}")
                else:
                    engine.install(data)
                    notify("Installed and verified on GitHub. Restart JARVIS to load the changes.")
        except Exception as exc:
            message = str(exc) if isinstance(exc, UpgradeError) else f"{type(exc).__name__}. Check /upgrade status."
            _last_error = "Stopped. " + message
            notify(_last_error)
        finally:
            _progress = ""
            _lock.release()

    _progress = "Preparing the upgrade operation."
    threading.Thread(target=worker, name="jarvis-upgrade", daemon=True).start()
    return "Started in the background. Check /upgrade status."


def self_upgrade(parameters, player=None):
    action = parameters.get("action", "status")
    try:
        data = engine.current()
        if action == "status" or _lock.locked():
            return _status(data)
        if action in ("prepare", "retry"):
            if action == "retry" and data.get("phase") != "failed":
                return "There is no failed test to retry."
            goal = data["goal"] if action == "retry" else str(parameters.get("goal") or "").strip()
            engine.writer.validate_goal(goal)
            return _start("prepare", data if action == "retry" else {}, player, goal)
        if not data or action not in ("review", "publish", "install"):
            return _HELP
        if not player:
            return "Open the desktop dashboard to review an upgrade."
        if action == "publish" and data["phase"] != "review":
            return _status(data)
        if action == "install" and data["phase"] != "published":
            return "Only a tested and published upgrade can be installed."
        patch = engine.review(data)
        player.show_content("UPGRADE • " + data["sha"][:12], patch)
        if action == "review":
            return "The full proposed diff is on the laptop. " + _status(data)
        if confirm.pending_title():
            return "Answer the existing confirmation first."
        install = action == "install"
        return confirm.request(
            key="upgrade_" + action,
            title=("Install and push to main " if install else "Run tests and publish a public draft ") + data["sha"][:10],
            detail=("Updates your local JARVIS and public GitHub main. Restart afterwards." if install else
                    "Review the diff first. This runs generated Python on your PC and publishes it if all checks pass."),
            run=lambda: _start(action, data, player))
    except UpgradeError as exc:
        return str(exc)


TOOL = {
    "name": "self_upgrade",
    "description": "Only on explicit request to improve JARVIS's own Python code. Prepare a Codex patch, "
                   "review it, test and publish a draft PR, or install an approved published revision. "
                   "Never request publish or install without the user's specific instruction. Read status for progress.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["prepare", "status", "retry", "review", "publish", "install"]},
        "goal": {"type": "STRING", "description": "Specific improvement, no personal data or credentials."},
    }, "required": ["action"]},
    "handler": self_upgrade,
}
