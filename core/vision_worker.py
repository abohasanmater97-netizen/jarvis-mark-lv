"""Keep native visual inference outside the Qt process. No files, sockets or capture."""
import os
import subprocess
import sys
import threading
from pathlib import Path

from core.screen_categories import LABELS

SIDE = 224
SIZE = SIDE * SIDE * 3


def serve(source, sink):
    import numpy as np

    from core.screen_categories import ScreenClassifier

    classifier = ScreenClassifier()
    while True:
        pixels = source.read(SIZE)
        if len(pixels) != SIZE:
            return
        frame = np.frombuffer(pixels, dtype=np.uint8).reshape(SIDE, SIDE, 3)
        label = classifier.classify(frame)
        sink.write(bytes([LABELS.index(label) + 1 if label else 0]))
        sink.flush()


class VisionProcess:
    """One serial client per watch session. Abort stalled inference and retry on demand."""

    def __init__(self):
        self._process = None
        self._lock = threading.Lock()
        self._closed = False

    def _open(self):
        with self._lock:
            if self._closed:
                raise RuntimeError("Vision stopped")
            if self._process is None or self._process.poll() is not None:
                if self._process is not None:
                    self._dispose(self._process)
                executable = Path(sys.executable)
                if executable.name.casefold() == "pythonw.exe":
                    executable = executable.with_name("python.exe")
                self._process = subprocess.Popen(
                    [str(executable), "-m", "core.vision_worker"],
                    cwd=Path(__file__).resolve().parents[1],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            return self._process

    @staticmethod
    def _kill(process):
        try:
            if process.poll() is None:
                process.kill()
        except OSError:
            pass

    @staticmethod
    def _dispose(process):
        # Reap both pipes after a native exit, including a forced timeout.
        for pipe in (process.stdin, process.stdout):
            try:
                pipe.close()
            except (ValueError, OSError):
                pass
        try:
            process.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            VisionProcess._kill(process)

    def classify(self, frame):
        import cv2

        h, w = frame.shape[:2]
        edge = min(w, h)
        x, y = (w - edge) // 2, (h - edge) // 2
        crop = frame[y:y + edge, x:x + edge, :3]
        pixels = cv2.resize(crop, (SIDE, SIDE), interpolation=cv2.INTER_AREA).tobytes()
        if len(pixels) != SIZE:
            raise ValueError("Unexpected image format")
        process = self._open()
        timer = threading.Timer(25, self._kill, args=(process,))
        timer.daemon = True
        timer.start()
        try:
            process.stdin.write(pixels)
            process.stdin.flush()
            result = process.stdout.read(1)
            if not result or result[0] > len(LABELS):
                raise RuntimeError("Vision worker disconnected")
            return LABELS[result[0] - 1] if result[0] else ""
        except (RuntimeError, OSError, ValueError):
            self._kill(process)
            with self._lock:
                if self._process is process:
                    self._process = None
                    self._dispose(process)
            raise
        finally:
            timer.cancel()

    def close(self):
        with self._lock:
            self._closed = True
            process, self._process = self._process, None
        if process:
            self._kill(process)
            self._dispose(process)


if __name__ == "__main__":
    if os.name == "nt":
        import ctypes

        # A model failure must not open a crash dialogue in the interactive session.
        ctypes.windll.kernel32.SetErrorMode(0x8003)
    serve(sys.stdin.buffer, sys.stdout.buffer)
