"""Movable research cards on the Holo Screen. Only the Qt thread touches the board."""

import re
from functools import lru_cache
from urllib.parse import urlsplit

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QUrl
from PyQt6.QtCore import QPointF as P
from PyQt6.QtCore import QRectF as R
from PyQt6.QtGui import QDesktopServices, QFontMetrics, QImageReader

from core import holo_research as net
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
        self.arrange()

    def arrange(self):
        self.rects = {k: R(*v) for k, v in LAYOUT.items()}
        if len(self.images) == 2:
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

    def start(self, w, query):
        subject = net.topic(query)
        if not subject:
            return w.notice("Choose a public topic without private details, links or file paths.")
        w.mode_to("Research")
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
        elif key == "photos":
            good = []
            for card in self.results[key]:
                image = decode(card.image)
                if image is not None:
                    self.images.append(image)
                    good.append(card)
            self.results[key] = tuple(good)
            if not self.selected:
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
        self.focus = key
        self.reading = cards
        self.index = index % len(cards)
        self.zoom = 1
        self.offset = P()
        w.popup = "reader"
        return cards[self.index].title

    def move(self, key, point):
        r = self.rects[key]
        r.moveTo(max(6, min(point.x(), 1434 - r.width())), max(76, min(point.y(), 798 - r.height())))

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
        text(p, R(191, 85, 523, 59), self.topic or "Explore a public topic", 26)
        state = "SEARCHING" if self.pending else ("READY" if any(self.results.values()) else "NO RESULTS")
        text(p, R(703, 89, 118, 52), state if self.topic else "", 14, GOLD, RIGHT, True)
        for n, (s, k) in enumerate(
            (
                ("New topic", "new-topic"),
                ("Refresh", "refresh-research"),
                ("Tidy cards", "restore"),
                ("Read aloud", "read-overview"),
            )
        ):
            w.button(p, R(841 + n * 141, 94, 132, 42), s, k, n == 0)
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
