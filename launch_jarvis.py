"""Launch the normal dashboard and recover from a limited number of crashes."""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    show_existing = "--show-existing" in sys.argv[1:]
    args = [arg for arg in sys.argv[1:] if arg != "--show-existing"]
    lock = None
    if sys.platform == "win32":
        import win32api
        import win32event
        from core.windows_startup import IDENTITY, show_existing_dashboard

        lock = win32event.CreateMutex(None, False, f"Local\\MarkLV-Launcher-{IDENTITY}")
        if win32api.GetLastError() == 183:
            lock.Close()
            if show_existing:
                show_existing_dashboard()
            return 0
    try:
        for attempt in range(3):
            result = subprocess.run([sys.executable, str(ROOT / "main.py"), *args], cwd=ROOT)
            if result.returncode == 0:
                return 0
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
        return int(result.returncode)
    finally:
        if lock is not None:
            lock.Close()


if __name__ == "__main__":
    raise SystemExit(main())
