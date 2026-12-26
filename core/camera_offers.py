"""Read-only comparison of advertised prices. No account, cart or checkout."""

from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from textwrap import shorten
from urllib.parse import urlsplit

import requests

STORES = {"USD": "www.impulsecameras.com", "GBP": "www.useddigitalcamerasuk.co.uk"}


@dataclass(frozen=True)
class Offer:
    title: str
    price: Decimal
    link: str
    description: str
    image: bytes


def _image(url):
    try:
        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or parts.netloc != "cdn.shopify.com"
            or not parts.path.startswith("/s/files/")
        ):
            return b""
        with requests.get(
            url, params={"width": 480}, allow_redirects=False, stream=True, timeout=(3, 5)
        ) as response:
            if response.status_code == 200 and response.headers.get("Content-Type", "").split(";")[0] in (
                "image/jpeg",
                "image/webp",
                "image/png",
            ):
                data = bytearray()
                for chunk in response.iter_content(32768):
                    data.extend(chunk)
                    if len(data) > 1_500_000:
                        return b""
                return bytes(data)
    except (requests.RequestException, ValueError):
        pass
    return b""


def compare(currency, ceiling):
    host = STORES[currency]
    params = {
        "q": "mirrorless camera" if currency == "USD" else "digital camera",
        "resources[type]": "product",
        "resources[limit]": 10,
        "resources[options][unavailable_products]": "hide",
    }
    response = requests.get(
        f"https://{host}/search/suggest.json", params=params, timeout=(4, 8), allow_redirects=False
    )
    response.raise_for_status()
    choices = {}
    for entry in response.json()["resources"]["results"]["products"]:
        title = str(entry.get("title") or "").strip()
        handle = str(entry.get("handle") or "")
        try:
            price = Decimal(str(entry.get("price")))
        except InvalidOperation:
            continue
        if (
            not entry.get("available")
            or not price.is_finite()
            or not 0 < price < ceiling
            or not re.fullmatch(r"[\w-]+", handle)
            or "camera" not in title.casefold()
            or re.search(r"\b(?:case|strap|bag|protector|faulty|issue|spares|broken)\b", title, re.IGNORECASE)
        ):
            continue
        clean = re.sub(r"<[^>]*>", " ", str(entry.get("body") or "")[:8000])
        summary = shorten(html.unescape(clean), width=290, placeholder="…")
        choices.setdefault(
            handle,
            (title[:130], price, f"https://{host}/products/{handle}", summary, str(entry.get("image") or "")),
        )
    selected = sorted(choices.values(), key=lambda item: item[1])[:3]
    with ThreadPoolExecutor(max_workers=3) as pool:
        photos = pool.map(_image, [item[-1] for item in selected])
        return [Offer(*item[:-1], image) for item, image in zip(selected, photos)]
