"""Control compatible local displays, lights, speakers, and projectors."""

from __future__ import annotations

import math
import os
import re
import threading
import sys
from urllib.parse import urlsplit

from core import personal_brief
from core.desktop_screen import desktop_displays


ROOMS = {
    "study": (4400, 82, 28, "#d9e7ff"),
    "electronics bench": (5000, 100, 18, "#edf4ff"),
    "cinema": (2600, 18, 42, "#ee9b68"),
    "night": (2200, 12, 12, "#ff8a53"),
}
HA_DOMAINS = {"light", "switch", "media_player", "scene"}


def _settings():
    value = personal_brief.settings().get("device_hub", {})
    return value if isinstance(value, dict) else {}


def _discover_home_assistant():
    from zeroconf import ServiceBrowser, ServiceStateChange, Zeroconf

    found = set()
    ready = threading.Event()

    def on_service(zeroconf, service_type, name, state_change):
        if state_change is ServiceStateChange.Added:
            found.add(name.removesuffix("." + service_type))
            ready.set()

    with Zeroconf() as zeroconf:
        browser = ServiceBrowser(zeroconf, "_home-assistant._tcp.local.", handlers=[on_service])
        try:
            ready.wait(1.5)
        finally:
            browser.cancel()
    return sorted(found)


def _home_assistant(path, *, body=None):
    import requests

    base = str(_settings().get("home_assistant_url") or os.getenv("MARK_LV_HOME_ASSISTANT_URL") or "").rstrip("/")
    token = os.getenv("MARK_LV_HOME_ASSISTANT_TOKEN")
    parsed = urlsplit(base)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.path or parsed.query or not token:
        raise ValueError("A Home Assistant address and access token are needed for those devices.")
    response = requests.request("GET" if body is None else "POST", base + "/api/" + path,
                                headers={"Authorization": f"Bearer {token}"},
                                json=body, timeout=6, allow_redirects=False)
    if response.status_code != 200:
        raise RuntimeError(f"Home Assistant returned HTTP {response.status_code}.")
    return response.json()


def _home_action(parameters):
    entity = str(parameters.get("target") or "").strip()
    domain = entity.partition(".")[0]
    if domain not in HA_DOMAINS or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", entity):
        raise ValueError("Give an exact Home Assistant light, switch, scene, or media-player entity ID.")
    mode = parameters.get("mode", "status")
    if mode == "status":
        return f"{entity} · {_home_assistant('states/' + entity).get('state', 'unknown')}"
    service = {"on": "turn_on", "off": "turn_off", "volume": "volume_set", "light": "turn_on"}.get(mode)
    if service is None or (domain == "scene" and mode != "on"):
        raise ValueError("Choose status, on, or off for this device.")
    body = {"entity_id": entity}
    if mode == "volume":
        if domain != "media_player":
            raise ValueError("Volume requires a media-player entity.")
        body["volume_level"] = _percent(parameters["percent"]) / 100
    if mode == "light":
        if domain != "light":
            raise ValueError("Lighting presets require a light entity.")
        kelvin, percent, _, _ = _room(parameters)
        body.update(color_temp_kelvin=kelvin, brightness_pct=percent)
    _home_assistant(f"services/{domain}/{service}", body=body)
    current = _home_assistant("states/" + entity)
    return f"Home Assistant accepted {mode} for {entity}. Current state · {current.get('state', 'unknown')}."


def _percent(value):
    result = int(value)
    if not 0 <= result <= 100:
        raise ValueError("Use a percentage from 0 to 100.")
    return result


def _projector(parameters):
    from pypjlink import Projector

    settings = _settings()
    host = str(settings.get("projector_host") or os.getenv("MARK_LV_PROJECTOR_HOST") or "")
    if not host:
        raise ValueError("No PJLink projector address is saved. For HDMI projection, use the HUD on the external display.")
    mode = parameters.get("mode", "status")
    with Projector.from_address(host, timeout=4) as projector:
        projector.authenticate(os.getenv("MARK_LV_PROJECTOR_PASSWORD"))
        if mode in {"on", "off"}:
            projector.set_power(mode)
        elif mode == "input":
            source = str(parameters.get("target") or "").lower().split()
            if len(source) != 2 or source[0] not in {"rgb", "video", "digital", "storage", "network"}:
                raise ValueError("Give a PJLink source such as digital 1.")
            port = int(source[1])
            if not 1 <= port <= 9:
                raise ValueError("The PJLink input number must be 1–9.")
            projector.set_input(source[0], port)
        elif mode != "status":
            raise ValueError("Choose projector status, on, off, or input.")
        return f"PJLink projector power · {projector.get_power()}."


def _cast(parameters):
    import pychromecast

    devices, browser = pychromecast.get_chromecasts(timeout=3, tries=1, retry_wait=.25)
    try:
        mode = parameters.get("mode", "list")
        if mode == "list":
            return "Cast devices · " + (", ".join(device.name for device in devices) or "none discovered on the network")
        target = str(parameters.get("target") or "").strip().casefold()
        matches = [device for device in devices if device.name.casefold() == target]
        if len(matches) != 1:
            raise ValueError("Give the exact Cast device name from the device list.")
        device = matches[0]
        device.wait(timeout=5)
        if mode in {"on", "off"}:
            if mode == "off":
                device.quit_app()
            else:
                raise ValueError("Cast targets can report, change volume, or stop casting. Use PJLink for projector power.")
            return f"Stop casting requested for {device.name}."
        if mode == "volume":
            device.set_volume(_percent(parameters["percent"]) / 100)
            return f"Volume change sent to {device.name}."
        if mode == "status":
            status = device.status
            return f"{device.name} · {status.display_name or 'idle'} · volume {round(status.volume_level * 100)}%."
        raise ValueError("Choose Cast list, status, volume, or off to stop a cast.")
    finally:
        pychromecast.discovery.stop_discovery(browser)
        for device in devices:
            device.disconnect(timeout=1)


def _room(parameters):
    name = str(parameters.get("preset") or "study").strip().casefold()
    if name not in ROOMS:
        raise ValueError("Choose Study, Electronics bench, Cinema, or Night.")
    return ROOMS[name]


def _environment(parameters, player):
    from actions.computer_settings import volume_get, volume_set

    kelvin, brightness, volume, color = _room(parameters)
    name = str(parameters.get("preset") or "study").title()
    mode = parameters.get("mode", "preview")
    report = f"{name}\nLighting {kelvin} K at {brightness}%\nPC volume {volume}%\nAccent {color}"
    if mode == "preview":
        if player and getattr(player, "scene_state", None):
            scene, reset = player.scene_state.apply({
                "title": f"{name} Lighting",
                "parts": [{"id": "desk", "label": "Work surface", "x": 0, "y": 0, "z": 0, "width": 4, "depth": 2,
                           "height": .15, "color": "#324759", "detail": f"Suggested room-level PC volume {volume}%."},
                          {"id": "light", "label": "Proposed light", "x": -1, "y": 1, "z": 0, "shape": "sphere",
                           "width": .6, "depth": .6, "height": .6, "color": color,
                           "detail": f"Set a compatible light to {kelvin} K at {brightness}%."}],
                "links": [{"id": "light-desk", "start": "light", "end": "desk", "label": "Work area"}],
            })
            player.show_scene(scene, reset=reset)
        return report
    if mode != "apply":
        raise ValueError("Choose preview or apply for a room preset.")
    results = []
    if parameters.get("target"):
        results.append(_home_action(parameters | {"mode": "light"}))
    volume_set(volume)
    current = volume_get()
    results.append(f"Windows now reports volume {current}%." if current is not None else "Windows volume could not be verified.")
    return report + "\n" + "\n".join(results)


def _acoustics():
    import numpy as np
    import sounddevice

    device = sounddevice.query_devices(kind="input")
    rate = int(device["default_samplerate"])
    with sounddevice.InputStream(samplerate=rate, channels=1, dtype="float32") as stream:
        samples, _ = stream.read(int(rate * 1.25))
    peak = max(1e-6, float(np.abs(samples).max()))
    rms = max(1e-6, math.sqrt(float(np.mean(samples ** 2))))
    return f"{device['name']} · 1.25-second microphone sample · average {20 * math.log10(rms):.1f} dBFS, peak {20 * math.log10(peak):.1f} dBFS."


def device_hub(parameters, player=None):
    action = parameters.get("action", "discover")
    try:
        if action == "holo_screen":
            if not player:
                return "Open the JARVIS dashboard to use Holo Screen."
            target = str(parameters.get("target") or "open").strip()[:120]
            if target == "open" and parameters.get("display"):
                target = f"display {int(parameters['display'])}"
            return player.control_holo_screen(target)
        if action == "pair":
            if not player:
                return "Open the desktop dashboard to pair a phone."
            player.show_phone_pairing()
            return "Scan the dashboard QR from either phone on the same network."
        if action in {"playstation", "phone_link"}:
            if sys.platform != "win32":
                return "This device connection uses a Windows app."
            from actions.open_app import _launch_windows

            name = "PS Remote Play" if action == "playstation" else "Phone Link"
            if _launch_windows(name):
                return f"Opened {name}."
            return f"{name} is unavailable in the Windows Start menu."
        if action in {"hud", "ar_hud", "hud_close", "air_mouse", "touchpad", "air_stop", "boot",
                      "air_practice", "air_calibrate", "air_board"}:
            if not player:
                return "This control is available in the running Windows dashboard."
            default_display = {"hud": 2, "air_mouse": 0, "air_practice": 0, "air_calibrate": 0}.get(action, 1)
            display = int(parameters.get("display") or default_display)
            player.display_tool(action, display)
            if action == "air_board":
                return "Requested the Air Whiteboard. Pinch to draw, open your fingers to lift the pen."
            if action in {"air_practice", "air_calibrate"}:
                return "Requested Air Mouse training. Follow the panel, then say start air mouse to go live."
            if action == "air_mouse" and display == 0:
                return "Requested Air Mouse across all extended displays."
            return f"Requested {action.replace('_', ' ')} in the Windows dashboard."
        if action == "discover":
            import mss

            with mss.mss() as capture:
                screens = desktop_displays(capture)
            lines = [f"Display {n} · {d.region['width']} × {d.region['height']}" +
                     (" · primary" if d.primary else "") for n, d in enumerate(screens, 1)]
            from actions.android_phone import android_phone

            lines.append("Android phones\n" + android_phone({"action": "list"}))
            lines.append("Use Windows Phone Link for supported phone calls and messaging.")
            try:
                lines.append(_cast({"mode": "list"}))
            except Exception as exc:
                lines.append(f"Cast discovery was unavailable ({type(exc).__name__}).")
            if os.getenv("MARK_LV_HOME_ASSISTANT_TOKEN"):
                states = _home_assistant("states")
                lines.extend(f"{item['entity_id']} · {item.get('state', 'unknown')}" for item in states
                             if item.get("entity_id", "").partition(".")[0] in HA_DOMAINS)
            else:
                try:
                    found = _discover_home_assistant()
                    lines.append("Home Assistant · " + (", ".join(found) + " · access token pending"
                                                         if found else "no server discovered"))
                except Exception as exc:
                    lines.append(f"Home Assistant discovery was unavailable ({type(exc).__name__}).")
            if not (_settings().get("projector_host") or os.getenv("MARK_LV_PROJECTOR_HOST")):
                lines.append("PJLink projector address pending.")
            result = "\n".join(lines)
        elif action == "mqtt":
            from core.device_topics import command
            return command(_settings().get("mqtt", {}), parameters.get("target"), parameters.get("mode", "list"))
        elif action == "projector":
            result = _projector(parameters)
        elif action == "home":
            result = _home_action(parameters)
        elif action == "cast":
            result = _cast(parameters)
        elif action in {"environment", "lighting"}:
            result = _environment(parameters, player)
        elif action == "acoustics":
            result = _acoustics()
        else:
            return "Choose a device, display, gesture controller or room preset."
        if player:
            player.show_content("DEVICE HUB", result)
        return result
    except (KeyError, ValueError, RuntimeError) as exc:
        return str(exc)
    except Exception as exc:
        return f"Device operation could not be verified ({type(exc).__name__})."


TOOL = {
    "name": "device_hub",
    "description": (
        "Discover active displays and Cast devices; control a configured PJLink projector or Home Assistant entity; "
        "use mqtt with mode list, on or off only for named MQTT outputs, requiring confirmation. "
        "preview lighting/environment designs or apply on request; sample acoustic microphone levels on request; "
        "open a HUD or desk Camera HUD on a display; turn webcam Air Mouse or Virtual Touchpad on and off. "
        "Use pair to show the phone dashboard QR, or playstation or phone_link to open the matching Windows app. "
        "Only apply hardware changes or open the camera when requested. For a projector connected as a display, "
        "use hud with display=2 or the specified display number. Air Mouse spans all extended displays by "
        "default. Omit display or use 0 for both screens. Supply a positive number only for one screen. "
        "For requests to calibrate Air Mouse use air_calibrate, to test gestures safely use air_practice. "
        "Use air_board to draw on the camera whiteboard and air_stop to close it. "
        "For Holo Screen use action=holo_screen with target=open, close, engineering, engine, simulate, "
        "education, graph, workshop, mission, earth, computer, whiteboard, memory, forma, forma water, "
        "forma schedule, forma training, forma nutrition, forma progress, explain, explode, assemble, "
        "xray, isolate, reset, track, mirror, extrude, scan, pause or resume. Explain reads the indicated part. "
        "Use target='research <public topic>' for photos, videos, research, recent news and football appearances inside Holo Screen. "
        "Use 'play-video <topic>' for inline playback or 'video:pause', 'video:play', 'video:bigger' for the selected clip."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["discover", "pair", "playstation", "phone_link", "hud", "ar_hud", "hud_close", "air_mouse", "touchpad",
                                               "air_stop", "air_practice", "air_calibrate", "air_board", "holo_screen", "boot", "home", "mqtt", "projector", "cast", "environment", "lighting", "acoustics"]},
        "display": {"type": "INTEGER"},
        "target": {"type": "STRING", "description": "Exact device/entity name or a PJLink input such as digital 1."},
        "mode": {"type": "STRING", "enum": ["list", "status", "on", "off", "input", "volume", "preview", "apply", "light"]},
        "percent": {"type": "INTEGER"}, "preset": {"type": "STRING", "enum": list(ROOMS)},
    }, "required": ["action"]},
    "handler": device_hub,
}
