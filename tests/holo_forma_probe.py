"""Exercise the embedded React editor with synthetic camera input and a stub Forma account."""

import json
import time
from unittest.mock import patch

from PyQt6.QtCore import QEventLoop, Qt, QTimer
from PyQt6.QtWidgets import QApplication

from core import forma_editor
from core.holo_input import HoloFrame
from core.holo_screen import HoloWindow
from core.holo_view import FORMA, H, W
from core.viewport import HandInput


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def until(predicate):
    for _ in range(500):
        if predicate():
            return
        wait(50)
    raise AssertionError("Timed out waiting for the Holo editor")


def run():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(["test-forma"])
    writes = []

    def fake(editor, msg):
        if msg["action"] == "save":
            writes.extend(msg["writes"])
            return {"changes": msg["writes"]}
        settings = {
            "ar": False,
            "school": "School",
            "schoolAr": "School",
            "first": "2026-01-01",
            "name": "Demo",
            "holiday": [],
            "synced": [],
            "water": 2500,
            "energy": 0,
            "protein": 0,
            "rest": 0,
            "welcomed": True,
            "age": "",
            "height": "",
            "weight": "",
            "sex": "",
            "location": "",
            "locationAr": "",
        }
        return {
            "user_profiles": [
                {"settings": settings, "user_id": "holo", "updated_at": "2026-01-01T00:00:00Z"}
            ],
            "daily_logs": [],
            "workout_sessions": [],
            "progress_checkins": [],
        }

    window = HoloWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.resize(W, H)
    window.show()
    window.timer.stop()
    window.isActiveWindow = lambda: True

    def js(code):
        out = []
        window.forma_view.page().runJavaScript(code, out.append)
        until(lambda: out)
        return out[0]

    def tap(selector):
        # Project the centre through the same pointer, pinch and release path as a tracked hand.
        xy = js(
            "(()=>{const r=document.querySelector(" + json.dumps(selector) + ").getBoundingClientRect();"
            "return [(r.left+r.width/2)/innerWidth,(r.top+r.height/2)/innerHeight]})()"
        )
        assert xy, selector
        point = ((FORMA.x() + xy[0] * FORMA.width()) / W, (FORMA.y() + xy[1] * FORMA.height()) / H)
        window.live = True
        window.grab()
        for down in (False, True, False):
            hand = HandInput(
                pointer=point,
                camera_aspect=W / H,
                pinches=(point,) if down else (),
                ink_tip=point if down else None,
                captured_at=time.monotonic(),
            )
            window.motion(HoloFrame(hand, "", None))
        wait(120)

    with (
        patch.object(forma_editor, "identity", return_value=("test", "test")),
        patch.object(forma_editor.Editor, "exchange", fake),
        patch("core.desktop_screen.desktop_unlocked", return_value=True),
    ):
        from core import holo_forma

        with patch.object(holo_forma, "desktop_unlocked", return_value=True):
            window.command("forma water")
            until(lambda: window.forma_view and window.forma_view.bridge.section_name == "water")
            assert window.forma_view.profile.isOffTheRecord()
            assert not writes
            tap("#water-view .water-buttons button")
            until(lambda: len(writes) == 1)
            assert writes[0]["row"]["details"]["water"] == [250]
            tap(".drink-entry")
            tap("#water-view input")
            tap("#holo-keys div:last-of-type button:first-child")
            for digit in (3, 5, 0):
                row = 1 if 1 <= digit <= 5 else 2
                tap(f"#holo-keys div:nth-of-type({row}) button:nth-child({(digit - 1) % 5 + 1})")
            tap("#holo-keys div:last-of-type button:last-child")
            tap(".save-drink")
            until(lambda: len(writes) == 2)
            assert writes[-1]["row"]["water_ml"] == 350
            assert writes[-1]["expected"] == writes[0]["row"]["updated_at"]
            window.command("forma schedule")
            until(lambda: window.forma_view.bridge.section_name == "schedule")
            wait(360)
            tap(".schedule-actions button:first-child")
            tap("dialog input[type=time]")
            tap("#holo-keys div:last-of-type button:first-child")
            for digit in (0, 8, 1, 5):
                row = 1 if 1 <= digit <= 5 else 2
                tap(f"#holo-keys div:nth-of-type({row}) button:nth-child({(digit - 1) % 5 + 1})")
            tap("#holo-keys div:last-of-type button:last-child")
            js("document.querySelector('dialog button[type=submit]').click()")
            until(lambda: len(writes) == 3)
            assert writes[-1]["row"]["settings"]["scheduleChanges"][0]["blocks"]["wake"]["time"] == "08:15"
            until(lambda: not window.forma_view.bridge.dirty)
            window.command("engineering")
            assert window.forma_view.isHidden()
            window.close()
            app.processEvents()


if __name__ == "__main__":
    run()
