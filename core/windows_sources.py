"""Passive summaries from signed-in browser views on the Windows desktop."""
from __future__ import annotations

import re
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

INBOX_COUNT = re.compile(r"\bInbox\s*\(([\d,]+)\)", re.IGNORECASE)
HOSTS = {"personal_mail": "mail.google.com", "school_portal": "www.bromcomvle.com",
         "classroom": "classroom.google.com", "chatgpt": "chatgpt.com", "gemini": "gemini.google.com",
         "claude": "claude.ai", "copilot": "copilot.microsoft.com"}
PAGES = {
    "personal_mail": ("https://mail.google.com/mail/u/0/#inbox", "personal_chrome_profile"),
    "school_mail": ("https://mail.google.com/mail/u/0/#inbox", "school_chrome_profile"),
    "school_portal": ("https://www.bromcomvle.com/", "school_chrome_profile"),
    "classroom": ("https://classroom.google.com/", "school_chrome_profile"),
    "calendar": ("https://calendar.google.com/calendar/", "personal_chrome_profile"),
}


def open_page(source, config):
    if source not in PAGES:
        return False
    url, setting = PAGES[source]
    return open_in_profile(url, str(config.get(setting, "")))


def open_in_profile(url, profile, *, require_profile=False, app_window=True):
    paths = [Path(os.environ[key]) / "Google" / "Chrome" / "Application" / "chrome.exe"
             for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(key)]
    executable = next((path for path in paths if path.is_file()), None)
    if profile and executable and re.fullmatch(r"Default|Profile [0-9]+", profile):
        # Use Chrome's ordinary app window and the existing profile, keeping a
        # dedicated page open for the on-device watcher. No debugging port.
        cmd = [str(executable), f"--profile-directory={profile}"]
        if url:
            cmd.append(f"--app={url}" if app_window else url)
        subprocess.Popen(cmd)
        return True
    return False if require_profile else webbrowser.open(url)


def observed_sources(config):
    if sys.platform != "win32":
        return {}, {}
    requested = config.get("windows_sources", [])
    if not isinstance(requested, list):
        return {}, {}
    ai_names = {"chatgpt": "ChatGPT", "gemini": "Gemini", "claude": "Claude", "copilot": "Copilot"}
    enabled = {source for source in requested if source in HOSTS or source == "school_mail"}
    enabled.update(source for source in config.get("ai_chat_sources", []) if source in ai_names)
    if not enabled:
        return {}, {}
    from pywinauto import Desktop

    results, errors = {}, {}
    windows = Desktop(backend="uia").windows(class_name="Chrome_WidgetWin_1")
    personal = str(config.get("personal_email", "")).casefold()
    school = str(config.get("school_email", "")).casefold()
    for window in windows:
        title = window.window_text()
        label = title.casefold()
        if not any(mark in label for mark in ("gmail", "inbox", "bromcom", "student portal", "classroom", "homework", *ai_names)):
            continue
        host = _view_host(window)
        if host == HOSTS["personal_mail"]:
            rows = _mail(title, window)
            if rows is not None:
                for key, section, account in (("personal_mail", "Personal Gmail", personal),
                                              ("school_mail", "School Gmail", school)):
                    if key in enabled and account and account in label:
                        results[section] = rows
        if "school_portal" in enabled and host in {HOSTS["school_portal"], "bromcomvle.com"}:
            rows = _school(window)
            if rows is not None:
                results["School homework"] = rows
        if "classroom" in enabled and host == HOSTS["classroom"]:
            rows = _classroom(window)
            if rows is not None:
                results["Google Classroom"] = rows
        for source, name in ai_names.items():
            if source in enabled and host == HOSTS[source]:
                rows = _chat(window)
                if rows:
                    results.setdefault(name + " chats", []).extend(rows)
    for key, label in (("personal_mail", "Personal Gmail"), ("school_mail", "School Gmail"),
                       ("school_portal", "School homework"),
                       ("classroom", "Google Classroom")):
        if key in enabled and label not in results:
            errors[label] = "Keep the signed-in inbox or homework page open in its own Chrome window."
    for source, name in ai_names.items():
        label = name + " chats"
        if source in enabled and label not in results:
            errors[label] = "Keep a signed-in conversation open in Chrome to read its accessible content."
        elif label in results:
            results[label] = list(dict.fromkeys(results[label]))[:24]
    return results, errors


def _view_host(window):
    for selected_type in ("Edit", "Document"):
        for item in window.descendants(control_type=selected_type, depth=8):
            if selected_type == "Edit" and item.window_text() not in {
                "Address and search bar", "Search or enter web address"
            }:
                continue
            try:
                raw = str(item.iface_value.CurrentValue or "")
            except Exception:
                continue
            url = urlsplit(raw if "://" in raw else "https://" + raw)
            if url.scheme == "https" and url.hostname in {*HOSTS.values(), "bromcomvle.com"}:
                return url.hostname
    return ""


def _mail(title, window):
    rows = []
    count = INBOX_COUNT.search(title)
    if count:
        rows.append(f"{int(count[1].replace(',', ''))} unread in the inbox")
    # Gmail shows an Inbox tab title without a count when its inbox is empty.
    elif title.casefold().startswith("inbox"):
        rows.append("0 unread in the inbox")
    for item in window.descendants(control_type="DataItem", depth=20)[:25]:
        message = " ".join(item.window_text().split())
        if not message:
            message = " · ".join(dict.fromkeys(" ".join(child.window_text().split()) for child in
                                    item.descendants(control_type="Text", depth=4) if child.window_text().strip()))
        if len(message) >= 12:
            rows.append(message[:300])
    if not rows and not title.casefold().startswith("inbox"):
        rows.extend(_chat(window)[:12])
    return list(dict.fromkeys(rows))[:12] or None


def _chat(window):
    rows = []
    for document in window.descendants(control_type="Document", depth=10)[:3]:
        try:
            content = document.iface_text.DocumentRange.GetText(16000)
        except Exception:
            content = "\n".join(item.window_text() for item in document.descendants(control_type="Text", depth=22)[:180])
        for line in content.splitlines():
            line = " ".join(line.split())
            if len(line) >= 25:
                rows.append(line[:400])
    return list(dict.fromkeys(rows[-24:]))


def _school(window):
    rows = []
    # Read only data rows from the homework table, not unrelated pupil records.
    for item in window.descendants(control_type="DataItem", depth=18):
        text = " ".join(item.window_text().split())
        if re.search(r"\b(not due|no submission required|submitted|overdue|homework)\b", text, re.I):
            rows.append(text[:220])
    return list(dict.fromkeys(rows[:15])) or None


def _classroom(window):
    rows = []
    for item in window.descendants(control_type="Hyperlink", depth=18):
        try:
            address = str(item.iface_value.CurrentValue)
        except Exception:
            continue
        url = urlsplit(address)
        if url.hostname == HOSTS["classroom"] and re.search(r"/(?:a|m)/[^/]+/(?:details|view)", url.path):
            label = " ".join(item.window_text().split())
            if label:
                rows.append(label[:180])
    return list(dict.fromkeys(rows[:15])) or None
