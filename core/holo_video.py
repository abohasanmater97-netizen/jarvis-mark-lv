"""Inline Qt video for Holo Screen, painted in the same coordinate space as the camera."""

from PyQt6.QtCore import QObject, Qt, QTimer, QUrl
from PyQt6.QtCore import QRectF as R
from PyQt6.QtGui import QColor as C
from PyQt6.QtGui import QDesktopServices

from core.holo_view import CENTER, GOLD, ICE, WHITE, plate, text
from core.visual_brief import _valid_link


def playable(url):
    return any(_valid_link(url, host) for host in ("upload.wikimedia.org", "images-assets.nasa.gov"))


class VideoTile(QObject):
    """Create the decoder on first play. Paused tiles keep their last frame."""

    def __init__(self, owner, asset, poster):
        super().__init__(owner)
        self.asset = asset
        self.frame = poster
        self.player = None
        self.audio = None
        self.playing = False
        self.error = ""
        self.disposed = False
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.failed)

    def play(self):
        if self.disposed or not playable(self.asset.video):
            return "This video source is unavailable."
        if self.playing:
            return "Already playing."
        self.error = ""
        self.playing = True
        try:
            if self.player is None:
                from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink

                self.player = QMediaPlayer(self)
                self.audio = QAudioOutput(self)
                self.audio.setMuted(True)
                self.player.setAudioOutput(self.audio)
                self.sink = QVideoSink(self)
                self.player.setVideoSink(self.sink)
                self.sink.videoFrameChanged.connect(self.frame_ready)
                self.player.errorOccurred.connect(self.failed)
                self.player.mediaStatusChanged.connect(self.media_status)
                self.player.setSource(QUrl(self.asset.video))
            if self.playing:
                self.timeout.start(18000)
                self.player.play()
        except (ImportError, RuntimeError):
            self.failed()
        return self.error or "Playing video."

    def media_status(self, status):
        from PyQt6.QtMultimedia import QMediaPlayer

        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.playing = False
            self.timeout.stop()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.failed()

    def frame_ready(self, frame):
        if not self.playing or self.sender() != getattr(self, "sink", None) or not frame.isValid():
            return
        image = frame.toImage()
        if not image.isNull():
            self.frame = image
            self.timeout.stop()

    def pause(self):
        self.playing = False
        self.timeout.stop()
        if self.player:
            self.player.pause()
        return "Video paused."

    def failed(self, *_):
        if self.disposed or self.error:
            return
        self.error = "Cannot play · Retry or open source"
        self.release_player()

    def release_player(self):
        self.playing = False
        self.timeout.stop()
        if self.player:
            player, self.player = self.player, None
            player.blockSignals(True)
            player.stop()
            player.setSource(QUrl())
            player.deleteLater()
        if self.audio:
            self.audio.deleteLater()
            self.audio = None
        if getattr(self, "sink", None):
            self.sink.deleteLater()
            self.sink = None

    def dispose(self):
        self.disposed = True
        self.release_player()
        self.frame = None
        self.deleteLater()

    def command(self, action):
        if action == "toggle":
            action = "pause" if self.playing else "play"
        if action == "play":
            return self.play()
        if action == "pause":
            return self.pause()
        if action == "audio":
            if not self.audio:
                return "Play the video first."
            self.audio.setMuted(not self.audio.isMuted())
            return "Sound off." if self.audio.isMuted() else "Sound on."
        if action == "source":
            if _valid_link(self.asset.source) and self.asset.source.startswith("https://"):
                self.pause()
                if QDesktopServices.openUrl(QUrl(self.asset.source)):
                    return "Opened video source."
            return "Source unavailable."
        return "Unknown video control."

    def draw(self, w, p, key, r, selected):
        x, y, width, height = r.getRect()
        accent = GOLD if self.playing else ICE
        plate(p, r, accent if selected or self.playing else "#38798d", "#fc061724")
        w.targets.append((R(r), "research-card:" + key))
        text(p, R(x + 12, y + 1, 77, 32), f"VIDEO 0{int(key[-1]) + 1}", 14, accent, mono=True)
        text(p, R(x + 90, y + 1, width - 108, 32), self.asset.title, 15, WHITE)
        view = R(x + 6, y + 34, width - 12, height - 91)
        p.fillRect(view, C("#02080e"))
        if self.frame is not None:
            size = self.frame.size().scaled(view.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            dest = R(0, 0, size.width(), size.height())
            dest.moveCenter(view.center())
            p.drawImage(dest, self.frame)
        label = self.error or ("Buffering…" if self.playing and self.timeout.isActive() else "")
        if label or not self.playing:
            box = R(0, 0, 285 if label else 119, 42)
            box.moveCenter(view.center())
            plate(p, box, accent, "#e4041927")
            text(p, box, label or "▶   Play", 16, accent, CENTER)
        if self.player and self.player.duration() > 0:
            progress = self.player.position() / self.player.duration()
            p.fillRect(R(view.x(), view.bottom() - 3, view.width() * progress, 3), C(GOLD))
        muted = not self.audio or self.audio.isMuted()
        buttons = (
            ("Pause" if self.playing else "Play", "toggle"),
            ("Unmute" if muted else "Mute", "audio"),
            ("Smaller" if width > 615 else "Bigger", "size"),
            ("Source", "source"),
        )
        step = (width - 14) / len(buttons)
        for i, (name, action) in enumerate(buttons):
            w.button(
                p, R(x + 9 + i * step, r.bottom() - 49, step - 5, 40), name, f"{key}:{action}", i == 0, px=14
            )
