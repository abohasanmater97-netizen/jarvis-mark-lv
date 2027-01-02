"""A local double-impulse wake detector for the existing microphone stream."""
import time

import numpy as np


class ClapDetector:
    def __init__(self):
        self.reset()

    def reset(self):
        self.first = None
        self.last = float("-inf")
        self.noise = 0.008

    def feed(self, pcm, now=None):
        now = time.monotonic() if now is None else now
        sample = np.asarray(pcm, dtype=np.float32).reshape(-1) / 32768
        if sample.size < 80:
            return False
        rms = float(np.sqrt(np.mean(sample * sample)))
        peak = float(np.max(np.abs(sample)))
        roughness = float(np.mean(np.abs(np.diff(sample))))
        impulse = peak >= max(0.17, self.noise * 10) and rms >= 0.024 and peak > rms * 3.0 and roughness > rms * 0.16
        if not impulse:
            self.noise = 0.96 * self.noise + 0.04 * min(0.05, rms)
            return False
        if now - self.last < 0.16:
            return False
        self.last = now
        if self.first is not None and 0.16 <= now - self.first <= 0.75:
            self.first = None
            return True
        self.first = now
        return False
