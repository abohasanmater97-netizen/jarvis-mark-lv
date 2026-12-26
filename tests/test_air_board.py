"""Exercise the real Qt canvas without touching the user's camera, desktop or Pictures."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from core.air_board import GUIDES, NIGHT, PAPER, AirBoard, H, Ink, W
from core.viewport import HandInput


class BoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ink = Ink()
        self.board = AirBoard(self.ink)
        self.board.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.board.resize(W, H)
        self.board.show()
        self.addCleanup(self.board.close)
        self.t = time.monotonic()

    def step(self, x, y, down):
        self.t += 0.05
        pos = (x / W, y / H)
        self.board.hand(
            HandInput(
                pointer=pos,
                pinches=(pos,) if down else (),
                ink_tip=pos if down else None,
                camera_aspect=W / H,
                captured_at=self.t,
            )
        )

    def test_armed_pinch_draw_release_loss_reacquire(self):
        self.step(140, 360, True)
        self.assertIsNone(self.ink.current)
        self.step(160, 360, False)
        self.step(160, 360, True)
        self.step(300, 360, True)
        self.board.hand(HandInput())
        self.step(760, 360, True)
        self.step(760, 360, False)
        self.step(760, 360, True)
        self.step(850, 360, True)
        self.step(850, 360, False)
        self.assertEqual(len(self.ink.past), 2)
        for x, alpha in ((216, 255), (500, 0), (800, 255)):
            self.assertEqual(self.ink.images[0].pixelColor(x, 360).alpha(), alpha)

    def test_tool_one_action_per_pinch_and_no_drag_out(self):
        center = self.board.tools["Guide"].center()
        x, y = center.x(), center.y()
        self.step(x, y, False)
        self.step(x, y, True)
        self.step(x, y, True)
        self.step(x, 190, True)
        self.step(x, 190, False)
        self.assertEqual(self.board.guide, "Hourglass")
        self.assertFalse(self.ink.past)
        shape = GUIDES["Hourglass"]
        self.ink.start(QPointF(*shape[0]), "Gold", 6)
        for point in shape[1:] + shape[:1]:
            self.ink.extend(QPointF(*point))
        self.board.finish()
        self.assertEqual(self.board.coverage, 100)
        self.board.action("Clear")
        self.assertEqual(self.board.coverage, 0)
        self.board.action("Undo")
        self.assertEqual(self.board.coverage, 100)
        self.board.action("Redo")
        self.assertEqual(self.board.coverage, 0)

    def test_mouse_erase_undo_and_ink_only_export(self):
        b = self.board
        b.frame = QImage(640, 480, QImage.Format.Format_RGB32)
        b.frame.fill(QColor("#ff00ff"))
        QTest.mousePress(b, Qt.MouseButton.LeftButton, pos=QPoint(400, 300))
        QTest.mouseMove(b, QPoint(500, 300))
        QTest.mouseRelease(b, Qt.MouseButton.LeftButton, pos=QPoint(500, 300))
        QTest.keyClick(b, Qt.Key.Key_E)
        QTest.mouseClick(b, Qt.MouseButton.LeftButton, pos=QPoint(450, 300))
        self.assertEqual(self.ink.images[0].pixelColor(450, 300).alpha(), 0)
        QTest.keyClick(b, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.ink.images[0].pixelColor(450, 300).alpha(), 255)
        b.action("Guide")
        self.assertFalse(b.grab().isNull())
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("core.air_board.QStandardPaths.writableLocation", return_value=tmp),
        ):
            b.action("Save")
            image = QImage(str(next(Path(tmp).rglob("*.png"))))
            self.assertEqual(image.size(), self.ink.images[0].size())
            for x, y in ((120, 80), (640, 360), (443, 189)):
                self.assertEqual(image.pixelColor(x, y), QColor(NIGHT))
            self.assertEqual(image.pixelColor(450, 300), QColor("#67e8ff"))
            b.action("View")
            self.assertIsNone(b.frame)
            paper = QImage(str(self.ink.export(tmp, True)))
            self.assertEqual(paper.pixelColor(120, 80), QColor(PAPER))
            self.assertEqual(paper.pixelColor(450, 300), QColor("#057398"))

    def test_voice_to_display(self):
        from actions.device_hub import device_hub
        from core.text_assistant import TextAssistant, direct_phrase

        player = Mock()
        proxy = SimpleNamespace(
            player=player, registry=SimpleNamespace(run=lambda name, args, ctx: device_hub(args, ctx["player"]))
        )
        for phrase, display in (
            ("Jarvis, open the whiteboard", 1),
            ("open air whiteboard on display two", 2),
            ("افتح السبورة", 1),
            ("/whiteboard", 1),
        ):
            TextAssistant.command(proxy, direct_phrase(phrase) or phrase)
            player.display_tool.assert_called_once_with("air_board", display)
            player.reset_mock()
        self.assertEqual(direct_phrase("Close whiteboard"), "/air stop")
