"""Turn Gemini output transcripts into speech for the existing 24 kHz player."""

import asyncio
import re
import threading
from dataclasses import dataclass, field

import numpy as np

from core import speech_profiles as profiles


def split_phrase(text, final=False):
    """Prefer complete sentences. Split a long thought at a natural breath."""
    for match in re.finditer(r'[.!?]+["’”)]*(?=\s|$)', text):
        head = text[:match.end()]
        if re.search(r"(?:\b(?:mr|mrs|ms|dr|st|prof|vs|e\.g|i\.e)|\b[A-Z]|\d)\.$", head, re.I):
            continue
        if len(head) <= 165:
            return head.strip(), text[match.end():].lstrip()
        break
    if len(text) >= 21:
        pause = re.search(r"(?<!\d)[,;:](?=\s|$)|\s[—–]\s", text[18:165])
        if pause:
            end = 18 + pause.end()
            return text[:end].strip(), text[end:].lstrip()
    if len(text) > 165:
        end = text.rfind(" ", 65, 165)
        if end > 0:
            return text[:end], text[end:].lstrip()
    return (text.strip(), "") if final else ("", text)


def render(text, stop, rate):
    """Use exactly the preview model, speaker and effects. Adapt only the sample rate."""
    blocks = []
    for pcm, source_rate in profiles.offline_chunks(text, "jarvis", stop):
        if stop.is_set():
            return b""
        if pcm.size and source_rate != rate:
            positions = np.arange(round(pcm.size * rate / source_rate)) * (source_rate / rate)
            pcm = np.interp(positions, np.arange(pcm.size), pcm)
        blocks.append(pcm.astype("<i2", copy=False).tobytes())
    return b"".join(blocks)


@dataclass
class _Turn:
    mode: str
    backup: bytearray = field(default_factory=bytearray)
    text: str = ""
    queued: bool = False


class LiveVoice:
    """One ordered output path. A turn commits to one voice at its first audible sample."""

    def __init__(self, output, log, rate=24000):
        self.output = output
        self.log = log
        self.rate = rate
        self.work = asyncio.Queue()
        self.stop = threading.Event()
        self.turn = None
        self.rendering = False
        self.warned = False

    @property
    def busy(self):
        return self.rendering or not self.work.empty()

    def _current(self):
        if self.turn is None:
            self.turn = _Turn("waiting" if profiles.live_studio_enabled() else "native")
        return self.turn

    def _enqueue(self, turn, item):
        self.work.put_nowait((self.stop, turn, item))

    def _native(self, turn):
        turn.mode = "native"
        if turn.backup:
            self._enqueue(turn, bytes(turn.backup))
            turn.backup.clear()

    def audio(self, pcm):
        turn = self._current()
        if turn.mode == "native":
            self._enqueue(turn, pcm)
        elif turn.mode == "waiting":
            turn.backup.extend(pcm)
            # Give long unpunctuated speech a natural break without cutting a token.
            if not turn.queued and len(turn.backup) >= self.rate * 5:
                boundary = turn.text.rfind(" ")
                if boundary > 30 and len(turn.text[:boundary].split()) >= 5:
                    head, turn.text = turn.text[:boundary], turn.text[boundary + 1:]
                    self._enqueue(turn, profiles.spoken_reply(head))
                    turn.queued = True
            # Preserve speech when a provider sends audio without transcription.
            if not turn.queued and not turn.text.strip() and len(turn.backup) >= self.rate * 6:
                self._native(turn)

    def transcript(self, fragment):
        turn = self._current()
        if turn.mode == "native":
            return
        turn.text += fragment
        # The studio model is English. Preserve Arabic and other native scripts.
        if not turn.queued and (profiles.ARABIC.search(turn.text) or (
                not re.search("[a-zA-Z]", turn.text) and any(c.isalpha() for c in turn.text))):
            self._native(turn)
            return
        self._flush(turn, False)

    def _flush(self, turn, final):
        while turn.text:
            phrase, rest = split_phrase(turn.text, final)
            if not phrase:
                break
            turn.text = rest
            phrase = profiles.spoken_reply(phrase)
            if phrase and any(c.isalnum() for c in phrase):
                turn.queued = True
                self._enqueue(turn, phrase)

    def finish(self):
        turn, self.turn = self.turn, None
        if turn and turn.mode != "native":
            self._flush(turn, True)
            if not turn.queued:
                self._native(turn)

    def cancel(self):
        self.stop.set()
        self.stop = threading.Event()
        self.turn = None
        self.rendering = False
        while not self.work.empty():
            self.work.get_nowait()

    def _emit(self, pcm):
        step = self.rate * 2 // 25
        for start in range(0, len(pcm), step):
            self.output.put_nowait(pcm[start:start + step])

    async def run(self):
        try:
            if profiles.live_studio_enabled():
                try:
                    await asyncio.to_thread(profiles._piper_voice, "jarvis")
                except Exception:
                    pass  # The first real utterance checks for a usable model.
            while True:
                stop, turn, item = await self.work.get()
                if isinstance(item, bytes):
                    self._emit(item)
                    continue
                if turn.mode == "native":
                    continue
                self.rendering = True
                try:
                    data = await asyncio.to_thread(render, item, stop, self.rate)
                    if stop.is_set():
                        continue
                    if not data:
                        raise ValueError("No rendered audio")
                    turn.mode = "studio"
                    turn.backup.clear()
                    self._emit(data)
                except Exception:
                    if not stop.is_set():
                        if turn.mode == "waiting":
                            turn.mode = "native"
                            self._emit(bytes(turn.backup))
                            turn.backup.clear()
                        if not self.warned:
                            self.warned = True
                            self.log("SYS: Studio speech failed. Check the voice model or select /voice Charon.")
                finally:
                    self.rendering = False
        finally:
            self.cancel()
