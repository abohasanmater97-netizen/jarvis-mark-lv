"""Seal the Gemini credential for the current Windows account. Never log key material."""

import base64
import json
import os
import tempfile
from pathlib import Path

PREFIX = "dpapi:v1:"


def reveal(value):
    if not value or not value.startswith(PREFIX):
        return value or ""
    import win32crypt

    encrypted = base64.b64decode(value[len(PREFIX) :], validate=True)
    return win32crypt.CryptUnprotectData(encrypted, None, None, None, 1)[1].decode("utf-8")


def protect(value):
    if not value or os.name != "nt":
        return value
    import win32crypt

    blob = win32crypt.CryptProtectData(value.encode(), "JARVIS Gemini", None, None, None, 1)
    sealed = PREFIX + base64.b64encode(blob).decode("ascii")
    if reveal(sealed) != value:
        raise ValueError("Could not verify the Windows credential")
    return sealed


def update(path, key=None, **fields):
    """Migrate on startup or save a new key. Leave the original intact on failure."""
    path = Path(path)
    original = path.read_bytes() if path.exists() else None
    data = json.loads(original) if original else {}
    if key is None:
        key = data.get("gemini_api_key")
        if not key or key.startswith(PREFIX) or os.name != "nt":
            return False
    data.update(fields)
    data["gemini_api_key"] = protect(key.strip())
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        name.write_text(json.dumps(data, indent=4), encoding="utf-8")
        if (path.read_bytes() if path.exists() else None) != original:
            raise RuntimeError("Configuration changed during credential update")
        os.replace(name, path)
        return True
    finally:
        name.unlink(missing_ok=True)
