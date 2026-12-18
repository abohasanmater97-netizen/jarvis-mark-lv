"""Operate the owner's signed-in AI web apps through Windows accessibility."""
import sys
import time

from core import windows_sources
from core.desktop_screen import desktop_unlocked

PROVIDERS = {"chatgpt": "chatgpt.com", "gemini": "gemini.google.com",
             "claude": "claude.ai", "copilot": "copilot.microsoft.com"}


def _windows(provider):
    from pywinauto import Desktop

    return [window for window in Desktop(backend="uia").windows(class_name="Chrome_WidgetWin_1")
            if provider in window.window_text().casefold()
            and windows_sources._view_host(window) == PROVIDERS[provider]]


def _value(editor):
    try:
        return str(editor.iface_value.CurrentValue or "")
    except Exception:
        try:
            return editor.iface_text.DocumentRange.GetText(-1)
        except Exception:
            return None


def _composer(window):
    editors = [item for item in window.descendants(control_type="Edit", depth=22)
               if item.is_enabled() and item.is_visible() and any(
                   name in (item.window_text() + " " + item.element_info.automation_id).casefold()
                   for name in ("prompt-textarea", "message chatgpt", "ask anything", "enter a prompt", "reply to claude",
                                "chat input", "message copilot", "ask gemini", "type a message"))]
    return editors[0] if len(editors) == 1 else None


def send_prompt(provider, prompt, cancelled=lambda: False):
    from core.personal_brief import settings

    if cancelled():
        raise RuntimeError("The AI job was stopped before sending.")
    if sys.platform != "win32" or not desktop_unlocked():
        raise ValueError("Unlock Windows to submit a prompt through the signed-in AI app.")
    if provider not in PROVIDERS or not prompt.strip() or len(prompt) > 16000:
        raise ValueError("Choose a supported AI and an exact prompt up to 16,000 characters.")
    old = {window.handle for window in _windows(provider)}
    if not windows_sources.open_in_profile("https://" + PROVIDERS[provider] + "/", settings().get("personal_chrome_profile", ""),
                                           require_profile=True):
        raise ValueError("The personal Chrome profile could not be opened.")
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline and not cancelled() and desktop_unlocked():
        candidates = [window for window in _windows(provider) if window.handle not in old]
        if len(candidates) == 1:
            window = candidates[0]
            editor = _composer(window)
            if editor is not None and _value(editor) == "":
                break
        time.sleep(.5)
    else:
        raise RuntimeError(f"{provider} did not expose a new signed-in chat with an empty composer. Sign in or open its web app, then retry.")
    try:
        editor.iface_value.SetValue(prompt)
    except Exception:
        import pyperclip
        from pywinauto.keyboard import send_keys

        window.set_focus()
        editor.set_focus()
        if not editor.element_info.element.CurrentHasKeyboardFocus or cancelled():
            raise RuntimeError("The AI composer could not be focused safely.")
        previous = pyperclip.paste()
        try:
            pyperclip.copy(prompt)
            send_keys("^v", pause=0)
            time.sleep(.25)
        finally:
            if pyperclip.paste() == prompt:
                pyperclip.copy(previous)
    if _value(editor) != prompt:
        raise RuntimeError("Could not verify the exact prompt in the composer. Review the open draft.")
    buttons = [button for button in window.descendants(control_type="Button", depth=22)
               if button.window_text().strip().casefold() in {"send prompt", "send message", "send", "submit"}
               and button.is_enabled() and button.is_visible()]
    if (len(buttons) != 1 or windows_sources._view_host(window) != PROVIDERS[provider]
            or not desktop_unlocked() or cancelled()):
        raise RuntimeError("The verified prompt remains a draft because Send could not be confirmed.")
    buttons[0].invoke()
    for _ in range(12):
        time.sleep(.25)
        try:
            if _value(editor) == "":
                return f"{provider} accepted the prompt and cleared its composer. The response will appear in its new chat."
        except Exception:
            break
    raise RuntimeError(f"Send was invoked in {provider}, but the result is uncertain. Check the chat before retrying.")
