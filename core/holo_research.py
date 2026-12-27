"""On-demand public research for Holo Screen. Network functions run outside Qt."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import requests

from core.visual_brief import (
    _HEADERS,
    _SPACE,
    Asset,
    _api,
    _attribution,
    _nasa_clips,
    _plain,
    _public_topic,
    _thumbnail,
    _valid_link,
    public_images,
    public_sources,
)


@dataclass(frozen=True)
class Card:
    title: str
    body: str
    source: str
    credit: str
    image: bytes = b""


def topic(value):
    if (
        not value
        or value.startswith("/")
        or re.search(r"//|\\|@|www\.|[<>]|\b(?:token|passphrase|password|private)\b", value, re.IGNORECASE)
    ):
        return ""
    return _public_topic(value)


def _session():
    s = requests.Session()
    s.headers.update(_HEADERS)
    return s


def _json(s, url, **params):
    r = s.get(url, params=params, timeout=(3, 5))
    r.raise_for_status()
    return r.json()


def profile(query):
    lang = "ar" if re.search("[\u0600-\u06ff]", query) else "en"
    root = f"https://{lang}.wikipedia.org"
    with _session() as s:
        for _ in range(2):
            reply = _json(
                s,
                root + "/w/api.php",
                action="query",
                format="json",
                formatversion=2,
                generator="search",
                gsrsearch=query,
                gsrinfo="suggestion",
                gsrlimit=1,
                prop="extracts",
                exintro=1,
                explaintext=1,
                exchars=790,
            )
            if "error" in reply:
                continue
            data = reply.get("query", {})
            for page in data.get("pages", []):
                title = page["title"]
                body = _plain(page.get("extract"))
                words = re.findall(r"\w+", query.casefold())
                relevant = any(
                    word.rstrip("s") in (title + " " + body).casefold() for word in words if len(word) > 1
                )
                if body and relevant and "may refer to:" not in body.casefold():
                    return (
                        Card(
                            title,
                            body,
                            root + "/wiki/" + quote(title.replace(" ", "_")),
                            "Wikipedia · CC BY-SA",
                        ),
                    )
            suggestion = topic(data.get("searchinfo", {}).get("suggestion", ""))
            if not suggestion or suggestion == query:
                break
            query = suggestion
    return ()


def _gallery(s, article):
    page = article.source.replace("/wiki/", "/api/rest_v1/page/media-list/")
    items = _json(s, page).get("items", [])
    captions = {}
    for item in items:
        title = item.get("title", "").replace("_", " ")
        if item.get("showInGallery") and re.search(r"\.(?:jpe?g|png|webp)$", title, re.IGNORECASE):
            captions[title] = _plain((item.get("caption") or {}).get("html"))
        if len(captions) >= 8:
            break
    if not captions:
        return
    pages = _api(
        s,
        titles="|".join(captions),
        prop="imageinfo",
        iiprop="url|mime|extmetadata",
        iiurlwidth=500,
        iiextmetadatafilter="Artist|LicenseShortName",
    )
    lookup = {p["title"]: p for p in pages}
    for title, caption in captions.items():
        page = lookup.get(title, {})
        info = (page.get("imageinfo") or [{}])[0]
        asset = _attribution(page, info)
        if not asset:
            continue
        url = info.get("thumburl", "").replace(
            "https://thumb.wikimedia.org/", "https://upload.wikimedia.org/", 1
        )
        try:
            data = _thumbnail(s, url)
        except requests.RequestException:
            continue
        if data:
            yield Card(caption[:175] or asset.title, asset.title, asset.source, asset.credit, data)


def photos(query, article):
    cards = []
    if article:
        try:
            with _session() as s:
                for card in _gallery(s, article):
                    if all(c.image != card.image for c in cards):
                        cards.append(card)
                    if len(cards) == 4:
                        break
        except (requests.RequestException, ValueError, TypeError, KeyError):
            pass
    if len(cards) < 3:
        for a in public_images(query):
            if all(c.image != a.image for c in cards):
                cards.append(Card(a.title, "", a.source, a.credit, a.image))
    return tuple(cards)


def references(query):
    return tuple(
        Card(s.title, s.excerpt, s.url, urlsplit(s.url).hostname.removeprefix("www."))
        for s in public_sources(query)
        if _valid_link(s.url)
        and s.url.startswith("https://")
        and not urlsplit(s.url).hostname.endswith(".wikipedia.org")
    )


def _video_assets(pages):
    """Prefer a streamable WebM transcode to a full-resolution original."""
    clips = []
    for page in pages:
        info = (page.get("videoinfo") or [{}])[0]
        asset = _attribution(page, info)
        if not asset:
            continue
        variants = [
            v
            for v in info.get("derivatives", ())
            if str(v.get("type", "")).startswith("video/webm")
            and _valid_link(v.get("src"), "upload.wikimedia.org")
            and 144 <= v.get("height", 0) <= 720
            and 0 < v.get("width", 0) <= 1280
        ]
        if variants:
            url = min(variants, key=lambda v: abs(v["height"] - 480))["src"]
        elif (
            info.get("mime") in ("video/webm", "video/ogg", "video/mp4")
            and 0 < info.get("size", 0) <= 24_000_000
            and _valid_link(info.get("url"), "upload.wikimedia.org")
        ):
            url = info["url"]
        else:
            continue
        if any(c.video == url for c, _ in clips):
            continue
        thumb = info.get("thumburl", "").replace(
            "https://thumb.wikimedia.org/", "https://upload.wikimedia.org/", 1
        )
        clips.append((replace(asset, video=url), thumb))
        if len(clips) == 2:
            break
    return clips


def videos(query, article=None) -> tuple[Asset, ...]:
    """Resolve public metadata and posters only. Playback opens the stream on demand."""
    clips = []
    if _SPACE.search(query) or re.search(r"\b(?:apollo|eclipse|black hole|milky way)\b", query, re.IGNORECASE):
        try:
            clips = [(a, a.video.rsplit("~", 1)[0] + "~thumb.jpg") for a in _nasa_clips(query)]
        except (requests.RequestException, ValueError, TypeError):
            pass
    with _session() as s:
        fields = {
            "prop": "videoinfo",
            "viprop": "url|size|mime|derivatives|extmetadata",
            "viurlwidth": 500,
            "viextmetadatafilter": "Artist|LicenseShortName",
        }
        if not clips:
            try:
                clips = _video_assets(
                    _api(
                        s,
                        generator="search",
                        gsrnamespace=6,
                        gsrsearch=query + " filetype:video",
                        gsrlimit=5,
                        **fields,
                    )
                )
            except ValueError:
                pass
        if not clips and article:
            media = _json(s, article.source.replace("/wiki/", "/api/rest_v1/page/media-list/"))
            titles = [v["title"] for v in media.get("items", []) if v.get("type") == "video" and v.get("title")]
            if titles:
                clips = _video_assets(_api(s, titles="|".join(titles[:5]), **fields))
        assets = []
        for clip, thumb in clips:
            try:
                clip = replace(clip, image=_thumbnail(s, thumb))
            except requests.RequestException:
                pass
            assets.append(clip)
    return tuple(assets)


def headlines(query):
    with _session() as s:
        r = s.get(
            "https://news.google.com/rss/search",
            params={"q": f'"{query}" when:30d', "hl": "en-GB", "gl": "GB", "ceid": "GB:en"},
            timeout=(3, 5),
        )
        r.raise_for_status()
        root = ElementTree.fromstring(r.content)
    items = []
    now = datetime.now(UTC)
    for row in root.findall("./channel/item"):
        url = row.findtext("link")
        publisher = _plain(row.findtext("source"))
        headline = _plain(row.findtext("title")).removesuffix(" - " + publisher)
        if not headline or not _valid_link(url, "news.google.com"):
            continue
        try:
            stamp = parsedate_to_datetime(row.findtext("pubDate", ""))
            if not 0 <= (now - stamp).days < 31:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        items.append(
            (stamp, Card(headline[:205], stamp.strftime("%d %b %Y") + "  ·  " + publisher, url, "Google News"))
        )
    return tuple(c for _, c in sorted(items, key=lambda pair: pair[0], reverse=True)[:5])


def _name(value):
    return "".join(ch for ch in unicodedata.normalize("NFKD", value.casefold()) if ch.isalnum())


def appearances(log, now):
    """Only player rows with an appearance and a result qualify. Never infer from fixtures."""
    found = {}
    for group in log.get("statistics", []):
        for entry in group.get("events", []):
            event = log.get("events", {}).get(str(entry.get("eventId")), {})
            stats = dict(zip(group.get("names", []), entry.get("stats", [])))
            role = str(stats.get("appearances", ""))
            if role.casefold() not in ("started", "subbed in", "subbed on", "1"):
                continue
            if event.get("gameResult") not in ("W", "L", "D", "T"):
                continue
            try:
                date = datetime.fromisoformat(event["gameDate"])
                if date > now:
                    continue
                teams = [event["team"], event["opponent"]]
                teams.sort(key=lambda t: str(t["id"]) != str(event["homeTeamId"]))
                home, away = [t.get("displayName") or t["abbreviation"] for t in teams]
                score = f"{home}  {event['homeTeamScore']} – {event['awayTeamScore']}  {away}"
            except (ValueError, TypeError, KeyError):
                continue
            link = next(
                (x.get("href") for x in event.get("links", []) if _valid_link(x.get("href"), "www.espn.com")),
                None,
            )
            if not link:
                continue
            details = [date.strftime("%d %b %Y"), event.get("leagueName", ""), role]
            for key, label in (("totalGoals", "goals"), ("goalAssists", "assists")):
                if key in stats:
                    details.append(f"{label} {stats[key]}")
            found[date] = Card(score, "  ·  ".join(filter(None, details)), link, "ESPN · Player log")
    return tuple(found[d] for d in sorted(found, reverse=True))


def football(query):
    with _session() as s:
        base = "https://site.web.api.espn.com/apis/common/v3/"
        results = _json(s, base + "search", query=query, type="player", limit=5)
        ids = {
            str(p["id"])
            for p in results.get("items", [])
            if p.get("sport") == "soccer"
            and _name(p.get("displayName", "")) == _name(query)
            and str(p.get("id", "")).isdigit()
        }
        if len(ids) != 1:
            return ()
        overview = _json(s, base + "sports/soccer/athletes/" + ids.pop() + "/overview")
    return appearances(overview.get("gameLog", {}), datetime.now(UTC))
