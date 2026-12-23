"""Segment local microphone turns, leaving room for natural pauses."""
from collections import deque

import numpy as np
import webrtcvad

RATE = 16000
FRAME_MS = 20
FRAME_SAMPLES = RATE * FRAME_MS // 1000
FRAME_BYTES = FRAME_SAMPLES * 2


class Utterance:
    def __init__(self):
        self.vad = webrtcvad.Vad(2)
        self.reset()

    def reset(self):
        self.preroll = deque(maxlen=18)
        self.recent_voice = deque(maxlen=5)
        self.frames = []
        self.silence = 0
        self.voiced = 0

    def accept(self, frame):
        if len(frame) != FRAME_BYTES:
            return None
        voice = self.vad.is_speech(frame, RATE)
        if not self.frames:
            self.preroll.append(frame)
            self.recent_voice.append(voice)
            if sum(self.recent_voice) >= 3:
                self.frames = list(self.preroll)
                self.voiced = sum(self.recent_voice)
            return None
        self.frames.append(frame)
        self.voiced += int(voice)
        self.silence = 0 if voice else self.silence + 1
        # Short commands still finish quickly. Longer questions often include
        # a breath or a pause before a name, time or the end of the request.
        pause_ms = 840 if self.voiced < 75 else 1220
        if self.silence * FRAME_MS >= pause_ms or len(self.frames) * FRAME_MS >= 28000:
            return self.finish()
        return None

    def finish(self):
        # Keep a little room at the end without sending a long silence to STT.
        frames = self.frames[:len(self.frames) - max(0, self.silence - 10)]
        voiced = self.voiced
        self.reset()
        if voiced < 6:
            return None
        return np.frombuffer(b"".join(frames), dtype="<i2").astype(np.float32) / 32768
