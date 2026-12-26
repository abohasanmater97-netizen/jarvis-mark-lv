"""An opt-in voice-call attendant for the verified WhatsApp Desktop call window."""
from __future__ import annotations

import ctypes
import re
import sys
import time
from ctypes.wintypes import RECT
from threading import Event, Lock, Thread
from uuid import uuid4

from core import call_dialogue, telephone, whatsapp_audio, whatsapp_calls


VOICE_WINDOW = "Voice call"
ACCEPT = {"accept", "accept call", "answer", "answer call"}
END = {"end", "end call", "hang up"}
PROMPTS = {
    "welcome": "Hello, this is Jarvis, an AI assistant. He's out at the moment. I'll save a transcript. What shall I tell him?",
    "retry": "Sorry, I didn't quite catch that. Would you mind repeating it?",
    "who": "I'm Jarvis, his AI assistant. I can take a message for him. Who's calling?",
    "away": "He's unavailable at the moment. Would you like him to call you back?",
    "message": "I'm listening. What would you like me to pass along?",
    "time": "Of course. When would be a good time for him to call?",
    "callback": "I've noted your message. Would you like him to call you back?",
    "extra": "I'll let him know you'd like a call. Is there anything else?",
    "urgent": "I've noted that it's urgent. Is there anything else he should know?",
    "done": "Very good. I'll pass that along. Goodbye.",
    "bye": "Of course. Thank you for calling. Goodbye.",
    "missed": "I'm afraid I'm having trouble hearing you. Please try again later. Goodbye.",
}


def _prepare_voice(live_voice, notify):
    from core import speech_profiles

    texts = list(PROMPTS.values())
    if speech_profiles.studio_ready() and speech_profiles.preferences()[3] == "jarvis":
        audio, label = whatsapp_audio.studio_prompts(texts), "JARVIS studio"
    else:
        audio, label = None, "offline Alan"
        if live_voice:
            try:
                audio, label = whatsapp_audio.live_prompts(texts)
            except Exception:
                if notify:
                    notify("Live voice unavailable. Using the offline Alan voice.")
        if audio is None:
            audio = whatsapp_audio.prepare_prompts(texts)
    return dict(zip(PROMPTS, audio, strict=True)), label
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


def _response(question, transcript):
    """Caller speech can select a prepared reply, never a desktop action."""
    text = " ".join(re.findall(r"[\w']+", transcript.lower().replace("’", "'")))
    if re.fullmatch(r"(?:no(?: thanks| thank you| that's all)?|nothing else|that'?s (?:it|all)|bye|goodbye|لا|شكرا|مع السلامة)", text):
        return "bye"
    if re.fullmatch(r"(?:hi|hello|hey|hi jarvis|hello jarvis|can you hear me|ألو|مرحبا)", text):
        return "message"
    if re.search(r"\b(who (?:are you|is this|am i speaking to)|are you (?:a robot|an ai)|مين انت)\b", text):
        return "who"
    if re.search(r"\b(urgent|emergency|as soon as possible|ضروري|عاجل)\b", text):
        return "urgent"
    if question in ("time", "extra", "urgent"):
        return "done"
    callback = re.search(r"\b(call me|call back|ring me|phone me|call us|يتصل فيني|يحكي معي)\b", text)
    if callback or (question in ("callback", "away") and re.match(r"^(yes|yeah|sure|please|اي|نعم)\b", text)):
        timed = re.search(r"\b(when|once|after|before|tonight|tomorrow|later|today|at \d+|لما|بس يرجع|بكرا)\b", text)
        return "extra" if timed else "time"
    if re.search(r"\b(where is he|is he (?:there|home|available)|can i (?:talk|speak) to|وينه)\b", text):
        return "away"
    if question in ("callback", "away") or re.search(r"\b(bye|goodbye|no need to call)\b", text):
        return "done"
    if re.fullmatch(r"(?:(?:hi|hello) )?(?:this is|it's|my name is) \w+(?: \w+)?", text):
        return "message"
    return "callback"


def _take_message(handle, pid, output, prompts, notify, render_device=None, recognize=None, dialogue=None):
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

    question, problem = "welcome", ""
    turns, retry = 0, False
    heard_audio = False
    diagnostics = {}
    next_audio = prompts["welcome"]
    while continuing():
        samples = prompts["retry"] if retry else next_audio
        reply, recording = "", None
        try:
            recording = whatsapp_audio.listen(
                pid, 24 if not turns and not retry else 15, continuing,
                render_device=render_device, diagnostics=diagnostics,
                prompt=lambda active: whatsapp_audio.play(samples, output, active),
            )
            if recording is not None:
                heard_audio = True
                reply = (recognize or whatsapp_audio.transcribe)(recording).strip()
        except Exception as exc:
            problem = f"WhatsApp caller audio could not be processed ({type(exc).__name__})."
            if notify:
                notify(problem)
        if not reply:
            if retry or (dialogue is None and turns and recording is None and question not in ("message", "who")):
                break
            retry = True
            continue
        turns += 1
        telephone.keep_note(ident, caller, turns, reply)
        retry = False
        if not continuing():
            break
        if dialogue is not None:
            if call_dialogue.finished(reply):
                question = "bye"
                break
            try:
                response = dialogue.reply(reply)
                if not continuing():
                    break
                next_audio = recognize.render(response)
                continue
            except Exception as exc:
                if notify:
                    notify(f"Call conversation unavailable ({type(exc).__name__}). Continuing in message mode.")
                dialogue = None
        question = _response(question, reply)
        if question in ("done", "bye"):
            break
        next_audio = prompts[question]
    if not turns:
        outcome = problem or ("Caller audio was captured, but no clear words were decoded."
                              if heard_audio else "The call was answered. No caller speech was captured.")
        if diagnostics:
            outcome += " Audio check · " + ", ".join(f"{name}: {value}" for name, value in diagnostics.items()) + "."
        finish(outcome)
        if continuing():
            whatsapp_audio.play(prompts["missed"], output, continuing)
        return outcome
    outcome = finish("WhatsApp call transcript saved. Say ‘Read my call notes’ to hear it.")
    if continuing():
        whatsapp_audio.play(prompts["bye" if question == "bye" else "done"], output, continuing)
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
                        with (whatsapp_audio.call_recognizer() as recognize,
                              call_dialogue.open_dialogue(PROMPTS["welcome"], notify) as dialogue):
                            _status = _take_message(handle, pid, output, prompts, notify, render_device,
                                                    recognize, dialogue)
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
            _status += (" Local conversation enabled." if all(path.is_file() for path in call_dialogue.files())
                        else " Message mode only. Local call model missing.")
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
            prompts, voice = _prepare_voice(live_voice, notify)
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
