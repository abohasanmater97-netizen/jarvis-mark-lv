"""Private, off-the-record Forma workspace inside the Holo window."""

import json
import threading
from pathlib import Path

from PyQt6.QtCore import QFile, QObject, Qt, QTimer, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QMessageBox

from core import forma, forma_editor
from core.desktop_screen import desktop_unlocked
from core.holo_view import FORMA, H, W


class LocalFiles(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() in ("data", "blob"):
            return
        if (
            not url.isLocalFile()
            or url.host()
            or not Path(url.toLocalFile()).resolve().is_relative_to(forma_editor.SITE.resolve())
        ):
            info.block(True)


class PrivatePage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, is_main_frame):
        return is_main_frame and url == QUrl.fromLocalFile(str(forma_editor.SITE / "index.html"))

    def chooseFiles(self, *args):
        return []

    def javaScriptConsoleMessage(self, *args):
        # Never copy private data or renderer errors into the assistant's conversation history.
        pass


class Bridge(QObject):
    response = pyqtSignal(int, str)
    completed = pyqtSignal(int, str)

    def __init__(self, view, editor):
        super().__init__(view)
        self.view = view
        self.editor = editor
        self.completed.connect(self.finish)
        self.busy = False
        self.dirty = False
        self.status = "Loading"
        self.section_name = ""

    @pyqtSlot(str)
    def section(self, name):
        self.section_name = name
        self.view.navigate()

    @pyqtSlot(str, bool)
    def state(self, status, dirty):
        self.dirty = dirty
        self.status = {
            "syncing": "Saving" if dirty else "Loading",
            "synced": "Synced",
            "error": "Check sync",
        }.get(status, "Loading")
        if status == "synced":
            self.view.navigate()

    @pyqtSlot(int, str)
    def request(self, number, raw):
        if self.busy or len(raw) > 10_000_000:
            self.response.emit(number, '{"error":"busy"}')
            return
        self.busy = True

        def work():
            try:
                result = self.editor.exchange(json.loads(raw))
            except forma_editor.Conflict:
                result = {"error": "conflict"}
            except forma.Expired:
                result = {"error": "account"}
            except Exception:  # noqa: BLE001 - never leak cloud errors into the web panel
                result = {"error": "unavailable"}
            try:
                self.completed.emit(number, json.dumps(result))
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True).start()

    @pyqtSlot(int, str)
    def finish(self, number, raw):
        self.busy = False
        self.response.emit(number, raw)


class FormaView(QWebEngineView):
    def __init__(self, host, editor):
        if not QApplication.arguments():
            raise RuntimeError("WebEngine needs an application name")
        super().__init__(host)
        self.host = host
        self.last_point = None
        self.next_page = "schedule"
        self.profile = QWebEngineProfile(self)
        self.guard = LocalFiles(self.profile)
        self.profile.setUrlRequestInterceptor(self.guard)
        page = PrivatePage(self.profile, self)
        self.setPage(page)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setAcceptDrops(False)
        page.setBackgroundColor(QColor("#081a28"))
        for name in (
            "JavascriptCanOpenWindows",
            "LocalContentCanAccessRemoteUrls",
            "FullScreenSupportEnabled",
        ):
            page.settings().setAttribute(getattr(QWebEngineSettings.WebAttribute, name), False)
        self.channel = QWebChannel(page)
        self.bridge = Bridge(self, editor)
        self.channel.registerObject("forma", self.bridge)
        page.setWebChannel(self.channel)
        source = QFile(":/qtwebchannel/qwebchannel.js")
        if not source.open(QFile.OpenModeFlag.ReadOnly):
            raise RuntimeError("Qt WebChannel is missing")
        script = QWebEngineScript()
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setSourceCode(bytes(source.readAll()).decode())
        page.scripts().insert(script)
        self.reposition()
        self.setUrl(QUrl.fromLocalFile(str(forma_editor.SITE / "index.html")))
        self.account_timer = QTimer(self)
        self.account_timer.timeout.connect(self.check_account)
        self.account_timer.start(2000)

    def check_account(self):
        try:
            valid = forma_editor.identity() == self.bridge.editor.account
        except Exception:  # noqa: BLE001 - fail closed on disconnect or unreadable session
            valid = False
        if not valid:
            self.account_timer.stop()
            self.hide()
            self.host.forma_view = None
            self.host.forma_error = "Account changed. Reopen Forma."
            self.deleteLater()
        elif self.host.mode == "Forma" and not self.host.popup:
            self.setVisible(desktop_unlocked())

    def reposition(self):
        scale = self.host.factor()
        x = self.host.width() / 2 + (FORMA.left() - W / 2) * scale
        y = self.host.height() / 2 + (FORMA.top() - H / 2) * scale
        self.setGeometry(round(x), round(y), round(FORMA.width() * scale), round(FORMA.height() * scale))
        self.setZoomFactor(max(0.65, min(1.5, scale)))

    def navigate(self):
        # The snapshot and React's navigation handler may become ready in either order.
        if self.next_page and self.bridge.status == "Synced" and self.bridge.section_name:
            dest = self.next_page
            self.next_page = ""
            self.page().runJavaScript("window.formaGo?.(" + json.dumps(dest) + ")")

    def pointer(self, p, down=False):
        coords = self.coords(p) if p and FORMA.contains(p) else (-1, -1)
        point = (*coords, down)
        if self.last_point != point:
            self.last_point = point
            self.page().runJavaScript("window.formaPoint?.(..." + json.dumps(point) + ")")

    @staticmethod
    def coords(p):
        return ((p.x() - FORMA.x()) / FORMA.width(), (p.y() - FORMA.y()) / FORMA.height())

    def touch(self, p, dy=None):
        if not self.isVisible() or not self.host.isActiveWindow() or self.host.paused:
            return
        x, y = self.coords(p)
        if dy is None:
            self.page().runJavaScript(f"window.formaTap?.({x},{y})")
        else:
            self.page().runJavaScript(f"window.formaScroll?.({x},{y},{dy / FORMA.height()})")

    def can_close(self):
        if not self.bridge.dirty:
            return True
        if self.bridge.status != "Check sync":
            self.host.notice("Saving Forma. Wait for Synced before closing.")
            return False
        answer = QMessageBox.question(
            self,
            "Unsynced Forma changes",
            "Discard unsynced edits and close Holo Screen?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Discard
