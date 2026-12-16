"""Locally bundled engineering meshes with component-level attribution."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

ASSETS = {
    "kicad-usb-micro": "KiCad · Molex 47346-0001",
    "kicad-esp32-wroom": "KiCad · ESP32-WROOM-32",
    "kicad-qfn-28": "KiCad · 28-pin QFN package",
    "framework-expansion-card": "Framework · threaded-insert enclosure",
}
_PATH = Path(__file__).with_name("assets") / "reference_meshes"


@lru_cache(maxsize=len(ASSETS))
def asset_geometry(name):
    if name not in ASSETS:
        raise ValueError("Unknown engineering reference.")
    with np.load(_PATH / f"{name}.npz", allow_pickle=False) as raw:
        return raw["points"], raw["faces"], raw["colors"], raw["millimetres"]
