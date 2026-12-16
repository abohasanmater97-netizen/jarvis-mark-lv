"""Segment short local microphone turns before passing them to Whisper."""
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
        self.preroll = deque(maxlen=12)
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
        if self.silence >= 32 or len(self.frames) >= 800:
            return self.finish()
        return None

    def finish(self):
        frames = self.frames
        voiced = self.voiced
        self.reset()
        if voiced < 6:
            return None
        return np.frombuffer(b"".join(frames), dtype="<i2").astype(np.float32) / 32768
