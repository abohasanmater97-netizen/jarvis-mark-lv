"""Windows radio controls inspired by ULTRON's advanced_windows._set_winrt_radio.

Use Python WinRT directly so status and changes need no PowerShell window.
"""
import asyncio
import re
import sys

from core import confirm
from core.winrt_actions import run_winrt

LABEL = {"wifi": "Wi-Fi", "bluetooth": "Bluetooth"}


def radio_command(text):
    value = re.sub(r"wi[\s‑-]?fi|(?:ال)?واي\s*فاي", "wifi", text.casefold())
    value = re.sub(r"(?:ال)?بلوتوث", "bluetooth", value)
    if value in {"radio status", "wireless status", "wifi and bluetooth status", "حالة الاتصالات"}:
        return "/radio"
    match = re.fullmatch(r"(?:(?:what is|what's|show|check) (?:my |the )?|حالة )?(wifi|bluetooth)(?: status)?", value)
    if match:
        return "/radio " + match[1]
    match = re.fullmatch(r"(?:(?:turn|switch) )?(on|off|enable|disable|شغل|شغّل|طفي|اطفي|أطفئ) (?:my )?(wifi|bluetooth)", value)
    if match:
        state = "on" if match[1] in ("on", "enable", "شغل", "شغّل") else "off"
        return f"/radio {match[2]} {state}"
    match = re.fullmatch(r"(?:(?:turn|switch) (?:my )?)?(wifi|bluetooth) (on|off)", value)
    if match:
        return f"/radio {match[1]} {match[2]}"
    match = re.fullmatch(r"is (?:my )?(wifi|bluetooth) (?:on|off)", value)
    if match:
        return "/radio " + match[1]
    return None


async def _apply(radios, kind, state, api):
    selected = [r for r in radios if r.kind == getattr(api.RadioKind, "WI_FI" if kind == "wifi" else "BLUETOOTH")]
    label = LABEL[kind]
    if not selected:
        return f"{label} radio not found."
    if state == "status":
        return f"{label}: " + ", ".join(r.state.name.lower() for r in selected) + "."
    if state == "toggle":
        if len({r.state for r in selected}) != 1 or selected[0].state.name not in ("ON", "OFF"):
            return f"Cannot determine a single {label} state. Choose on or off."
        state = "off" if selected[0].state.name == "ON" else "on"
    target = getattr(api.RadioState, state.upper())
    if all(r.state == target for r in selected):
        return f"{label} is already {state}."
    if await api.Radio.request_access_async() != api.RadioAccessStatus.ALLOWED:
        return f"Windows denied access to {label}."
    for device in selected:
        if device.state != target:
            if await device.set_state_async(target) != api.RadioAccessStatus.ALLOWED:
                return f"Windows refused a {label} change. Check /radio."
    for _ in range(15):
        if all(r.state == target for r in selected):
            return f"{label} is {state}."
        await asyncio.sleep(0.1)
    return f"Windows has not confirmed {label} is {state}. Check /radio."


async def _run(kind, state):
    from winrt.windows.devices import radios as api

    radios = list(await api.Radio.get_radios_async())
    if kind == "all":
        return " ".join([await _apply(radios, key, "status", api) for key in LABEL])
    return await _apply(radios, kind, state, api)


def _execute(kind, state):
    try:
        return run_winrt(_run, kind, state)
    except ImportError:
        return "Install the Windows radio dependency in requirements-personal.txt."
    except (OSError, RuntimeError):
        return "Windows could not verify the radio state. Check Windows Settings."


def windows_radio(parameters, player=None):
    kind = str(parameters.get("kind", "all")).casefold().replace("-", "")
    state = str(parameters.get("state", "status")).casefold()
    if sys.platform != "win32":
        return "Radio controls require Windows."
    if kind not in (*LABEL, "all") or state not in ("status", "on", "off", "toggle") or (kind == "all" and state != "status"):
        return "Try /radio, /radio wifi on or /radio bluetooth off."
    if state == "status":
        return _execute(kind, state)
    if confirm.pending_title():
        return "Answer the existing confirmation first."
    label = LABEL[kind]
    title = f"Toggle {label}" if state == "toggle" else f"Turn {label} {state}"
    return confirm.request(key=f"{kind}_{state}", title=title,
                           detail="Changing this connection can interrupt network access or connected devices.",
                           run=lambda: _execute(kind, state))


TOOL = {
    "name": "windows_radio",
    "description": "Check Windows Wi-Fi and Bluetooth status or explicitly turn one on/off. Changes require HUD confirmation.",
    "parameters": {"type": "OBJECT", "properties": {
        "kind": {"type": "STRING", "enum": ["wifi", "bluetooth", "all"]},
        "state": {"type": "STRING", "enum": ["status", "on", "off"]},
    }, "required": ["kind", "state"]},
    "handler": windows_radio,
}
