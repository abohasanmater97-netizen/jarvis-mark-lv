"""Movable research cards on the Holo Screen. Only the Qt thread touches the board."""

import re
from functools import lru_cache
from urllib.parse import urlsplit

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QUrl
from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import QRectF as R
from PyQt6.QtGui import QDesktopServices, QFontMetrics, QImageReader

from core import holo_research as net
from core.holo_video import VideoTile, playable
from core.holo_view import CENTER, DIM, GOLD, ICE, LEFT, RIGHT, WHITE, font, plate, text

LAYOUT = {
    "photo0": (23, 164, 410, 622),
    "photo1": (448, 164, 322, 303),
    "photo2": (448, 482, 322, 304),
    "overview": (786, 164, 631, 246),
    "activity": (786, 425, 631, 156),
    "news": (786, 596, 631, 190),
}
LABELS = {"overview": "OVERVIEW", "activity": "FURTHER READING", "news": "IN THE NEWS"}
VIEW = R(161, 159, 1118, 519)


def decode(data):
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 16_000_000:
        return None
    reader.setAutoTransform(True)
    image = reader.read()
    return None if image.isNull() else image


@lru_cache(maxsize=32)
def excerpt(value, width, height, px):
    metrics = QFontMetrics(font(px))

    def fits(line):
        return metrics.boundingRect(0, 0, int(width), 9999, Qt.TextFlag.TextWordWrap, line).height() <= height

    if fits(value):
        return value
    words = value.split()
    lo, hi = 0, len(words)
    while lo < hi:
        n = (lo + hi + 1) // 2
        if fits(" ".join(words[:n]) + "…"):
            lo = n
        else:
            hi = n - 1
    return " ".join(words[:lo]) + "…"


def picture(p, area, image, zoom=None, offset=None):
    scale = (min if zoom else max)(area.width() / image.width(), area.height() / image.height()) * (zoom or 1)
    w, h = image.width() * scale, image.height() * scale
    dest = R(0, 0, w, h)
    dest.moveCenter(area.center() + (offset or P()))
    if zoom is None and h > area.height() * 1.4:
        dest.moveTop(area.top() - (h - area.height()) * 0.08)
    p.save()
    p.setClipRect(area, Qt.ClipOperation.IntersectClip)
    p.drawImage(dest, image)
    p.restore()


class ResearchBoard:
    def __init__(self):
        self.topic = ""
        self.pending = set()
        self.results = {}
        self.images = []
        self.focus = ""
        self.index = 0
        self.videos = {}
        self.show_videos = True
        self.active_video = ""
        self.play_when_ready = ""
        self.arrange()

    def pause_videos(self):
        self.play_when_ready = ""
        for tile in self.videos.values():
            if tile.playing:
                tile.pause()

    def clear_videos(self):
        self.pause_videos()
        for tile in self.videos.values():
            tile.dispose()
        self.videos.clear()
        self.active_video = ""

    def arrange(self):
        self.rects = {k: R(*v) for k, v in LAYOUT.items()}
        if self.videos and self.show_videos:
            for name in ("photo0", "photo1", "photo2"):
                del self.rects[name]
            if len(self.videos) == 2:
                self.rects.update(video0=R(23, 164, 410, 303), video1=R(23, 482, 410, 304))
                if len(self.images) == 1:
                    self.rects["photo0"] = R(448, 164, 322, 622)
                elif self.images:
                    self.rects.update(photo0=R(448, 164, 322, 303), photo1=R(448, 482, 322, 304))
            else:
                self.rects["video0"] = R(23, 164, 747, 400)
                if self.images:
                    self.rects["photo0"] = R(23, 579, 366, 207)
                if len(self.images) > 1:
                    self.rects["photo1"] = R(404, 579, 366, 207)
        elif len(self.images) == 2:
            del self.rects["photo2"]
            self.rects["photo1"] = R(448, 164, 322, 622)
        elif len(self.images) == 1:
            del self.rects["photo1"], self.rects["photo2"]
            self.rects["photo0"] = R(23, 164, 747, 622)
        elif self.images and self.images[0].width() > self.images[0].height():
            self.rects["photo0"] = R(23, 164, 747, 321)
            self.rects["photo1"] = R(23, 500, 366, 286)
            self.rects["photo2"] = R(404, 500, 366, 286)
        self.order = list(self.rects)
        self.selected = ""

    def start(self, w, query, play=False):
        subject = net.topic(query)
        if not subject:
            return w.notice("Choose a public topic without private details, links or file paths.")
        w.mode_to("Research")
        self.clear_videos()
        self.show_videos = True
        self.play_when_ready = "video0" if play else ""
        for key in tuple(w.busy):
            if key.startswith("Research/"):
                w.revisions[key] += 1
                w.busy.discard(key)
        self.results.clear()
        self.pending.clear()
        self.images.clear()
        self.reading = ()
        self.focus = ""
        self.arrange()
        self.topic = subject
        self.request(w, "profile", lambda: net.profile(subject))
        return w.notice("Looking up " + subject + ".")

    def request(self, w, key, fn):
        self.pending.add(key)
        w.async_job("Research/" + key, fn)

    def receive(self, w, key, result):
        self.pending.discard(key)
        self.results[key] = () if isinstance(result, str) else result
        if key == "profile":
            article = self.results[key][0] if self.results[key] else None
            q = self.topic
            if article:
                self.topic = q = article.title
            self.request(w, "photos", lambda: net.photos(q, article))
            self.request(w, "videos", lambda: net.videos(q, article))
            self.request(w, "news", lambda: net.headlines(q))
            self.request(w, "sources", lambda: net.references(q))
            if (not article and 2 <= len(q.split()) <= 3) or (
                article
                and re.search(
                    r"\b(?:footballer|football player|soccer player|soccer forward|لاعب كرة قدم)\b",
                    article.body,
                    re.IGNORECASE,
                )
            ):
                self.request(w, "matches", lambda: net.football(q))
        elif key == "videos":
            if w.mode == "Research" and w.drag and w.drag["key"].startswith("research-card:"):
                w.cancel()
            for asset in self.results[key][:2]:
                if playable(asset.video):
                    name = f"video{len(self.videos)}"
                    self.videos[name] = VideoTile(w, asset, decode(asset.image) if asset.image else None)
            self.active_video = next(iter(self.videos), "")
            if self.videos and self.show_videos:
                self.arrange()
                if (
                    self.play_when_ready in self.videos
                    and w.mode == "Research"
                    and w.isVisible()
                    and not w.isMinimized()
                    and not w.popup
                    and not w.paused
                ):
                    from core.desktop_screen import desktop_unlocked

                    if desktop_unlocked():
                        self.select_video(self.play_when_ready)
                        self.videos[self.active_video].play()
            self.play_when_ready = ""
        elif key == "photos":
            good = []
            for card in self.results[key]:
                image = decode(card.image)
                if image is not None:
                    self.images.append(image)
                    good.append(card)
            self.results[key] = tuple(good)
            if self.videos and self.show_videos and not any(k.startswith("photo") for k in self.order):
                saved = {k: r for k, r in self.rects.items() if k in self.videos}
                self.arrange()
                self.rects.update(saved)
            elif not self.selected:
                self.arrange()
        if not self.pending and w.mode == "Research":
            w.until = 0
        w.update()

    @property
    def player_log(self):
        return (
            "matches" in self.pending
            or bool(self.results.get("matches"))
            or (bool(self.results.get("profile")) and "matches" in self.results)
        )

    def items(self, key):
        if key.startswith("photo"):
            key = "photos"
        if key == "overview":
            return self.results.get("profile") or self.results.get("sources", ())
        if key == "activity":
            if self.player_log:
                return self.results.get("matches", ())
            sources = self.results.get("sources", ())
            if not self.results.get("profile"):
                sources = sources[1:]
            return sources or self.results.get("news", ())[1:]
        return self.results.get(key, ())

    def inspect(self, w, key, index=0):
        cards = self.items(key)
        if not cards:
            return w.notice("Still looking up this topic." if self.pending else "No result available.")
        self.pause_videos()
        self.focus = key
        self.reading = cards
        self.index = index % len(cards)
        self.zoom = 1
        self.offset = P()
        w.popup = "reader"
        return cards[self.index].title

    def move(self, key, point):
        r = self.rects[key]
        r.moveTo(
            max(6, min(point.x(), 1434 - r.width())),
            max(156 if key in self.videos else 76, min(point.y(), 798 - r.height())),
        )

    def select_video(self, key):
        self.active_video = self.selected = key
        self.order.remove(key)
        self.order.append(key)

    def resize_video(self, scale, delta=None):
        key = self.active_video
        if key not in self.rects:
            return
        self.select_video(key)
        rect = self.rects[key]
        center = rect.center() + (delta or P())
        width = max(386, min(976, rect.width() * scale))
        rect.setWidth(width)
        rect.setHeight((width - 12) * 9 / 16 + 91)
        rect.moveCenter(center)
        self.move(key, rect.topLeft())

    def video_command(self, w, key):
        name, action = key.split(":", 1)
        if action == "pause-all":
            self.pause_videos()
            return "Videos paused."
        if action in ("pause", "hide"):
            self.play_when_ready = ""
        if action == "pause" and not self.show_videos:
            return "Videos paused."
        if not self.videos:
            if "videos" in self.pending or "profile" in self.pending:
                if action == "play":
                    self.play_when_ready = "video0" if name == "video" else name
                if action in ("show", "hide"):
                    self.show_videos = action == "show"
                return w.notice("Still looking for videos.")
            return w.notice("No playable clips found. Try another topic or Refresh.")
        if action == "hide" or (action == "show-hide" and self.show_videos):
            self.pause_videos()
            self.show_videos = False
            self.arrange()
            return "Videos hidden."
        if not self.show_videos:
            self.show_videos = True
            self.arrange()
        if action in ("show-hide", "show"):
            return "Videos visible."
        if name == "video":
            name = self.active_video
        if name not in self.videos:
            return w.notice("That video is unavailable.")
        self.select_video(name)
        if action in ("size", "bigger", "smaller"):
            width = self.rects[name].width()
            scale = 1.35 if action == "bigger" else 0.75
            if action == "size":
                scale = (410 if width > 615 else 970) / width
            self.resize_video(scale)
            return "Video resized."
        tile = self.videos[name]
        if action == "audio" and tile.audio and tile.audio.isMuted():
            for other in self.videos.values():
                if other.audio:
                    other.audio.setMuted(True)
        return tile.command(action)

    def pinch(self, scale, delta=None):
        if self.focus == "photos":
            self.zoom = max(1, min(4, self.zoom * scale))
            image = self.images[self.index]
            ratio = min(VIEW.width() / image.width(), VIEW.height() / image.height()) * self.zoom

            def limit(value, edge):
                return max(-edge, min(value, edge)) if edge > 0 else 0

            pos = self.offset + (delta or P())
            self.offset = P(
                limit(pos.x(), (image.width() * ratio - VIEW.width()) / 2),
                limit(pos.y(), (image.height() * ratio - VIEW.height()) / 2),
            )

    def command(self, w, key, old):
        if key.startswith(("video:", "video0:", "video1:")):
            return self.video_command(w, key)
        if key in ("pause", "new-topic", "keyboard", "menu", "scan"):
            self.pause_videos()
        if key == "new-topic":
            w.typed = ""
            w.popup = "keyboard"
            return "Enter a public topic."
        if key == "refresh-research":
            return self.start(w, self.topic) if self.topic else self.command(w, "new-topic", old)
        if key in ("reset", "restore", "reset layout"):
            self.arrange()
            return "Research layout restored."
        if key in ("read-overview", "explain"):
            rows = self.items("overview")
            if not rows:
                return w.notice("No overview available yet.")
            self.inspect(w, "overview")
            return rows[0].body[:480]
        if key == "last-match":
            if not self.items("matches"):
                return w.notice(
                    "Checking the player log." if self.pending else "No verified appearance available."
                )
            self.inspect(w, "matches")
            row = self.items("matches")[0]
            return "Latest recorded appearance. " + row.title + ". " + row.body
        if key in ("photo-next", "photo-back"):
            index = self.index if old == "reader" and self.focus == "photos" else 0
            return self.inspect(w, "photos", index + (1 if key == "photo-next" else -1))
        if old == "reader":
            if key in ("reader-previous", "reader-next"):
                return self.inspect(w, self.focus, self.index + (1 if key == "reader-next" else -1))
            if key in ("in", "out"):
                self.pinch(1.25 if key == "in" else 0.8)
                w.popup = "reader"
                return "Photo zoom"
            if key == "reader-source":
                w.popup = "reader"
                url = self.reading[self.index].source
                if net._valid_link(url) and url.startswith("https://") and QDesktopServices.openUrl(QUrl(url)):
                    return "Opened source."
                return w.notice("Source unavailable.")
        return None

    def draw(self, w, p):
        plate(p, R(23, 82, 1394, 66), "#417287", "#ee061a28")
        text(p, R(44, 84, 151, 62), "RESEARCH   /", 17, ICE, LEFT, True)
        text(p, R(191, 85, 418, 59), self.topic or "Explore a public topic", 26)
        state = "SEARCHING" if self.pending else ("READY" if any(self.results.values()) else "NO RESULTS")
        text(p, R(607, 89, 111, 52), state if self.topic else "", 14, GOLD, RIGHT, True)
        video_label = "Hide videos" if self.videos and self.show_videos else "Show videos"
        if not self.videos:
            video_label = "No clips" if "videos" in self.results else "Videos"
        for n, (s, k) in enumerate(
            (
                ("New topic", "new-topic"),
                (video_label, "video:show-hide"),
                ("Refresh", "refresh-research"),
                ("Tidy cards", "restore"),
                ("Read aloud", "read-overview"),
            )
        ):
            w.button(p, R(738 + n * 134, 94, 126, 42), s, k, n == 0)
        if not self.topic:
            plate(p, R(306, 284, 828, 304), ICE)
            text(p, R(336, 320, 768, 60), "What would you like to explore?", 31, WHITE, CENTER)
            text(
                p,
                R(326, 395, 788, 46),
                "Say “Research black holes” or “Show photos of Cristiano Ronaldo”.",
                20,
                DIM,
                CENTER,
            )
            w.button(p, R(590, 482, 260, 56), "Enter a topic", "new-topic", True)
            return
        for key in self.order:
            r = self.rects[key]
            if key in self.videos:
                self.videos[key].draw(w, p, key, r, key == self.active_video)
                continue
            photo = key.startswith("photo")
            index = int(key[-1]) if photo else 0
            cards = self.items(key)
            data = cards[index] if index < len(cards) else None
            latest = key == "activity" and self.player_log
            tone = GOLD if latest else ICE
            hover = w.pos is not None and r.contains(w.pos)
            plate(p, r, tone if hover or self.selected == key else "#38798d", "#f2071b2a")
            x, y, width, height = r.getRect()
            name = (
                f"PHOTO    /    {index + 1:02}"
                if photo
                else ("LATEST APPEARANCE   /   ESPN" if latest else LABELS[key])
            )
            text(p, R(x + 17, y + 2, width - 80, 34), name, 15, tone, LEFT, True)
            text(p, R(x + width - 61, y + 2, 44, 34), "≡", 21, DIM, RIGHT)
            w.targets.append((R(r), "research-card:" + key))
            if not data:
                msg = (
                    "Searching…"
                    if self.pending
                    else "No preview available"
                    if photo
                    else "No results from this source"
                )
                if latest and "matches" not in self.pending:
                    msg = "No verified appearance in the available player log"
                text(p, r, msg, 17, DIM, CENTER)
            elif photo:
                picture(p, R(x + 7, y + 38, width - 14, height - 84), self.images[index])
                text(p, R(x + 14, y + height - 44, width - 28, 42), data.title, 15, WHITE)
            else:
                if key == "overview":
                    text(
                        p,
                        R(x + 18, y + 45, width - 36, height - 91),
                        excerpt(data.body, width - 36, height - 91, 18),
                        18,
                        WHITE,
                        wrap=True,
                    )
                else:
                    text(
                        p,
                        R(x + 18, y + 40, width - 36, height - 107),
                        excerpt(data.title, width - 36, height - 107, 21),
                        21,
                        WHITE,
                        wrap=True,
                    )
                    text(p, R(x + 18, y + height - 69, width - 36, 29), data.body, 15, GOLD if latest else DIM)
                text(p, R(x + 18, y + height - 36, width - 177, 30), data.credit, 14, DIM, LEFT, True)
                text(
                    p,
                    R(x + width - 155, y + height - 36, 138, 30),
                    "OPEN   /   " + str(len(cards)),
                    14,
                    ICE,
                    RIGHT,
                    True,
                )

    def reader(self, w, p):
        cards = self.reading
        data = cards[self.index]
        plate(p, R(135, 88, 1170, 707), ICE, "#fc041522")
        text(p, R(163, 98, 826, 52), data.title, 22, WHITE)
        text(p, R(995, 98, 118, 52), f"{self.index + 1:02} / {len(cards):02}", 17, ICE, RIGHT, True)
        w.button(p, R(1141, 103, 132, 42), "Close", "cancel")
        if self.focus == "photos":
            picture(p, VIEW, self.images[self.index], self.zoom, self.offset)
            w.targets.append((VIEW, "reader-pan"))
            w.button(p, R(162, 731, 96, 44), "Zoom −", "out")
            w.button(p, R(266, 731, 96, 44), "Zoom +", "in")
        else:
            text(p, R(179, 178, 1080, 486), data.title + "\n\n" + data.body, 20, WHITE, wrap=True)
        text(p, R(163, 681, 1114, 39), data.credit + "    /    " + urlsplit(data.source).hostname, 16, DIM)
        w.button(p, R(475, 731, 158, 44), "Previous", "reader-previous")
        w.button(p, R(643, 731, 158, 44), "Next", "reader-next")
        w.button(p, R(1070, 731, 205, 44), "Open source", "reader-source", True)
