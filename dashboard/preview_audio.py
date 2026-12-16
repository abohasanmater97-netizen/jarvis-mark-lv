"""Local microphone, voice and original interface cues for the preview."""
from __future__ import annotations

import math
import threading

import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal

from core import audio_devices
from memory.config_manager import get_input_device, get_output_device

RATE = 24000


def _cue(notes):
    length = max(delay + duration for delay, duration, _, _ in notes)
    out = np.zeros(round(RATE * length) + 1, dtype=np.float32)
    for delay, duration, frequency, bend in notes:
        time = np.arange(round(RATE * duration)) / RATE
        phase = math.tau * (frequency * time + bend * time * time / (2 * duration))
        attack = np.clip(time / 0.009, 0, 1)
        release = np.clip((duration - time) / (duration * 0.76), 0, 1) ** 2.2
        tone = np.sin(phase) + 0.17 * np.sin(phase * 2.002)
        start = round(delay * RATE)
        out[start:start + len(time)] += tone * attack * release
    return np.clip(out * 2600, -32768, 32767).astype("<i2")


class PreviewAudio(QObject):
    phase = pyqtSignal(str)
    level = pyqtSignal(float)
    words = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.cues_on = True
        self.voice_on = True
        self._cancel_voice = threading.Event()
        self._stop_mic = threading.Event()
        self._speaker = threading.Lock()
        self._mic_busy = False
        self._stt = None
        self._closing = False
        self.cues = {
            "wake": _cue(((0, 0.22, 350, 170), (0.095, 0.26, 615, 130), (0.18, 0.15, 960, -80))),
            "focus": _cue(((0, 0.12, 780, -220), (0.025, 0.12, 1230, -90))),
            "ready": _cue(((0, 0.22, 690, -145), (0.064, 0.24, 510, -110))),
        }

    def _emit(self, signal, value):
        if not self._closing:
            signal.emit(value)

    def cue(self, name):
        if not self.cues_on or self._closing:
            return

        def play():
            import sounddevice as sd

            if not self._speaker.acquire(blocking=False):
                return
            try:
                device = audio_devices.resolve(get_output_device(), "output")
                with sd.RawOutputStream(samplerate=RATE, channels=1, dtype="int16", device=device) as stream:
                    stream.write(self.cues[name].tobytes())
            except (sd.PortAudioError, OSError, ValueError):
                return
            finally:
                self._speaker.release()

        threading.Thread(target=play, daemon=True, name="preview-cue").start()

    def speak(self, text, voice="alan"):
        if not self.voice_on or self._closing:
            return
        self.interrupt()
        cancel = threading.Event()
        self._cancel_voice = cancel
        self._emit(self.phase, "Speaking")

        def play():
            try:
                import sounddevice as sd
                from itertools import chain
                from core.speech_profiles import _piper_voice

                model = _piper_voice(voice)
                chunks = iter(model.synthesize(text))
                first = next(chunks, None)
                if first is None or cancel.is_set():
                    return
                device = audio_devices.resolve(get_output_device(), "output")
                with self._speaker, sd.RawOutputStream(samplerate=first.sample_rate, channels=1,
                                                       dtype="int16", device=device) as stream:
                    for chunk in chain((first,), chunks):
                        samples = chunk.audio_int16_array
                        step = max(1, chunk.sample_rate // 30)
                        for start in range(0, len(samples), step):
                            if cancel.is_set():
                                stream.abort()
                                return
                            block = samples[start:start + step]
                            value = float(np.sqrt(np.mean((block.astype(np.float32) / 32768) ** 2)))
                            self._emit(self.level, min(1.0, value * 6))
                            stream.write(block.tobytes())
            except Exception:
                self._emit(self.error, "The selected local voice could not play. Check the Windows audio output.")
            finally:
                if self._cancel_voice is cancel and not cancel.is_set():
                    self._emit(self.level, 0.0)
                    self._emit(self.phase, "Ready")
                    self.cue("ready")

        threading.Thread(target=play, daemon=True, name="preview-voice").start()

    def interrupt(self):
        self._cancel_voice.set()
        self._emit(self.level, 0.0)

    def record(self):
        if self._mic_busy or self._closing:
            return
        self.interrupt()
        self.cue("wake")
        self._mic_busy = True
        self._stop_mic.clear()
        self._emit(self.phase, "Listening")

        def capture():
            try:
                import sounddevice as sd
                import time
                from core.stt import WhisperSTT

                frames = []
                device = audio_devices.resolve(get_input_device(), "input")
                until = time.monotonic() + 8
                with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16",
                                       blocksize=800, device=device) as stream:
                    while not self._stop_mic.is_set() and time.monotonic() < until:
                        chunk, _ = stream.read(800)
                        frames.append(bytes(chunk))
                        pcm = np.frombuffer(chunk, dtype="<i2").astype(np.float32) / 32768
                        self._emit(self.level, min(1.0, float(np.sqrt(np.mean(pcm ** 2))) * 6))
                self._emit(self.level, 0.0)
                if len(frames) < 6:
                    self._emit(self.phase, "Ready")
                    return
                self._emit(self.phase, "Working")
                self._stt = self._stt or WhisperSTT("base")
                words = self._stt.transcribe(np.frombuffer(b"".join(frames), dtype="<i2").astype(np.float32) / 32768)
                if words:
                    self._emit(self.words, words)
                else:
                    self._emit(self.error, "Try holding the microphone button while you speak.")
                    self._emit(self.phase, "Ready")
            except Exception:
                self._emit(self.error, "The preview could not use the microphone. You can type the command.")
                self._emit(self.phase, "Ready")
            finally:
                self._mic_busy = False

        threading.Thread(target=capture, daemon=True, name="preview-mic").start()

    def release(self):
        self._stop_mic.set()

    def shutdown(self):
        self._closing = True
        self._stop_mic.set()
        self._cancel_voice.set()
