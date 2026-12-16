"""An opt-in voice-call attendant for the verified WhatsApp Desktop call window."""
from __future__ import annotations

import ctypes
import sys
import time
from ctypes.wintypes import RECT
from threading import Event, Lock, Thread
from uuid import uuid4

from core import telephone, whatsapp_audio, whatsapp_calls


VOICE_WINDOW = "Voice call"
ACCEPT = {"accept", "accept call", "answer", "answer call"}
END = {"end", "end call", "hang up"}
PROMPTS = (
    "Hi, this is JARVIS, an AI assistant. They're out. Please say your name and message, and I'll save a transcript.",
    "I'm listening. Could you repeat your name and message?",
    telephone.CALLBACK_PROMPT,
    telephone.CALLER_GOODBYE,
    "I didn't catch a message. Please try again later. Goodbye.",
)
_lock = Lock()
_stop = Event()
_active_call = Event()
_worker = None
_status = "WhatsApp voice answering is off."


def status():
    return _status


def call_active():
    return _active_call.is_set()


def stop():
    _stop.set()


def shutdown():
    stop()
    worker = _worker
    if worker is not None and worker.is_alive():
        worker.join(3)


def _call_windows():
    return whatsapp_calls.app_windows(VOICE_WINDOW)


def _desktop_unlocked():
    import pywintypes
    import win32con
    import win32service

    try:
        desktop = win32service.OpenInputDesktop(0, False, win32con.DESKTOP_READOBJECTS)
        try:
            return win32service.GetUserObjectInformation(desktop, 2).casefold() == "default"
        finally:
            desktop.CloseDesktop()
    except pywintypes.error:
        return False


def _still_ours(handle, pid, *, visible=True):
    import win32gui
    import win32process

    # The handle and PID were authenticated together before answering.
    if not win32gui.IsWindow(handle) or (visible and not win32gui.IsWindowVisible(handle)):
        return False
    return win32process.GetWindowThreadProcessId(handle)[1] == pid


def _find_button(snapshot, names):
    if snapshot is None:
        return None
    lines, (height, width) = snapshot
    if not (220 <= width <= 720 and 200 <= height <= 760):
        return None
    labels = [item for item in lines if item.text.casefold().strip() in names
              and item.y > height * 0.65 and item.width >= 12]
    return labels[0] if len(labels) == 1 else None


def _answer_button(pixels, label):
    import cv2

    blue, green, red = (pixels[:, :, index].astype("int16") for index in range(3))
    mask = ((green > 110) & (green - red > 30) & (green - blue > 12)).astype("uint8")
    _, _, stats, centers = cv2.connectedComponentsWithStats(mask)
    label_x = label.x + label.width / 2
    options = [(cx, cy, width, height) for (_, _, width, height, area), (cx, cy) in zip(stats[1:], centers[1:])
               if 25 <= width <= 180 and 23 <= height <= 94 and area >= 400
               and label.y - 100 < cy < label.y + 30 and abs(cx - label_x) < max(34, width / 2)]
    if len(options) != 1:
        return None
    x, y, _, _ = options[0]
    return round(x), round(y)


def _click_verified(handle, pid, snapshot, x, y):
    import win32api
    import win32con
    import win32gui

    if not _desktop_unlocked() or not _still_ours(handle, pid):
        return False
    height, width = snapshot[1]
    rect = RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(handle, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
        return False
    if abs(rect.right - rect.left - width) > 3 or abs(rect.bottom - rect.top - height) > 3:
        return False
    point = rect.left + round(x), rect.top + round(y)
    old = win32api.GetCursorPos()
    target = win32gui.WindowFromPoint(point)
    if target != handle and (not target or win32gui.GetAncestor(target, 2) != handle):
        return False
    win32api.SetCursorPos(point)
    try:
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)
    finally:
        win32api.SetCursorPos(old)
    return True


def _connected(handle, pid, continuing):
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline and continuing():
        if not _still_ours(handle, pid):
            return False
        if whatsapp_audio.microphone_active(pid):
            return True
        _stop.wait(0.12)
    return False


def _finish(handle, pid):
    import win32con
    import win32gui

    if _still_ours(handle, pid):
        snapshot = whatsapp_calls.window_text(handle)
        button = _find_button(snapshot, END)
        if button and _click_verified(handle, pid, snapshot, button.x + button.width / 2, button.y + button.height / 2):
            return
        # Only close the dedicated, authenticated voice call window.
    if _still_ours(handle, pid, visible=False):
        win32gui.PostMessage(handle, win32con.WM_CLOSE, 0, 0)


def _take_message(handle, pid, output, prompts, notify, render_device=None):
    ident = f"whatsapp-{uuid4().hex}"
    caller = "WhatsApp voice call"
    telephone.record_answered_call(ident, caller)

    def finish(outcome):
        telephone.record_answered_call(ident, caller, outcome)
        return outcome

    if not _connected(handle, pid, lambda: not _stop.is_set()):
        return finish("WhatsApp did not confirm the call audio connection. No message was captured.")

    def continuing():
        return not _stop.is_set() and _still_ours(handle, pid, visible=False)

    greeting, retry, callback, goodbye, no_message = prompts
    message, problem = "", ""
    heard_audio = False
    diagnostics = {}
    for samples, wait in ((greeting, 24), (retry, 15)):
        if not continuing():
            break
        if notify:
            notify("Listening for a WhatsApp message while the welcome plays.")
        try:
            recording = whatsapp_audio.listen(
                pid, wait, continuing, render_device=render_device, diagnostics=diagnostics,
                prompt=lambda active: whatsapp_audio.play_question(samples, output, active),
            )
        except Exception as exc:
            problem = f"WhatsApp caller audio could not be captured ({type(exc).__name__})."
            continue
        if recording is None:
            continue
        heard_audio = True
        try:
            message = whatsapp_audio.transcribe(recording)
        except Exception as exc:
            problem = f"Caller audio was captured, but local transcription failed ({type(exc).__name__})."
        if message:
            break
    if not message:
        outcome = problem or ("Caller audio was captured, but no clear words were decoded."
                              if heard_audio else "The call was answered. No caller speech was captured.")
        if diagnostics:
            outcome += " Audio check · " + ", ".join(f"{name}: {value}" for name, value in diagnostics.items()) + "."
        finish(outcome)
        if continuing():
            whatsapp_audio.play(no_message, output, continuing)
        return outcome
    telephone.keep_note(ident, caller, 1, message)
    outcome = finish("WhatsApp call message saved. Say ‘Read my call notes’ to hear it.")
    if continuing():
        try:
            followup = whatsapp_audio.listen(
                pid, 14, continuing, render_device=render_device,
                prompt=lambda active: whatsapp_audio.play_question(callback, output, active),
            )
            if followup is not None:
                reply = whatsapp_audio.transcribe(followup)
                if reply:
                    telephone.keep_note(ident, caller, 2, reply)
            whatsapp_audio.play(goodbye, output, continuing)
        except Exception as exc:
            if notify:
                notify(f"Main WhatsApp message saved. The follow-up could not finish ({type(exc).__name__}).")
    return outcome


def _watch_calls(app_pid, output, prompts, minutes, notify, render_device):
    global _status
    end = float("inf") if minutes is None else time.monotonic() + minutes * 60
    handled = None
    try:
        while time.monotonic() < end and not _stop.is_set():
            candidates = _call_windows() if _desktop_unlocked() else []
            if not candidates:
                handled = None
            if len(candidates) == 1 and candidates[0][1] == app_pid and candidates[0] != handled:
                handle, pid = candidates[0]
                frame = whatsapp_calls.window_frame(handle, magnify=True)
                snapshot = (frame[0], frame[1].shape[:2]) if frame else None
                accept = _find_button(snapshot, ACCEPT)
                point = (_answer_button(frame[1], accept) or
                         (round(accept.x + accept.width / 2), round(accept.y + accept.height / 2))) if accept else None
                if point and not _stop.is_set() and _click_verified(handle, pid, snapshot, *point):
                    handled = (handle, pid)
                    _active_call.set()
                    _status = "WhatsApp accepted the answer click. Checking the call connection."
                    try:
                        if notify:
                            notify(_status)
                        _status = _take_message(handle, pid, output, prompts, notify, render_device)
                    except Exception as exc:
                        _status = f"WhatsApp could not finish saving this call ({type(exc).__name__})."
                    finally:
                        try:
                            _finish(handle, pid)
                        except Exception as exc:
                            if notify:
                                notify(f"The WhatsApp call window could not close ({type(exc).__name__}).")
                        finally:
                            _active_call.clear()
                    if minutes is not None:
                        break
                    if notify:
                        notify(_status)
                    _status = "WhatsApp away mode is waiting for the next voice call."
            _stop.wait(0.35)
        else:
            _status = ("WhatsApp voice answering is off." if _stop.is_set()
                       else "The WhatsApp answering window expired without a verified incoming call.")
    except Exception as exc:
        _status = f"WhatsApp answering stopped ({type(exc).__name__})."
    if notify:
        notify(_status)


def _watch(app_pid, output, prompts, minutes, notify, ready, voice):
    import win32api
    import win32event

    global _status
    mutex = win32event.CreateMutex(None, False, "Local\\MarkLVWhatsAppAttendant")
    acquired = win32event.WaitForSingleObject(mutex, 0) in (win32event.WAIT_OBJECT_0, win32event.WAIT_ABANDONED)
    try:
        if not acquired:
            _status = "Another JARVIS instance is already running the WhatsApp voice attendant."
            return
        with whatsapp_audio.steam_format(), whatsapp_audio.app_audio_route(app_pid) as render_device:
            if not whatsapp_audio.verify_loop():
                _status = "The Steam virtual microphone did not pass the audio check."
                return
            _status = (f"WhatsApp is ready for one incoming voice call during the next {minutes} minutes."
                       if minutes is not None else "WhatsApp away mode is on. Say ‘I’m back’ to stop it.")
            _status += f" Voice: {voice}."
            ready.set()
            _watch_calls(app_pid, output, prompts, minutes, notify, render_device)
    except Exception as exc:
        _status = f"WhatsApp audio routing stopped ({type(exc).__name__})."
        if notify:
            notify(_status)
    finally:
        if acquired:
            win32event.ReleaseMutex(mutex)
        win32api.CloseHandle(mutex)
        ready.set()


def prepare(minutes=10, notify=None, *, live_voice=False):
    global _worker, _status
    if sys.platform != "win32":
        return "The WhatsApp voice attendant requires Windows."
    with _lock:
        if _worker and _worker.is_alive():
            return _status
        if not _desktop_unlocked():
            return "Unlock Windows before arming WhatsApp voice answering."
        try:
            candidates = whatsapp_calls.app_windows("WhatsApp")
            if not candidates and whatsapp_calls.open_desktop():
                deadline = time.monotonic() + 8
                while not candidates and time.monotonic() < deadline:
                    time.sleep(0.25)
                    candidates = whatsapp_calls.app_windows("WhatsApp")
            if len(candidates) != 1:
                return "I couldn't confirm that WhatsApp Desktop opened."
            _, app_pid = candidates[0]
            if _call_windows():
                return "End the current WhatsApp call before arming the attendant."
            output, _ = whatsapp_audio.devices()
            prompts, voice = None, "offline Alan"
            if live_voice:
                try:
                    prompts, voice = whatsapp_audio.live_prompts(PROMPTS)
                except Exception:
                    if notify:
                        notify("The selected Gemini Live voice could not be prepared. Using the offline Alan voice.")
            if prompts is None:
                prompts = whatsapp_audio.prepare_prompts(PROMPTS)
            if minutes is not None:
                minutes = max(1, min(int(minutes), 60))
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            return f"Could not start WhatsApp answering ({type(exc).__name__})."
        _stop.clear()
        ready = Event()
        _status = "Preparing WhatsApp’s audio routing."
        _worker = Thread(target=_watch, args=(app_pid, output, prompts, minutes, notify, ready, voice), daemon=True)
        _worker.start()
        if not ready.wait(12):
            _stop.set()
            return "Windows did not finish setting the WhatsApp route in time."
        return _status
