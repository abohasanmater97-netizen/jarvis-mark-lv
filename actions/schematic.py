"""Open an explicitly requested local or bundled manufacturer reference."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import urlsplit

import requests

URL = "https://dl.espressif.com/dl/schematics/esp32_devkitc_v4_sch.pdf"
CACHE = Path(__file__).resolve().parent.parent / "memory" / "references"
VENDORS = ("espressif.com", "ti.com", "analog.com", "microchip.com", "st.com", "nxp.com",
           "raspberrypi.com", "arduino.cc", "amd.com", "intel.com", "nvidia.com",
           "samsung.com", "infineon.com", "onsemi.com", "digikey.com", "mouser.com")


def _download(source, path):
    with requests.get(source, timeout=12, stream=True, allow_redirects=False) as response:
        if 300 <= response.status_code < 400:
            raise ValueError("Use the manufacturer's final PDF URL.")
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > 10_000_000:
                raise ValueError("The reference PDF is too large.")
        if not data.startswith(b"%PDF-"):
            raise ValueError("The reference must be a PDF.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def schematic(parameters, player=None):
    if not player:
        return "Open the desktop HUD to see the reference."
    source = str(parameters.get("source", "")).strip().strip('"')
    try:
        if "esp32" in source.casefold() and not source.casefold().endswith(".pdf"):
            path = CACHE / "esp32-devkitc-v4.pdf"
            title = "Espressif ESP32-DevKitC V4 schematic"
            if not path.is_file():
                _download(URL, path)
        elif source.startswith("https://"):
            url = urlsplit(source)
            host = url.hostname or ""
            if (url.username or url.password or url.port not in {None, 443}
                    or not any(host == vendor or host.endswith("." + vendor) for vendor in VENDORS)):
                return "Use a supported manufacturer's direct HTTPS PDF link, or open a local copy of the PDF."
            title = Path(url.path).stem[:100] or "Manufacturer reference"
            path = CACHE / (sha256(source.encode()).hexdigest()[:20] + ".pdf")
            if not path.is_file():
                _download(source, path)
        else:
            path = Path(source).expanduser().resolve()
            title = path.stem
            if path.suffix.casefold() != ".pdf" or not path.is_file():
                return "Provide an existing local PDF path, or ask for the ESP32-DevKitC V4 schematic."
    except (OSError, ValueError, requests.RequestException):
        return "The schematic could not be downloaded or opened."
    player.show_reference(path, title)
    return f"Opened {title} in the dashboard reference panel."


TOOL = {
    "name": "schematic",
    "description": "Open any local PDF, a supported manufacturer's direct HTTPS PDF, or the official ESP32-DevKitC V4 "
                   "schematic beside the active map or 3D model. Use exact schematic part references in the scene to link selection.",
    "parameters": {"type": "OBJECT", "properties": {"source": {"type": "STRING"}}, "required": ["source"]},
    "handler": schematic,
}
