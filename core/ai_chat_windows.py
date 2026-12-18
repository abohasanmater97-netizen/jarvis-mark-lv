"""Operate the owner's signed-in AI web apps through Windows accessibility."""
import sys
import time
from datetime import datetime

from core import windows_sources
from core.desktop_screen import desktop_unlocked

PROVIDERS = {"chatgpt": "chatgpt.com", "gemini": "gemini.google.com",
             "claude": "claude.ai", "copilot": "copilot.microsoft.com"}


class PromptDeferred(RuntimeError):
    """No send was attempted; wait for the interactive Windows desktop."""


def _windows(provider):
    from pywinauto import Desktop

    return [window for window in Desktop(backend="uia").windows(class_name="Chrome_WidgetWin_1")
            if provider in window.window_text().casefold()
            and windows_sources._view_host(window) == PROVIDERS[provider]]


def _value(editor):
    values = []
    for read in (lambda: editor.iface_value.CurrentValue,
                 lambda: editor.iface_text.DocumentRange.GetText(-1)):
        try:
            value = str(read() or "").replace("\r\n", "\n").strip("\r\n")
            values.append(value if value.strip("\u200b\u00a0 \t") else "")
        except Exception:
            continue
    return next((value for value in values if value), "" if values else None)


def _enter_prompt(window, editor, prompt, cancelled):
    import pyperclip
    import win32gui
    from pywinauto.keyboard import send_keys

    # Chrome's contenteditable ValuePattern may update an accessibility value
    # without dispatching the input event that activates the web app's Send.
    # A focused, literal paste follows the same input path as the user.
    window.set_focus()
    editor.set_focus()
    if (not editor.element_info.element.CurrentHasKeyboardFocus or cancelled()
            or win32gui.GetForegroundWindow() != window.handle):
        raise RuntimeError("The AI composer could not be focused safely.")
    previous = pyperclip.paste()
    expected = prompt.replace("\r\n", "\n").strip("\r\n")
    try:
        pyperclip.copy(prompt)
        send_keys("^v", pause=.05)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not cancelled():
            if _value(editor) == expected:
                return
            time.sleep(.2)
    finally:
        if pyperclip.paste() == prompt:
            pyperclip.copy(previous)
    raise RuntimeError("Could not verify the exact prompt in the composer. Review the open draft.")


def _composer(window):
    editors = [item for item in window.descendants(control_type="Edit", depth=30)
               if item.is_enabled() and item.is_visible() and any(
                   name in (item.element_info.name + " " + item.element_info.automation_id).casefold()
                   for name in ("prompt-textarea", "message chatgpt", "ask chatgpt", "ask anything", "enter a prompt", "reply to claude",
                                "chat input", "message copilot", "ask gemini", "type a message"))]
    return editors[0] if len(editors) == 1 else None


def send_prompt(provider, prompt, cancelled=lambda: False, *, not_before=0, begin_send=lambda: True):
    from core.personal_brief import settings

    if cancelled():
        raise RuntimeError("The AI job was stopped before sending.")
    if sys.platform != "win32":
        raise ValueError("The AI app prompt integration requires Windows.")
    if not desktop_unlocked():
        raise PromptDeferred("Waiting for Windows to unlock before sending the prompt.")
    if provider not in PROVIDERS or not prompt.strip() or len(prompt) > 16000:
        raise ValueError("Choose a supported AI and an exact prompt up to 16,000 characters.")
    old = {window.handle for window in _windows(provider)}
    if not windows_sources.open_in_profile("https://" + PROVIDERS[provider] + "/", settings().get("personal_chrome_profile", ""),
                                           require_profile=True):
        raise ValueError("The personal Chrome profile could not be opened.")
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and not cancelled() and desktop_unlocked():
        candidates = [window for window in _windows(provider) if window.handle not in old]
        if len(candidates) == 1:
            window = candidates[0]
            editor = _composer(window)
            if editor is not None and _value(editor) == "":
                break
        time.sleep(.5)
    else:
        if not desktop_unlocked():
            raise PromptDeferred("Waiting for Windows to unlock before sending the prompt.")
        raise RuntimeError(f"{provider} did not expose a new signed-in chat with an empty composer. Sign in or open its web app, then retry.")
    while time.time() < not_before:
        if not desktop_unlocked():
            raise PromptDeferred("Windows locked before the scheduled send. The job will wait for unlock.")
        if cancelled():
            raise RuntimeError("The AI job stopped before its scheduled send time.")
        time.sleep(min(0.5, max(0, not_before - time.time())))
    editor = _composer(window)
    if editor is None or _value(editor) != "" or cancelled():
        raise RuntimeError("The prepared AI composer changed before the scheduled time. No prompt was sent.")
    _enter_prompt(window, editor, prompt, cancelled)
    buttons = [button for button in window.descendants(control_type="Button", depth=30)
               if button.element_info.name.strip().casefold() in {"send prompt", "send message", "send", "submit"}
               and button.is_enabled() and button.is_visible()]
    if not desktop_unlocked():
        raise PromptDeferred("Windows locked before Send. The job will wait for unlock.")
    if (len(buttons) != 1 or windows_sources._view_host(window) != PROVIDERS[provider] or cancelled()):
        raise RuntimeError("The verified prompt remains a draft because Send could not be confirmed.")
    if not begin_send():
        raise RuntimeError("The scheduled job was cancelled or its send time was unavailable.")
    buttons[0].invoke()
    invoked_at = datetime.now().astimezone().strftime("%H:%M:%S %Z")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        time.sleep(.5)
        try:
            current = _composer(window)
            if current is not None and _value(current) == "":
                # A message in the conversation is a stronger send receipt than
                # a cleared input field alone. The draft cannot count as proof.
                texts = window.descendants(control_type="Text", depth=30)
                if any(item.element_info.name.strip() == prompt.strip() for item in texts):
                    return f"{provider} accepted the exact prompt at {invoked_at}; it is visible in the new conversation."
        except Exception:
            continue
    raise RuntimeError(f"Send was invoked in {provider}, but the result is uncertain. Check the chat before retrying.")
