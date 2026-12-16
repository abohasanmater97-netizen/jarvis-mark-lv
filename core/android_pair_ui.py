"""One-time Android pairing with a local, ephemeral code entry."""
import subprocess
import threading

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QDialog, QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from core.android_devices import pair_wireless


class AndroidPairDialog(QDialog):
    _result = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Pair an Android phone")
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        instructions = QLabel("On the phone, open Developer options → Wireless debugging → Pair device with pairing code.")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        form = QFormLayout()
        self.address = QLineEdit()
        self.address.setPlaceholderText("192.168.1.25:38177")
        self.address.setMaxLength(21)
        self.code = QLineEdit()
        self.code.setPlaceholderText("Six-digit code")
        self.code.setEchoMode(QLineEdit.EchoMode.Password)
        self.code.setMaxLength(6)
        form.addRow("Pairing address", self.address)
        form.addRow("Pairing code", self.code)
        layout.addLayout(form)
        self.submit = QPushButton("Pair Android")
        self.submit.clicked.connect(self._pair)
        self.code.returnPressed.connect(self._pair)
        layout.addWidget(self.submit)
        self.status = QLabel("USB also works. Connect a data cable and approve USB debugging on the phone.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self._result.connect(self._finished)

    def _pair(self):
        if not self.submit.isEnabled():
            return
        address, code = self.address.text(), self.code.text()
        self.code.clear()
        self.submit.setEnabled(False)
        self.status.setText("Waiting for Android to confirm pairing…")

        def run():
            try:
                pair_wireless(address, code)
            except subprocess.TimeoutExpired:
                message = "Pairing timed out. Keep the pairing screen open and try a fresh code."
            except (OSError, ValueError) as exc:
                message = str(exc)
            else:
                message = "Paired. Say “Android devices,” then give the phone a name in JARVIS."
            try:
                self._result.emit(message)
            except RuntimeError:
                pass

        threading.Thread(target=run, name="android-wireless-pair", daemon=True).start()

    def _finished(self, message):
        self.status.setText(message)
        self.submit.setEnabled(True)
