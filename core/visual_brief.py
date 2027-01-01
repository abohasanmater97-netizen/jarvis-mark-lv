"""Collect an answer, attributed media and public source excerpts for the dashboard."""

from __future__ import annotations

import html
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from queue import Empty, Queue
from textwrap import shorten
from urllib.parse import quote, unquote, urlsplit

import requests

from memory.config_manager import get_auto_stage, get_visual_brief_enabled, save_auto_stage, save_visual_brief_enabled

_COMMONS = "https://commons.wikimedia.org/w/api.php"
_MEDIA_HOST = "upload.wikimedia.org"
_NASA_MEDIA_HOST = "images-assets.nasa.gov"
_HEADERS = {"User-Agent": "JARVIS-Visual-Briefing/1.0 (personal desktop assistant; Mark-LV)"}
_BOT_NAME = re.compile(r"^(?:(?:hey\s+)?jarvis|(?:يا )?جار[فڤ]يس)[ ،,:]+", re.IGNORECASE)
_ACTION = re.compile(
    r"^(?:(?:please|can you|could you|would you)\s+)*(?:open|close|run|start|stop|watch|play|turn|send|"
    r"write|type|call|record|delete|save|remind|create|build|move|click|mute|install|schedule|"
    r"project|connect|show (?:me )?(?:my|the current|a 3d|a map|the hud)|what (?:did the (?:caller|last caller)|is on|are my)|"
    r"what's (?:on|in) my)\b", re.IGNORECASE,
)
_INFORMATION = re.compile(
    r"^(?:(?:please|can you|could you|would you)\s+)*(?:what|when|where|which|who|why|how|"
    r"explain|describe|compare|define|research|find information|search|tell me about|give me an overview|show me (?:photos|pictures|images|videos)|مين|من هو|من هي|احكيلي عن|"
    r"is|are|does|do|شو|ما|ماذا|كيف|لماذا|اشرح|قارن|ابحث)\b", re.IGNORECASE,
)
_PERSONAL = re.compile(
    r"\b(?:my|mine|our|ours|private|password|passcode|credential|school account|access token|"
    r"call notes|screen capture|i|me|myself|inbox|clipboard|api[ _-]?key|secret|login|otp|"
    r"local files?|user profile|saved tasks|last conversation)\b|(?:https?://|[A-Z]:[\\/]|[\w.+-]+@\w+\.|\.(?:pdf|docx|xlsx|csv)\b|"
    r"\+?\d[\d ()-]{7,}\d)|(?:شاشتي|حسابي|بريدي|هاتفي|رقمي|ملفاتي|مهامي|عني|اسمي|كلمة السر|مشروعي)",
    re.IGNORECASE,
)
_QUESTION_PREFIX = re.compile(
    r"^(?:(?:please|can you|could you|would you)\s+)*(?:search (?:the web )?for|tell me about|"
    r"show me (?:photos|images|pictures|videos)(?: and (?:photos|images|pictures|videos))? (?:of|about)|"
    r"what do we know about|who (?:is|was|are|were)|give me an overview of|explain(?: to me)?|describe|define|research|what (?:is|are)|"
    r"what(?:'|’)s|what causes|how (?:do|does|did|is|are)|why (?:do|does|is|are)|where (?:is|are)|"
    r"اشرح(?: لي)?|ما (?:هو|هي)|شو (?:هو|هي)|ابحث عن|من (?:هو|هي)|مين(?: هو| هي)?|احكيلي عن)\s+", re.IGNORECASE,
)
_SPACE = re.compile(
    r"\b(?:nasa|space|solar|spacecraft|shuttle|rocket|astronaut|planet|planetary|moon|lunar|"
    r"mars|jupiter|saturn|venus|aurora|northern lights|southern lights|iss|hubble|webb|"
    r"perseverance|asteroid|comet|galaxy|galaxies)\b", re.IGNORECASE,
)


@dataclass(frozen=True)
class Source:
    title: str
    excerpt: str
    url: str


@dataclass(frozen=True)
class Asset:
    title: str
    credit: str
    source: str
    image: bytes = b""
    video: str = ""


@dataclass(frozen=True)
class Brief:
    number: int
    title: str
    summary: tuple[str, ...]
    sources: tuple[Source, ...] = ()
    images: tuple[Asset, ...] = ()
    clips: tuple[Asset, ...] = ()
    status: str = ""
    alongside: bool = False
    answer: str = ""
    topic: str = ""
    timestamp: float = field(default_factory=time.time)
    pending: tuple[str, ...] = ()
    cached: bool = False
    refresh_of: int | None = None
    home: bool = False

    def note(self):
        """Keep references even when the answer exceeds the organizer's note limit."""
        links = list(dict.fromkeys(item.url for item in self.sources))
        references = "\n".join(url for url in links if len(url) <= 500)
        footer = "\n\nSources\n" + references if references else ""
        body = self.answer or "\n\n".join(self.summary) or "\n\n".join(s.excerpt for s in self.sources)
        if not body:
            body = "\n".join(dict.fromkeys(item.source for item in (*self.images, *self.clips)))
        budget = 4000 - len(footer)
        return (body if len(body) <= budget else body[:budget - 1] + "…") + footer


def _plain(value):
    cleaned = re.sub(r"<[^>]{1,350}>", "", str(value or ""))
    return " ".join(html.unescape(cleaned).split())


def _question(text):
    return _BOT_NAME.sub("", str(text or "").strip(), count=1).strip()


def information_request(text):
    query = _question(text)
    if len(query) < 9 or query.startswith("/") or _ACTION.match(query):
        return False
    return bool(_INFORMATION.match(query) or (len(query) >= 14 and query.endswith(("?", "؟"))))


def _public_topic(text):
    from core.display_context import command as display_command

    query = _question(text)
    if display_command(query):
        return ""
    if not query or len(query) > 200:
        return ""
    query = _QUESTION_PREFIX.sub("", query, count=1).strip(" ?؟.!،")
    query = re.sub(r"\s+(?:please|and show me (?:pictures|images|videos?)(?: of it)?)$", "", query, flags=re.IGNORECASE)
    if _PERSONAL.search(query):
        return ""
    if re.match(r"^how (?:do|does) ", _question(text), re.I):
        query = re.sub(r"\s+(?:work|function)$", "", query, flags=re.I)
    query = re.sub(r"^(?:a|an|the)\s+", "", query, flags=re.IGNORECASE)
    return " ".join(query.split()[:16])[:128]


# Require a research intent, not just a transcriber's question mark.
_SKIP_STAGE = re.compile(
    r"\b(?:you|your|we|us|it|this|that|here|there|now|today|tomorrow|yesterday|"
    r"forma|froma|former schedule|inbox|mail|emails?|messages?|calendar|schedule|homework|"
    r"calls?|calling|called|caller|contacts?|notifications?|reminders?|whatsapp|clipboard|desktop|webcam|screens?|"
    r"tasks?|needs attention|situation report|project priorities|أولوياتي|اولوياتي|انتباهي|current time|time is it|what time|date is it|phone number|address|"
    r"sign in|log in|passphrase|verification code|token|jarvis|stage|briefing|holo screen|"
    r"أنت|انت|إنت|أنا|انا|اليوم|الساعة|عندي|علي|جدولي|فورما|رسائلي|شغلي|جهازي)\b"
    r"|[\w.-]+\.(?:com|net|org|edu|gov|io|co\.uk)\b|(?:\d{1,3}\.){3}\d{1,3}|[\\/=@]",
    re.IGNORECASE,
)


def auto_stage_topic(question):
    from core.personal_memory import sensitive

    query = _question(question)
    if not information_request(query) or not _INFORMATION.match(query) or sensitive(query):
        return ""
    topic = _public_topic(query)
    if not topic or _SKIP_STAGE.search(topic) or not re.search(r"[^\W\d_]", topic):
        return ""
    return topic


def _summary(text):
    text = re.sub(r"\[([^\]]{1,150})\]\(https?://[^)]+\)", r"\1", str(text or "")[:4000])
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[\x60*#]", "", text)
    summaries = []
    for paragraph in re.split(r"\n+", text):
        line = re.sub(r"^\s*(?:[-•]|\d+[.)])\s+", "", paragraph).strip()
        if not line:
            continue
        sentences = re.split(r"(?<=[.!?؟])\s+(?=[A-ZÀ-ÖØ-Þ\u0600-\u06ff])", line)
        block = ""
        for sentence in sentences:
            if block and len(block) + len(sentence) > 290:
                summaries.append(_plain(block)[:420])
                block = ""
            block = (block + " " + sentence).strip()
        if block:
            summaries.append(_plain(block)[:420])
    return tuple(dict.fromkeys(summaries))[:4]


def substantive_answer(text):
    answer = str(text or "").strip().casefold()
    if not answer:
        return False
    return not (len(answer) < 140 and answer.startswith(
        ("i'll look", "i’ll look", "let me check", "let me look", "i'll search", "i’m checking", "i'm checking")
    ))


def _valid_link(value, host=None):
    try:
        url = urlsplit(str(value or ""))
    except ValueError:
        return False
    return bool(url.scheme in ({"https"} if host else {"https", "http"})
                and url.hostname and not url.username and not url.password
                and (host is None or url.hostname == host))


def _api(session, **parameters):
    response = session.get(_COMMONS, params={"action": "query", "format": "json", "formatversion": 2, **parameters},
                           timeout=(3.5, 6))
    response.raise_for_status()
    result = response.json()
    if "error" in result:
        raise ValueError("Wikimedia search is unavailable.")
    pages = result.get("query", {}).get("pages", [])
    return sorted(pages, key=lambda page: page.get("index", 99))


def _attribution(page, info):
    title = _plain(page["title"].removeprefix("File:").rsplit(".", 1)[0].replace("_", " "))[:155]
    metadata = info.get("extmetadata", {})
    credit = _plain(metadata.get("Artist", {}).get("value"))[:105]
    licence = _plain(metadata.get("LicenseShortName", {}).get("value"))[:65]
    if not licence:
        return None
    url = info.get("descriptionurl")
    if not _valid_link(url, "commons.wikimedia.org"):
        url = "https://commons.wikimedia.org/wiki/" + quote(page["title"].replace(" ", "_"), safe=":")
    return Asset(title, " · ".join(filter(None, (credit, licence))), url)


def _thumbnail(session, url):
    if not _valid_link(url):
        return b""
    host = urlsplit(url).hostname
    trusted_preview = host == "external-content.duckduckgo.com" or re.fullmatch(r"tse?[1-4]\.mm\.bing\.net", host)
    if not _valid_link(url, host) or (host not in {_MEDIA_HOST, _NASA_MEDIA_HOST} and not trusted_preview):
        return b""
    with session.get(url, timeout=(3, 6), stream=True, allow_redirects=False) as response:
        mime = response.headers.get("Content-Type", "").lower().split(";")[0]
        if response.status_code != 200 or mime not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
            return b""
        data = bytearray()
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data) > 1_500_000:
                return b""
        return bytes(data)


def public_images(query):
    images = []
    with requests.Session() as session:
        session.headers.update(_HEADERS)
        if _SPACE.search(query):
            try:
                for item in _nasa_results(session, query, "image"):
                    urls = (_nasa_url(link.get("href")) for link in item.get("links", []) if link.get("rel") == "preview")
                    preview = next((url for url in urls if url), "")
                    image = _thumbnail(session, preview)
                    asset = _nasa_asset(item)
                    if image and asset:
                        images.append(replace(asset, image=image))
                    if len(images) >= 2:
                        return tuple(images)
            except (requests.RequestException, ValueError, TypeError):
                pass
        try:
            pages = _api(session, generator="search", gsrnamespace=6, gsrlimit=5,
                         gsrsearch=query + " filetype:bitmap", prop="imageinfo", iiprop="url|mime|extmetadata",
                         iiurlwidth=500)
        except (requests.RequestException, ValueError):
            pages = []
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            asset = _attribution(page, info)
            if asset is None:
                continue
            try:
                picture = _thumbnail(session, info.get("thumburl"))
            except requests.RequestException:
                continue
            if picture and all(item.image != picture for item in images):
                images.append(replace(asset, image=picture))
            if len(images) == 2:
                break
        if len(images) < 2:
            from actions.web_search import _get_ddgs

            try:
                with _get_ddgs()(timeout=6) as lookup:
                    for hit in lookup.images(query, max_results=5):
                        source = hit.get("url")
                        title = _plain(hit.get("title"))[:150]
                        if not title or not _valid_link(source):
                            continue
                        try:
                            preview = _thumbnail(session, hit.get("thumbnail"))
                        except requests.RequestException:
                            continue
                        if preview and all(item.source != source and item.image != preview for item in images):
                            host = urlsplit(source).hostname.removeprefix("www.")
                            images.append(Asset(title, f"Search preview · {host}", source, preview))
                        if len(images) >= 2:
                            break
            except Exception:
                pass
    return tuple(images)


def _nasa_results(session, query, kind):
    match = _SPACE.search(query)
    aurora = query.casefold() in ("northern lights", "southern lights", "aurora borealis", "aurora australis", "aurora")
    if aurora:
        pole = "australis" if query.casefold() in ("southern lights", "aurora australis") else "borealis"
        terms = ("aurora " + pole, "aurora") if kind == "image" else ("aurora", query)
    else:
        terms = dict.fromkeys((query, match.group(0).casefold() if match else query))
    for term in terms:
        search = session.get("https://images-api.nasa.gov/search",
                             params={"q": term, "media_type": kind, "page_size": 16}, timeout=(3, 5))
        search.raise_for_status()
        items = search.json().get("collection", {}).get("items", [])
        if items:
            def score(item):
                data = (item.get("data") or [{}])[0]
                title = str(data.get("title", "")).casefold()
                description = str(data.get("description", "")).casefold()
                words = set(re.findall(r"\w{3,}", term.casefold()))
                return (term.casefold() in title, sum(word in title for word in words),
                        term.casefold() in description)
            if aurora:
                items = [item for item in items if not re.search(
                    r"\b(?:saturn|jupiter|mars|uranus|neptune|titan)\b",
                    (item.get("data") or [{}])[0].get("title", ""), re.I)]
            ranked = sorted(items, key=score, reverse=True)
            if ranked:
                return ranked[:5]
    return []


def _nasa_url(url):
    if not isinstance(url, str):
        return ""
    # NASA's asset manifest may advertise HTTP for its HTTPS media host.
    url = url.replace("http://images-assets.nasa.gov/", "https://images-assets.nasa.gov/", 1)
    return url if _valid_link(url, _NASA_MEDIA_HOST) else ""


def _nasa_asset(item):
    metadata = (item.get("data") or [{}])[0]
    ident = metadata.get("nasa_id")
    if not ident:
        return None
    author = _plain(metadata.get("photographer") or metadata.get("secondary_creator"))[:95]
    credit = " · ".join(filter(None, (author, "NASA Image and Video Library")))
    return Asset(_plain(metadata.get("title"))[:155], credit, "https://images.nasa.gov/details/" + quote(ident, safe=""))


def _nasa_clips(query):
    clips = []
    with requests.Session() as session:
        session.headers.update(_HEADERS)
        for item in _nasa_results(session, query, "video"):
            asset = _nasa_asset(item)
            manifest = _nasa_url(item.get("href"))
            if not asset or not manifest:
                continue
            try:
                response = session.get(manifest, timeout=(3, 5), allow_redirects=False)
                if response.status_code != 200:
                    continue
                variants = [safe for url in response.json() if (safe := _nasa_url(url))]
            except (requests.RequestException, ValueError):
                continue
            clip = next((url for suffix in ("~preview.mp4", "~small.mp4")
                         for url in variants if urlsplit(url).path.casefold().endswith(suffix)), "")
            if clip:
                clips.append(replace(asset, video=clip))
            if len(clips) == 2:
                break
    return tuple(clips)


def public_clips(query):
    if _SPACE.search(query):
        try:
            space_clips = _nasa_clips(query)
        except (requests.RequestException, ValueError, TypeError):
            space_clips = ()
        if space_clips:
            return space_clips
    clips = []
    with requests.Session() as session:
        session.headers.update(_HEADERS)
        fields = {"prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"}
        try:
            pages = _api(session, generator="search", gsrnamespace=6, gsrlimit=4,
                         gsrsearch=query + " filetype:video", **fields)
        except (requests.RequestException, ValueError):
            pages = []
        if not pages:
            from actions.web_search import _get_ddgs

            try:
                with _get_ddgs()(timeout=6) as lookup:
                    hits = lookup.text(f"{query} site:commons.wikimedia.org/wiki/File: webm", max_results=6)
            except Exception:
                hits = []
            titles = []
            for hit in hits:
                href = hit.get("href")
                if _valid_link(href, "commons.wikimedia.org"):
                    path = unquote(urlsplit(href).path)
                    if path.startswith("/wiki/File:") and path.lower().endswith((".webm", ".ogv", ".mp4")):
                        titles.append(path.removeprefix("/wiki/").replace("|", ""))
            if titles:
                pages = _api(session, titles="|".join(dict.fromkeys(titles)), **fields)
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("url")
            # Commons labels Ogg video as application/ogg. Only accept .ogv, never generic audio.
            ogv = info.get("mime") == "application/ogg" and page.get("title", "").lower().endswith(".ogv")
            if (not ogv and info.get("mime") not in {"video/webm", "video/ogg", "video/mp4"}) or not _valid_link(url, _MEDIA_HOST):
                continue
            asset = _attribution(page, info)
            if asset is None:
                continue
            if 0 < info.get("size", 0) <= 24_000_000:
                clips.append(replace(asset, video=url))
            elif not clips:
                # Limit derivative lookups. The full file can be much larger than the preview.
                try:
                    videos = _api(session, titles=page["title"], prop="videoinfo", viprop="derivatives")
                    variants = next(iter(videos), {}).get("videoinfo", [{}])[0].get("derivatives", [])
                    candidate = next((item["src"] for item in variants
                                      if str(item.get("type", "")).startswith("video/webm")
                                      and isinstance(item.get("width"), int) and 240 <= item["width"] <= 640
                                      and _valid_link(item.get("src"), _MEDIA_HOST)), "")
                    if candidate:
                        clips.append(replace(asset, video=candidate))
                except (requests.RequestException, ValueError, IndexError):
                    continue
            if len(clips) == 2:
                break
    return tuple(clips)


def public_sources(query):
    from actions.web_search import _get_ddgs

    sources = []
    hosts = set()
    words = set(re.findall(r"[\w]{3,}", query.casefold())) - {"and", "the", "about", "what", "does", "how"}
    with _get_ddgs()(timeout=6) as lookup:
        for term in (query, query + " overview"):
            try:
                hits = lookup.text(term, max_results=7)
            except Exception:
                hits = []
            for hit in hits:
                url = str(hit.get("href", ""))
                title, excerpt = _plain(hit.get("title")), _plain(hit.get("body"))
                subject = f"{title} {excerpt}".casefold()
                if (not _valid_link(url) or not title or not excerpt or "may refer to:" in excerpt.casefold()
                        or (words and not any(word in subject for word in words))):
                    continue
                host = urlsplit(url).hostname.removeprefix("www.")
                if host in hosts:
                    continue
                hosts.add(host)
                sources.append(Source(shorten(title, width=145, placeholder="…"),
                                      shorten(excerpt, width=240, placeholder="…"), url))
            if len(sources) >= 4:
                break
    def relevance(source):
        host = urlsplit(source.url).hostname
        coverage = sum(word in (source.title + " " + source.excerpt).casefold() for word in words)
        return coverage, host.endswith((".gov", ".edu", ".ac.uk", ".gov.uk")), query.casefold() in source.title.casefold()
    return tuple(sorted(sources, key=relevance, reverse=True)[:4])


class VisualBriefs:
    """Publish immediately, then enrich the latest briefing without blocking the assistant."""

    def __init__(self, publish):
        self._send = publish
        self._stage = False
        self._auto_stage = get_auto_stage()
        self._opening = None
        self._automatic = False
        self._stream = None
        self._latest = None
        self._lock = threading.RLock()
        self._work = threading.Condition(self._lock)
        self._revision = 0
        self._last_reset = 0
        self._pending = None
        self._worker = None
        self._closed = False
        self._cache = OrderedDict()
        self._slots = threading.BoundedSemaphore(9)
        self._enabled = bool(get_visual_brief_enabled())

    @property
    def enabled(self):
        with self._lock:
            return self._enabled or self._stage

    @property
    def revision(self):
        with self._lock:
            return self._revision

    def configure_stage(self, enabled):
        with self._lock:
            save_auto_stage(enabled)
            self._auto_stage = enabled
            if not enabled and self._opening is not None:
                self.invalidate()

    def begin_stage(self, question, revision):
        """Queue media before generating speech. Late chunks cannot reopen a dismissed turn."""
        question = _question(question)
        with self._lock:
            if (self._closed or not (self._auto_stage or self._stage) or revision != self._revision
                    or not auto_stage_topic(question)):
                return False
            return self.present(question, revision=revision, _starting=True)

    def take_open(self, number):
        """Only the first delivery of this turn may raise the window."""
        with self._lock:
            if self._opening != number or number != self._revision:
                return False
            self._opening = None
            self._automatic = True
            return True

    def can_preview(self, question, revision):
        with self._lock:
            if self._automatic:
                return self._stream == (_question(question), revision)
            return self._stage and (revision == self._revision or self._stream == (_question(question), revision))

    def stage(self, active):
        """A presentation can use public briefings without changing startup preferences."""
        with self._lock:
            self._stage = active
            if not active:
                if self._automatic or not self._enabled:
                    self.invalidate()
                self._automatic = False

    def latest_for(self, number):
        # A worker's queued media signal may arrive after the final voice transcript.
        with self._lock:
            if self._latest and self._latest.number == number == self._revision:
                return self._latest

    def _publish(self, brief):
        if self._stream and self._latest and brief.number == self._latest.number:
            brief = replace(brief, answer=self._latest.answer, summary=self._latest.summary)
        self._latest = brief
        self._send(brief)

    def narrate(self, question, answer, revision):
        """Start public media once, after the input transcript is complete."""
        question = _question(question)
        with self._lock:
            if (not self._stage or self._closed or not _public_topic(question)
                    or not information_request(question) or not substantive_answer(answer)):
                return
            if self._stream == (question, revision):
                self._latest = replace(self._latest, answer=answer, summary=_summary(answer))
            elif revision == self._revision and len(answer) >= 25:
                if self.present(question, answer, revision=revision):
                    self._stream = (question, revision)

    def configure(self, enabled):
        with self._lock:
            save_visual_brief_enabled(enabled)
            self._enabled = enabled
            if not enabled:
                self.configure_stage(False)
                self._automatic = False
                self._stage = False
                self.invalidate()

    def invalidate(self, *, artifact=False):
        with self._lock:
            self._opening = self._stream = self._latest = None
            self._revision += 1
            if not artifact:
                self._last_reset = self._revision
            self._pending = None

    def shutdown(self):
        with self._lock:
            self.invalidate()
            self._closed = True
            self._cache.clear()
            self._work.notify_all()

    def refresh(self, brief):
        if not brief.topic:
            return False
        return self.present(brief.title, brief.answer, manual=True, refresh=brief)

    def open_panel(self):
        """Opening the panel alone never starts a search or camera."""
        with self._lock:
            if self._closed:
                return False
            self.invalidate()
            self._publish(Brief(self._revision, "What would you like to explore?", (), home=True,
                                status="Enter a public topic above or choose one below."))
            return True

    def present(self, question, answer="", *, revision=None, manual=False, refresh=None, _starting=False):
        question = _question(question)
        answer = str(answer or "").strip()
        summary = _summary(answer)
        if not question or (not manual and not _starting and (not summary or not information_request(question))):
            return False
        if not manual and answer.casefold().startswith(
            ("the request failed", "ollama http error", "unknown command", "i didn't hear any speech")
        ):
            return False
        topic = refresh.topic if refresh else _public_topic(question)
        with self._lock:
            stale = revision is not None and revision < self._last_reset
            if not manual and self._stream == (question, revision) and not self._closed:
                self._latest = replace(self._latest, summary=summary, answer=answer)
                self._send(self._latest)
                return True
            # Auto-open is consent for the matching public turn only. An open window
            # must not widen which subsequent questions are sent to media providers.
            if self._automatic and not manual and not _starting and not auto_stage_topic(question):
                return False
            if self._closed or (not _starting and not manual and not self._enabled and not (self._stage and topic)) or stale:
                return False
            alongside = refresh.alongside if refresh else revision is not None and revision != self._revision
            self.invalidate()
            if _starting:
                self._stream = (question, revision)
                if not self._stage:
                    self._opening = self._revision
            title = question.strip()[:120]
            status = "" if topic else "Private briefing · No web lookup"
            if not topic and not summary:
                status = "Ask a question here for a briefing with your local context."
            initial = Brief(self._revision, title, summary, status=status, alongside=alongside, answer=answer,
                            topic=topic, refresh_of=refresh.number if refresh else None)
            key = topic.casefold()
            if topic and not refresh and key in self._cache:
                saved, timestamp, fields = self._cache[key]
                if time.monotonic() - saved < 300:
                    self._cache.move_to_end(key)
                    self._publish(replace(initial, **fields, timestamp=timestamp, cached=True))
                    return True
            if topic:
                initial = replace(initial, pending=("sources", "images", "clips"))
            self._publish(initial)
            if topic:
                self._pending = (initial, topic)
                if self._worker is None:
                    self._worker = threading.Thread(target=self._run, name="visual-brief", daemon=True)
                    self._worker.start()
                self._work.notify()
            return True

    def _run(self):
        while True:
            with self._work:
                self._work.wait_for(lambda: self._pending is not None or self._closed)
                if self._closed:
                    return
                brief, topic = self._pending
                self._pending = None
            results = Queue()

            def fetch(field, find, search_topic=topic, output=results, number=brief.number):
                try:
                    # Recheck the revision after waiting for a free network slot.
                    while number == self.revision:
                        if self._slots.acquire(timeout=.15):
                            try:
                                if number != self.revision:
                                    return
                                value = find(search_topic)
                            finally:
                                self._slots.release()
                            break
                    else:
                        return
                except Exception:
                    value = None
                output.put((field, value))

            lookups = (("sources", public_sources), ("images", public_images), ("clips", public_clips))
            for field, find in lookups:
                threading.Thread(target=fetch, args=(field, find), name=f"brief-{field}", daemon=True).start()
            fields = {}
            deadline = time.monotonic() + 23
            remaining = list(brief.pending)
            while remaining and time.monotonic() < deadline and self.revision == brief.number:
                try:
                    field, value = results.get(timeout=.1)
                except Empty:
                    if self._closed:
                        return
                    continue
                remaining.remove(field)
                if value:
                    fields[field] = tuple(value)
                with self._lock:
                    if remaining and brief.number == self._revision and not self._closed:
                        self._publish(replace(brief, **fields, pending=tuple(remaining)))
            with self._lock:
                if brief.number == self._revision and not self._closed:
                    if not remaining and fields.get("sources"):
                        key = topic.casefold()
                        self._cache[key] = time.monotonic(), brief.timestamp, fields
                        self._cache.move_to_end(key)
                        while len(self._cache) > 8:
                            self._cache.popitem(last=False)
                    status = "" if fields.get("sources") else "No public excerpts found. Try Refresh or a shorter topic."
                    self._publish(replace(brief, **fields, pending=(), status=status))
