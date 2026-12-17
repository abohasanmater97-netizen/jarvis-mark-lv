"""Look up exact object names in Poly Haven's public 3D model catalog."""
from __future__ import annotations

import hashlib
from functools import lru_cache
from io import BytesIO
import json
import re
from time import monotonic
from urllib.parse import urlsplit

_API = "https://api.polyhaven.com"
_AGENT = "JARVIS-Mark-LV/1.0 (https://github.com/abohasanmater97-netizen/jarvis-mark-lv; 3D model viewer)"
_MAX_ASSET = 24 * 1024 * 1024


def _download(url, *, deadline, limit):
    import requests

    address = urlsplit(url)
    if address.scheme != "https" or address.netloc not in {"api.polyhaven.com", "dl.polyhaven.org"}:
        raise ValueError("Unexpected model download host.")
    budget = deadline - monotonic()
    if budget <= 0:
        raise TimeoutError("The public model catalog took too long to respond.")
    content = bytearray()
    with requests.get(url, headers={"User-Agent": _AGENT}, timeout=min(budget, 4),
                      allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise OSError(f"The model download returned HTTP {response.status_code}.")
        for block in response.iter_content(chunk_size=64 * 1024):
            content.extend(block)
            if len(content) > limit or monotonic() > deadline:
                raise ValueError("The model download exceeded its size or time limit.")
    return bytes(content)


def _name(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    while words and words[0] in {"a", "an", "the", "realistic", "photorealistic", "detailed", "professional", "3d"}:
        words.pop(0)
    return " ".join(words)


@lru_cache(maxsize=1)
def _catalog():
    return json.loads(_download(f"{_API}/assets?t=models", deadline=monotonic() + 5, limit=4 * 1024 * 1024))


def _asset_file(details, deadline):
    size = details["size"]
    if type(size) is not int or not 0 < size <= _MAX_ASSET:
        raise ValueError("The public model file is too large.")
    body = _download(details["url"], deadline=deadline, limit=size)
    # The catalog publishes MD5 for transport integrity. HTTPS limits the
    # download to the provider hosts above.
    if len(body) != size or hashlib.md5(body, usedforsecurity=False).hexdigest() != details["md5"]:
        raise ValueError("The public model file did not match its catalog checksum.")
    return body


@lru_cache(maxsize=8)
def _model(slug, title):
    import trimesh

    from core.gltf_models import mesh_scene

    deadline = monotonic() + 12
    files = json.loads(_download(f"{_API}/files/{slug}", deadline=deadline, limit=512 * 1024))
    entry = files["gltf"]["1k"]["gltf"]
    included = entry["include"]
    if len(included) > 20 or entry["size"] + sum(file["size"] for file in included.values()) > _MAX_ASSET:
        raise ValueError("The public model package is too large.")
    data = _asset_file(entry, deadline)
    gltf = json.loads(data)
    references = {item["uri"] for group in ("buffers", "images") for item in gltf.get(group, ()) if "uri" in item}
    if not references.issubset(included):
        raise ValueError("The glTF references files outside the catalog package.")
    assets = {filename: _asset_file(included[filename], deadline) for filename in sorted(references)}
    loaded = trimesh.load_scene(BytesIO(data), file_type="gltf", resolver=assets, allow_remote=False, process=False)
    return mesh_scene(loaded, title, source=f"Poly Haven reference · CC0 · polyhaven.com/a/{slug}.")


def catalog_model(subject):
    """Use a named reference only when the name matches without dropping request details."""
    name = _name(str(subject or ""))
    words = name.split()
    if not words or len(words) > 6 or {"with", "without", "shaped", "custom"}.intersection(words):
        return None
    try:
        matches = []
        numbered = []
        for slug, asset in _catalog().items():
            if not re.fullmatch(r"[A-Za-z0-9_]+", slug):
                continue
            title = asset["name"]
            normalized = _name(title)
            if name in {normalized, _name(slug)}:
                matches.append((slug, title))
            stem, _, suffix = normalized.rpartition(" ")
            if name == stem and suffix.isdecimal():
                numbered.append((int(suffix), slug, title))
        if len(matches) == 1:
            return _model(*matches[0])
        if not matches and numbered:
            _, slug, title = min(numbered)
            return _model(slug, title)
    except (ImportError, OSError, RuntimeError, TypeError, ValueError, KeyError, IndexError):
        # The local generator remains available offline or when an asset package changes.
        return None
    return None
