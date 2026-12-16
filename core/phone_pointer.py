"""Handle touchpad events from an authenticated phone dashboard connection."""

import math
import time

from core.desktop_screen import desktop_unlocked


class PhonePointer:
    def __init__(self):
        self.last_move = 0.0
        self.last_click = 0.0

    def move(self, event):
        if not isinstance(event, dict):
            return
        import pyautogui

        now = time.monotonic()
        operation = event.get("op")
        try:
            if not desktop_unlocked():
                return
            if operation == "move" and now - self.last_move >= .019:
                x, y = event.get("x"), event.get("y")
                if all(type(number) in (float, int) and math.isfinite(number) and abs(number) <= 120
                       for number in (x, y)):
                    self.last_move = now
                    pyautogui.moveRel(round(x), round(y), _pause=False)
            elif operation == "click" and now - self.last_click >= .22:
                self.last_click = now
                pyautogui.click(button="right" if event.get("button") == "right" else "left", _pause=False)
            elif operation == "scroll" and now - self.last_move >= .045:
                steps = event.get("steps")
                if type(steps) is int and 0 < abs(steps) <= 8:
                    self.last_move = now
                    pyautogui.scroll(steps, _pause=False)
        except pyautogui.FailSafeException:
            return
