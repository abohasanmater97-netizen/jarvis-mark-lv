#computer_control.py
import asyncio
import io
import json
import platform
import re
import string
import subprocess
import sys

if platform.system() == "Windows":
    _WIN_HIDE: dict = {"creationflags": subprocess.CREATE_NO_WINDOW}
else:
    _WIN_HIDE: dict = {}
import time
import random
from pathlib import Path

from core import desktop_input
from core.desktop_screen import desktop_displays, desktop_unlocked, foreground_window, signal_screen_capture

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE    = 0.05
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False

try:
    import pyperclip
    _PYPERCLIP = True
except ImportError:
    _PYPERCLIP = False

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


_BASE         = _base_dir()
_CONFIG_PATH  = _BASE / "config" / "api_keys.json"
_MEMORY_PATH  = _BASE / "memory" / "long_term.json"

def _load_config() -> dict:
    try:
        return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _platform_os() -> str:
    return {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(
        platform.system(), "linux"
    )

def _get_os() -> str:
    return _load_config().get("os_system", _platform_os()).lower()


def _get_api_key() -> str:
    from memory.config_manager import get_gemini_key
    return get_gemini_key() or ""

_SAFE_SCREENSHOT_ROOTS = (
    Path.home(),
)

def _safe_screenshot_path(requested: str | None) -> Path:
    fallback = Path.home() / "Desktop" / "jarvis_screenshot.png"
    if not requested:
        return fallback
    try:
        p = Path(requested).expanduser().resolve()
        for root in _SAFE_SCREENSHOT_ROOTS:
            if p.is_relative_to(root.resolve()):
                p.parent.mkdir(parents=True, exist_ok=True)
                return p
    except Exception:
        pass
    return fallback

def _require_pyautogui():
    if not _PYAUTOGUI:
        raise RuntimeError("PyAutoGUI not installed. Run: pip install pyautogui")

_FIRST_NAMES = [
    "Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Drew", "Quinn",
    "Avery", "Blake", "Cameron", "Dakota", "Emerson", "Finley", "Harper",
]
_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Wilson", "Moore", "Taylor", "Anderson", "Thomas", "Jackson",
]
_DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "proton.me", "mail.com"]


def _random_data(data_type: str) -> str:
    dt = data_type.lower().strip()

    if dt == "first_name":
        return random.choice(_FIRST_NAMES)

    if dt == "last_name":
        return random.choice(_LAST_NAMES)

    if dt == "name":
        return f"{random.choice(_FIRST_NAMES)} {random.choice(_LAST_NAMES)}"

    if dt == "email":
        first = random.choice(_FIRST_NAMES).lower()
        last  = random.choice(_LAST_NAMES).lower()
        num   = random.randint(10, 999)
        return f"{first}.{last}{num}@{random.choice(_DOMAINS)}"

    if dt == "username":
        return f"{random.choice(_FIRST_NAMES).lower()}{random.randint(100, 9999)}"

    if dt == "password":
        chars = string.ascii_letters + string.digits + "!@#$%"
        raw   = (
            random.choice(string.ascii_uppercase)
            + random.choice(string.digits)
            + random.choice("!@#$%")
            + "".join(random.choices(chars, k=9))
        )
        return "".join(random.sample(raw, len(raw)))

    if dt == "phone":
        return f"+1{random.randint(200,999)}{random.randint(1_000_000, 9_999_999)}"

    if dt == "birthday":
        y = random.randint(1980, 2000)
        m = random.randint(1, 12)
        d = random.randint(1, 28)
        return f"{m:02d}/{d:02d}/{y}"

    if dt == "address":
        num    = random.randint(100, 9999)
        street = random.choice(["Main St", "Oak Ave", "Park Blvd", "Elm St", "Cedar Ln"])
        return f"{num} {street}"

    if dt == "zip_code":
        return str(random.randint(10000, 99999))

    if dt == "city":
        return random.choice(["New York", "Los Angeles", "Chicago", "Houston", "Phoenix"])

    return f"random_{data_type}_{random.randint(1000, 9999)}"

def _user_profile() -> dict:
    """Read identity fields from long-term memory."""
    try:
        if _MEMORY_PATH.exists():
            data     = json.loads(_MEMORY_PATH.read_text(encoding="utf-8"))
            identity = data.get("identity", {})
            return {k: v.get("value", "") for k, v in identity.items()}
    except Exception:
        pass
    return {}

def _type(text: str, interval: float = 0.03) -> str:
    _require_pyautogui()
    if _PYPERCLIP and ("\n" in text or "\r" in text):
        return _clipboard_paste(text)
    if not text.isascii():
        if not _PYPERCLIP:
            return "Unicode typing requires the clipboard integration."
        return _clipboard_paste(text)
    time.sleep(0.3)
    pyautogui.typewrite(text, interval=interval)
    return f"Typed: {text[:60]}{'…' if len(text) > 60 else ''}"


def _smart_type(text: str, clear_first: bool = True) -> str:
    _require_pyautogui()
    if not text.isascii() and not _PYPERCLIP and sys.platform != "win32":
        return "Unicode typing requires the clipboard integration."
    if clear_first:
        _clear_field()
        time.sleep(0.1)

    if not text.isascii():
        return _type(text)

    if len(text) > 20 and _PYPERCLIP:
        return _clipboard_paste(text)

    pyautogui.typewrite(text, interval=0.04)
    return f"Smart-typed: {text[:60]}{'…' if len(text) > 60 else ''}"


def _click(x=None, y=None, button: str = "left", clicks: int = 1) -> str:
    _require_pyautogui()
    if x is not None and y is not None:
        pyautogui.click(x, y, button=button, clicks=clicks)
        return f"{'Double-c' if clicks == 2 else 'C'}licked ({x}, {y}) [{button}]"
    pyautogui.click(button=button, clicks=clicks)
    return f"Clicked at current position [{button}]"


def _hotkey(*keys) -> str:
    _require_pyautogui()
    pyautogui.hotkey(*keys)
    return f"Hotkey: {'+'.join(keys)}"


def _press(key: str) -> str:
    _require_pyautogui()
    pyautogui.press(key)
    return f"Pressed: {key}"


def _scroll(direction: str = "down", amount: int = 3) -> str:
    _require_pyautogui()
    vertical   = direction in ("up", "down")
    clicks     = amount if direction in ("up", "right") else -amount
    pyautogui.scroll(clicks) if vertical else pyautogui.hscroll(clicks)
    return f"Scrolled {direction} ×{amount}"


def _move(x: int, y: int, duration: float = 0.3) -> str:
    _require_pyautogui()
    pyautogui.moveTo(x, y, duration=duration)
    return f"Mouse → ({x}, {y})"


def _drag(x1: int, y1: int, x2: int, y2: int, duration: float = 0.5) -> str:
    _require_pyautogui()
    pyautogui.moveTo(x1, y1, duration=0.2)
    pyautogui.dragTo(x2, y2, duration=duration, button="left")
    return f"Dragged ({x1},{y1}) → ({x2},{y2})"


def _clipboard_get() -> str:
    if _PYPERCLIP:
        return pyperclip.paste()
    _hotkey("ctrl", "c")
    time.sleep(0.2)
    return "(copied — pyperclip unavailable for read)"


def _clipboard_paste(text: str) -> str:
    if _PYPERCLIP:
        pyperclip.copy(text)
        time.sleep(0.1)
        _require_pyautogui()
        paste_key = "command" if _get_os() == "mac" else "ctrl"
        pyautogui.hotkey(paste_key, "v")
        return f"Pasted: {text[:60]}{'…' if len(text) > 60 else ''}"
    return "pyperclip not available"


def _screenshot(save_path: str | None = None) -> str:
    _require_pyautogui()
    path = _safe_screenshot_path(save_path)
    if sys.platform == "win32":
        from PIL import ImageGrab

        with signal_screen_capture():
            img = ImageGrab.grab(all_screens=True)
    else:
        img = pyautogui.screenshot()
    img.save(str(path))
    return f"Screenshot saved: {path}"


def _clear_field() -> str:
    _require_pyautogui()
    select_key = "command" if _get_os() == "mac" else "ctrl"
    pyautogui.hotkey(select_key, "a")
    time.sleep(0.1)
    pyautogui.press("delete")
    return "Field cleared"

def _focus_window(title: str) -> str:
    os_name = _get_os()

    if os_name == "windows":
        from core.windows_desktop import focus

        return focus(title)

    if os_name == "mac":
        script = (
            f'tell application "System Events" to '
            f'set frontmost of (first process whose name contains "{title}") to true'
        )
        try:
            subprocess.run(
                ["osascript", "-e", script],
                capture_output=True, timeout=5,
            )
            time.sleep(0.3)
            return f"Focused window: {title}"
        except Exception as e:
            return f"focus_window (macOS) failed: {e}"

    if os_name == "linux":
        try:
            result = subprocess.run(
                ["wmctrl", "-a", title],
                capture_output=True, timeout=5,
            )
            if result.returncode == 0:
                time.sleep(0.3)
                return f"Focused window: {title}"
        except FileNotFoundError:
            pass
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", title, "windowactivate"],
                capture_output=True, timeout=5,
            )
            time.sleep(0.3)
            return f"Focused window: {title}"
        except FileNotFoundError:
            return "focus_window (Linux) requires wmctrl or xdotool"
        except Exception as e:
            return f"focus_window (Linux) failed: {e}"

    return f"focus_window: unknown OS '{os_name}'"

def _read_screen_label(description, display_number=None):
    import mss
    import numpy as np
    from mss.exception import ScreenShotError

    from core.windows_ocr import WindowsOCR

    if not desktop_unlocked():
        raise ValueError("Unlock Windows before using on-screen controls.")
    async def search():
        reader = WindowsOCR()
        matches = []
        with mss.mss() as capture:
            displays = desktop_displays(capture)
            if display_number is not None and not 1 <= display_number <= len(displays):
                raise ValueError(f"Display {display_number} is unavailable. I see {len(displays)} active displays.")
            targets = list(enumerate(displays, 1)) if display_number is None else [
                (display_number, displays[display_number - 1])]
            frames = []
            with signal_screen_capture([display for _, display in targets]):
                for n, display in targets:
                    try:
                        frames.append((n, display, np.asarray(capture.grab(display.region))))
                    except ScreenShotError:
                        continue
            for n, display, pixels in frames:
                boxes = await reader.read(pixels, label=description)
                matches.extend((n, display, box) for box in boxes)
        return matches

    matches = asyncio.run(search())
    if len(matches) > 1:
        displays = sorted({str(n) for n, _, _ in matches})
        raise ValueError(f"'{description}' appears several times on display(s) {', '.join(displays)}. "
                         "Specify a display or a more precise label.")
    if matches:
        _, display, box = matches[0]
        left, top, _, _ = display.bounds
        return round(left + box.x + box.width / 2), round(top + box.y + box.height / 2)
    return None


def _screen_find(description: str, display_number=None) -> tuple[int, int] | None:
    if not description.strip():
        return None
    if sys.platform == "win32":
        try:
            exact = _read_screen_label(description, display_number)
        except ValueError:
            raise
        except Exception:
            exact = None
        if exact:
            return exact
        return _find_visible_control(description, display_number)
    api_key = _get_api_key()
    if not api_key:
        print("[ComputerControl] ⚠️ No API key for screen_find")
        return None

    try:
        from google import genai
        from google.genai import types as gtypes

        _require_pyautogui()
        w, h  = pyautogui.size()
        with signal_screen_capture(primary=True):
            img = pyautogui.screenshot()
        buf   = io.BytesIO()
        img.save(buf, format="PNG")
        image_bytes = buf.getvalue()

        prompt = (
            f"This is a screenshot of a {w}×{h} pixel screen. "
            f"Locate the UI element described as: '{description}'. "
            f"Reply with ONLY the center coordinates as: x,y "
            f"If the element is not visible, reply: NOT_FOUND"
        )

        from core import gemini
        response = gemini.call(
            [gtypes.Part.from_bytes(data=image_bytes, mime_type="image/png"), prompt],
            tier=gemini.FAST, timeout_ms=20_000,
        )
        if response is None:
            return None

        text = (response.text or "").strip()
        if "NOT_FOUND" in text.upper():
            return None

        match = re.search(r"(\d+)\s*,\s*(\d+)", text)
        if match:
            x, y = map(int, match.groups())
            if 0 <= x < w and 0 <= y < h:
                return x, y

    except Exception as e:
        print(f"[ComputerControl] ⚠️ screen_find failed: {e}")

    return None


def _find_visible_control(description, display_number):
    """Use the configured visual model on each addressed monitor independently."""
    import mss
    from PIL import Image
    from actions.look import vision_answer

    found = []
    with mss.mss() as capture:
        displays = desktop_displays(capture)
        if display_number is not None and not 1 <= display_number <= len(displays):
            raise ValueError(f"Display {display_number} is unavailable.")
        targets = displays if display_number is None else [displays[display_number - 1]]
        with signal_screen_capture(targets):
            frames = [(display, capture.grab(display.region)) for display in targets]
    for display, frame in frames:
        picture = Image.frombytes("RGB", frame.size, frame.rgb)
        picture.thumbnail((1280, 1280))
        buffer = io.BytesIO()
        picture.save(buffer, format="JPEG", quality=85)
        answer = vision_answer(buffer.getvalue(), f"Find the visible control labeled or described as {description!r}. "
                               "Return only x,y as integers from 0 to 1000 relative to the image width and height. "
                               "Return NOT_FOUND if the exact control is absent, ambiguous, or uncertain.")
        match = re.fullmatch(r"\s*(\d{1,4})\s*,\s*(\d{1,4})\s*", answer or "")
        if match and all(0 <= int(value) <= 1000 for value in match.groups()):
            left, top, right, bottom = display.bounds
            x, y = (int(value) / 1000 for value in match.groups())
            found.append((left + round(x * (right-left-1)), top + round(y * (bottom-top-1))))
    if len(found) > 1:
        raise ValueError("That control was found on multiple displays. Specify a display number.")
    return found[0] if found else None

def _windows_control(params):
    import win32api

    action = params["action"]
    if action in {"type", "smart_type", "paste", "hotkey", "press", "clear_field"}:
        _require_pyautogui()
        return desktop_input.keyboard(params, win32api, pyautogui, pyperclip if _PYPERCLIP else None)
    if action == "screen_find":
        coords = _screen_find(params.get("description", ""), params.get("display"))
        return f"{coords[0]},{coords[1]}" if coords else "NOT_FOUND"
    _require_pyautogui()
    pointer = desktop_input.Pointer(win32api, pyautogui)
    if action in {"screen_click", "screen_move"}:
        desc = params.get("description", "").strip()
        if not desc:
            raise ValueError("Specify a visible control.")
        pointer.check()
        window = foreground_window()
        search = _read_screen_label if params.get("exact_only") else _screen_find
        coords = search(desc, params.get("display"))
        if not coords:
            return f"Element not found on screen: '{desc}'"
        if not window[0] or window != foreground_window():
            return "The active window changed during the search. Try again when it is in view."
        mode = "move" if action == "screen_move" else "click"
        return pointer.run({"action": mode, "x": coords[0], "y": coords[1]}, window=window)
    return pointer.run(params)


def computer_control(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    """
    Dispatch table for all computer control actions.

    parameters keys (all optional unless noted):
      action        : (required) one of the actions listed below
      text          : text to type or paste
      x, y          : screen coordinates
      button        : 'left' | 'right' (default: left)
      keys          : hotkey string, e.g. 'ctrl+c'
      key           : single key name, e.g. 'enter'
      direction     : 'up' | 'down' | 'left' | 'right'
      amount        : scroll amount (default: 3)
      seconds       : wait duration
      title         : window title fragment for focus_window
      description   : natural-language element description for screen_find/click
      type          : data type for random_data
      field         : memory field name for user_data
      clear_first   : bool, clear field before typing (default: true)
      path          : save path for screenshot (must be inside home dir)

    Actions:
      type          — type text at cursor
      smart_type    — clear field + type (clipboard-backed)
      click         — left click
      double_click  — double left click
      right_click   — right click
      move          — move mouse
      drag          — click-drag between two points
      hotkey        — key combination
      press         — single key
      scroll        — scroll the wheel
      copy          — read clipboard
      paste         — write + paste clipboard
      screenshot    — capture screen (safe path only)
      wait          — sleep N seconds
      clear_field   — select-all + delete
      focus_window  — bring window to foreground
      screen_find   — AI element finder (returns x,y)
      screen_click  — AI element finder + click
      random_data   — generate fake form data
      user_data     — pull real data from memory
    """
    params = parameters or {}
    action = params.get("action", "").lower().strip()

    if not action:
        return "No action specified for computer_control."

    if player:
        player.write_log(f"[Computer] {action}")

    print(f"[ComputerControl] ▶ {action}")

    try:
        if sys.platform == "win32" and action in desktop_input.ACTIONS:
            with desktop_input.input_session():
                return _windows_control({**params, "action": action})

        if action == "type":
            return _type(params.get("text", ""))

        if action == "smart_type":
            return _smart_type(
                params.get("text", ""),
                clear_first=params.get("clear_first", True),
            )

        if action in ("click", "left_click"):
            return _click(params.get("x"), params.get("y"), "left", 1)

        if action == "double_click":
            return _click(params.get("x"), params.get("y"), "left", 2)

        if action == "right_click":
            return _click(params.get("x"), params.get("y"), "right", 1)

        if action == "move":
            return _move(int(params.get("x", 0)), int(params.get("y", 0)))

        if action == "drag":
            return _drag(
                int(params.get("x1", 0)), int(params.get("y1", 0)),
                int(params.get("x2", 0)), int(params.get("y2", 0)),
            )

        if action == "hotkey":
            raw  = params.get("keys", "")
            keys = [k.strip() for k in raw.split("+")] if isinstance(raw, str) else raw
            return _hotkey(*keys)

        if action == "press":
            return _press(params.get("key", "enter"))

        if action == "scroll":
            return _scroll(
                direction=params.get("direction", "down"),
                amount=int(params.get("amount", 3)),
            )

        if action == "copy":
            return _clipboard_get()

        if action == "paste":
            return _clipboard_paste(params.get("text", ""))

        if action == "screenshot":
            return _screenshot(params.get("path"))

        if action == "screen_find":
            coords = _screen_find(params.get("description", ""), params.get("display"))
            return f"{coords[0]},{coords[1]}" if coords else "NOT_FOUND"

        if action in {"screen_click", "screen_move"}:
            desc   = params.get("description", "")
            window = foreground_window()
            coords = _screen_find(desc, params.get("display"))
            if coords:
                if window != foreground_window() or not desktop_unlocked():
                    return "The active window changed before I could click. Try again when it is in view."
                if action == "screen_move":
                    return _move(*coords)
                _click(x=coords[0], y=coords[1])
                return f"Clicked '{desc}' at {coords}"
            return f"Element not found on screen: '{desc}'"

        if action == "wait":
            secs = float(params.get("seconds", 1.0))
            secs = min(secs, 30.0)
            time.sleep(secs)
            return f"Waited {secs}s"

        if action == "clear_field":
            return _clear_field()

        if action == "focus_window":
            return _focus_window(params.get("title", ""))

        if action == "random_data":
            dt     = params.get("type", "name")
            result = _random_data(dt)
            print(f"[ComputerControl] 🎲 random {dt} → {result}")
            return result

        if action == "user_data":
            field   = params.get("field", "name")
            profile = _user_profile()
            value   = profile.get(field, "")
            if not value:
                value = _random_data(field)
                print(f"[ComputerControl] ⚠️ No '{field}' in memory, using random: {value}")
            return value

        return f"Unknown action: '{action}'"

    except Exception as e:
        print(f"[ComputerControl] ❌ {action}: {e}")
        return f"computer_control '{action}' failed: {e}"


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "computer_control",
    "description": ("Direct computer control: type text including Unicode, click, hotkeys, scroll, move mouse, "
                    "and screenshots. For a visible button or menu label on any active monitor, use screen_click "
                    "with its exact label or screen_move to point without clicking. Use display for the source "
                    "monitor and end_display for a drag to another monitor. Never guess missing coordinates."),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "type | smart_type | click | double_click | right_click | hotkey | press | scroll | move | drag | copy | paste | screenshot | wait | clear_field | focus_window | screen_find | screen_move | screen_click | random_data | user_data"
            },
            "text": {
                "type": "STRING",
                "description": "Text to type or paste"
            },
            "x": {
                "type": "INTEGER",
                "description": "X coordinate"
            },
            "y": {
                "type": "INTEGER",
                "description": "Y coordinate"
            },
            "dx": {"type": "INTEGER", "description": "Relative horizontal movement in pixels, positive right"},
            "dy": {"type": "INTEGER", "description": "Relative vertical movement in pixels, positive down"},
            "x1": {"type": "INTEGER", "description": "Drag start X"},
            "y1": {"type": "INTEGER", "description": "Drag start Y"},
            "x2": {"type": "INTEGER", "description": "Drag end X"},
            "y2": {"type": "INTEGER", "description": "Drag end Y"},
            "end_display": {"type": "INTEGER", "description": "Drag destination monitor. Defaults to display."},
            "center": {"type": "BOOLEAN", "description": "Move to the center of the specified monitor."},
            "exact_only": {"type": "BOOLEAN", "description": "Use only local OCR for label clicks and moves."},
            "keys": {
                "type": "STRING",
                "description": "Key combination e.g. 'ctrl+c'"
            },
            "key": {
                "type": "STRING",
                "description": "Single key e.g. 'enter'"
            },
            "direction": {
                "type": "STRING",
                "description": "up | down | left | right"
            },
            "amount": {
                "type": "INTEGER",
                "description": "Scroll amount (default: 3)"
            },
            "seconds": {
                "type": "NUMBER",
                "description": "Seconds to wait"
            },
            "title": {
                "type": "STRING",
                "description": "Window title for focus_window"
            },
            "description": {
                "type": "STRING",
                "description": "Element description for screen_find/screen_click"
            },
            "display": {
                "type": "INTEGER",
                "description": "Optional display number for label search or display-relative x/y mouse coordinates. Display 1 is primary."
            },
            "type": {
                "type": "STRING",
                "description": "Data type for random_data"
            },
            "field": {
                "type": "STRING",
                "description": "Field for user_data: name|email|city"
            },
            "clear_first": {
                "type": "BOOLEAN",
                "description": "Clear field before typing (default: true)"
            },
            "path": {
                "type": "STRING",
                "description": "Save path for screenshot"
            }
        },
        "required": [
            "action"
        ]
    },
    "handler": computer_control,
}
