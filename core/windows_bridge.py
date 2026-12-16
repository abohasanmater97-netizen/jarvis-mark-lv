"""Local Windows app links and a narrowly verified desktop delivery path."""
from __future__ import annotations

import os
import re
import sys
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote, urlencode

from core.telephone import E164
from core.local_organizer import save

TELEGRAM_USER = re.compile(r"[A-Za-z][A-Za-z0-9_]{4,31}")


def phone_link():
    if sys.platform != "win32":
        return "Phone Link is available on Windows."
    try:
        os.startfile("ms-phone:")
        return "Opened Windows Phone Link."
    except OSError:
        return "Windows Phone Link could not open."


def _registered_handler(protocol):
    if sys.platform != "win32":
        return ""
    import winreg

    path = f"Software\\Microsoft\\Windows\\Shell\\Associations\\UrlAssociations\\{protocol}\\UserChoice"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            progid = str(winreg.QueryValueEx(key, "ProgId")[0])
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\Application") as key:
            return str(winreg.QueryValueEx(key, "AppUserModelID")[0])
    except OSError:
        return ""


def phone_draft(number, text="", *, dial=False):
    scheme = "tel" if dial else "sms"
    if not E164.fullmatch(number):
        return "Use an international phone number."
    # Opening tel: through an arbitrary default may hand the request to Teams
    # or another installed dialer. Only route it when Windows selected Phone Link.
    if not _registered_handler(scheme).casefold().startswith("microsoft.yourphone_"):
        phone_link()
        return f"Opened Phone Link. Windows has no verified Phone Link handler for {scheme.upper()} links."
    body = "?" + urlencode({"body": text}, quote_via=quote) if text and not dial else ""
    try:
        os.startfile(f"{scheme}:{number}{body}")
    except OSError:
        return "The Phone Link request did not open."
    if dial:
        save("call", f"Dialer opened for {number}", "Phone Link was launched. Call status was not reported to JARVIS.")
        return "Opened the number in Phone Link. Read its call status there."
    return "Opened the text in Phone Link. The message is ready for review in the app."


def open_message(platform, recipient, message):
    if platform == "whatsapp":
        if not E164.fullmatch(recipient):
            return False
        query = urlencode({"phone": recipient[1:], "text": message}, quote_via=quote)
        if sys.platform == "win32":
            try:
                os.startfile(f"whatsapp://send?{query}")
                return True
            except OSError:
                pass
        return webbrowser.open(f"https://wa.me/{recipient[1:]}?" + urlencode({"text": message}, quote_via=quote))
    if platform == "telegram":
        handle = recipient.lstrip("@")
        if not TELEGRAM_USER.fullmatch(handle):
            return False
        return webbrowser.open(f"https://t.me/{handle}?" + urlencode({"text": message}, quote_via=quote))
    return False


def verified_send_whatsapp(number, message):
    """Send only when the app exposes the exact recipient and draft."""
    if hasattr(sys, "getwindowsversion") is False or not E164.fullmatch(number):
        return "WhatsApp desktop sending needs Windows and an international phone number."
    if not open_message("whatsapp", number, message):
        return "WhatsApp could not open the addressed chat."
    import psutil
    from pywinauto import Desktop

    deadline = time.monotonic() + 7.0
    digits = number[1:]
    while time.monotonic() < deadline:
        candidates = []
        for window in Desktop(backend="uia").windows(title="WhatsApp"):
            try:
                process = psutil.Process(window.process_id())
                # Packaged desktop WhatsApp only. A tab or arbitrary process
                # with a matching title is not a valid send destination.
                if "whatsappdesktop" in process.exe().casefold() or "whatsapp.root" in process.name().casefold():
                    candidates.append(window)
            except (OSError, psutil.Error):
                continue
        if len(candidates) == 1:
            window = candidates[0]
            # A profile display name alone does not verify the recipient.
            texts = window.descendants(control_type="Text", depth=9)
            identity = [item for item in texts if re.fullmatch(r"[\d+ ()-]{9,24}", item.window_text().strip())
                        and re.sub(r"\D", "", item.window_text()) == digits]
            editors = []
            for edit in window.descendants(control_type="Edit", depth=11):
                try:
                    if edit.get_value().strip() == message:
                        editors.append(edit)
                except Exception:
                    continue
            buttons = [button for button in window.descendants(control_type="Button", depth=12)
                       if button.window_text().strip().lower() == "send" and button.is_enabled()]
            # Keep recipient confirmation conservative. Identity must be exposed
            # in the active chat header, rather than elsewhere in the chat list.
            headers = [entry for entry in identity if _in_header(entry)]
            if len(headers) == len(editors) == len(buttons) == 1:
                try:
                    buttons[0].invoke()
                except Exception:
                    return "WhatsApp did not confirm the Send action. Check the chat before retrying."
                return "WhatsApp accepted the Send action. Delivery status is shown in the chat."
        time.sleep(0.5)
    return "WhatsApp is open. The app did not expose a verifiable chat recipient and draft, so review the draft there."


def _in_header(wrapper):
    for _ in range(3):
        wrapper = wrapper.parent()
        if wrapper is None:
            break
        label = (wrapper.element_info.automation_id + " " + wrapper.window_text()).lower()
        if any(word in label for word in ("chatheader", "chat header", "conversation header")):
            return True
    return False
