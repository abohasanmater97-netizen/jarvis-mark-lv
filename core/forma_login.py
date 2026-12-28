"""Separate local sign-in window. Credentials never enter command history or the phone dashboard."""

import sys

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from core import forma


class Login(QThread):
    result = pyqtSignal(bool, str)

    def __init__(self, email, password, parent):
        super().__init__(parent)
        self.email, self.password = email, password

    def run(self):
        try:
            result = forma.connect(self.email, self.password)
        except forma.SetupError as exc:
            self.result.emit(False, str(exc))
        except Exception:  # noqa: BLE001 - keep private request details out of the UI and logs
            self.result.emit(False, "Connection failed. Check your network and try again.")
        else:
            self.result.emit(True, result)
        finally:
            self.password = ""


class LinkWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JARVIS · Connect Forma")
        self.setWindowIcon(QIcon(str(forma.ROOT / "config" / "jarvis.ico")))
        self.setFixedWidth(438)
        self.setStyleSheet("""
            QDialog {background:#0c141c}
            QLabel {color:#b2c6d1; font: 14px 'Segoe UI'}
            QLabel#brand {color:#6de6c3; font: bold 13px 'Segoe UI'}
            QLabel#title {color:#eff9ff; font: bold 25px 'Segoe UI'}
            QLabel#feedback {color:#f9cc95}
            QLineEdit {background:#13212c;border:1px solid #344d5f;border-radius:9px;
                       padding:11px;color:white;font:16px 'Segoe UI'}
            QLineEdit:focus {border-color:#6de6c3}
            QPushButton {background:#6de6c3;color:#08201c;padding:12px;border-radius:10px;
                         font:bold 15px 'Segoe UI'}
            QPushButton:disabled {background:#567573}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)

        def label(text, name=""):
            item = QLabel(text)
            item.setObjectName(name)
            item.setTextFormat(Qt.TextFormat.PlainText)
            item.setWordWrap(True)
            layout.addWidget(item)
            return item

        label("JARVIS    /    FORMA", "brand")
        self.title = label("Connect your schedule", "title")
        self.description = label(
            "Use the same account you use in Forma. JARVIS will remind you when each activity starts and skip completed activities."
        )
        self.email = QLineEdit()
        self.email.setPlaceholderText("Forma email")
        self.email.setAccessibleName("Forma email")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Forma password")
        self.password.setAccessibleName("Forma password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.email)
        layout.addWidget(self.password)
        self.message = label("", "feedback")
        self.message.hide()
        self.button = QPushButton("Connect and enable reminders")
        self.button.setDefault(True)
        self.button.clicked.connect(self.submit)
        layout.addWidget(self.button)
        self.note = label(
            "Reminders read your plan. Holo Screen saves edits to this account. Windows protects your session and schedule. Your password is never saved."
        )
        self.worker = None
        self.linked = False

    def submit(self):
        if self.linked:
            self.accept()
            return
        if self.worker and self.worker.isRunning():
            return
        if "@" not in self.email.text() or not self.password.text():
            self.message.setText("Enter your Forma email and password.")
            self.message.show()
            return
        self.message.hide()
        self.worker = Login(self.email.text(), self.password.text(), self)
        self.password.clear()
        for widget in (self.email, self.password, self.button):
            widget.setEnabled(False)
        self.button.setText("Checking your schedule…")
        self.worker.result.connect(self.complete)
        self.worker.start()

    def complete(self, ok, result):
        self.worker.wait()
        self.linked = ok
        self.button.setEnabled(True)
        if ok:
            self.email.hide()
            self.password.hide()
            self.title.setText("Reminders enabled")
            self.description.setText(result)
            self.note.setText(
                "Keep JARVIS running on your laptop. Ask “What's next on Forma?” or type /forma today."
            )
            self.button.setText("Done")
        else:
            self.message.setText(result)
            self.message.show()
            self.email.setEnabled(True)
            self.password.setEnabled(True)
            self.button.setText("Try again")
            self.password.setFocus()
        self.adjustSize()

    def reject(self):
        if not self.worker or not self.worker.isRunning():
            super().reject()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LinkWindow()
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())
