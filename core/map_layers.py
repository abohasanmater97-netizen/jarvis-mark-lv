"""Location history and public geographic data for the dashboard globe."""
from __future__ import annotations

import math
import threading
from functools import lru_cache

import requests

SOURCES = {
    "weather": ("https://api.open-meteo.com/v1/forecast", "temperature_2m,precipitation,wind_speed_10m,wind_direction_10m"),
    "air": ("https://air-quality-api.open-meteo.com/v1/air-quality", "european_aqi,pm2_5,pm10"),
    "terrain": ("https://api.open-meteo.com/v1/elevation", ""),
}


class MapHistory:
    def __init__(self):
        self._past = []
        self._future = []
        self._current = None
        self._lock = threading.Lock()

    def visit(self, place=None, action="update"):
        with self._lock:
            if action == "back" and self._past:
                self._future.append(self._current)
                self._current = self._past.pop()
            elif action == "forward" and self._future:
                self._past.append(self._current)
                self._current = self._future.pop()
            elif place and place != self._current:
                if self._current:
                    self._past.append(self._current)
                    del self._past[:-24]
                self._current = place
                self._future.clear()
            return self._current


@lru_cache(maxsize=64)
def geocode(name):
    city, _, region = name.partition(",")
    if not 2 <= len(city.strip()) <= 70:
        return None
    response = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                            params={"name": city.strip(), "count": 8, "language": "en"}, timeout=5)
    response.raise_for_status()
    matches = response.json().get("results") or []
    if region.strip():
        matches = [item for item in matches if region.strip().casefold() in
                   " ".join(str(item.get(key, "")) for key in ("country", "country_code", "admin1")).casefold()]
    if not matches:
        return None
    hit = matches[0]
    label = ", ".join(value for value in (hit["name"], hit.get("country")) if value)
    return label, float(hit["longitude"]), float(hit["latitude"])


def distance(a, b):
    dlon, dlat = math.radians(b[1] - a[1]), math.radians(b[2] - a[2])
    term = (math.sin(dlat / 2) ** 2 + math.cos(math.radians(a[2])) * math.cos(math.radians(b[2]))
            * math.sin(dlon / 2) ** 2)
    return 12742.02 * math.asin(min(1.0, math.sqrt(term)))


def report(place, layer):
    _, longitude, latitude = place
    url, fields = SOURCES[layer]
    params = {"latitude": round(latitude, 4), "longitude": round(longitude, 4)}
    if fields:
        params |= {"current": fields, "timezone": "auto"}
    response = requests.get(url, params=params, timeout=8)
    response.raise_for_status()
    data = response.json()
    if layer == "terrain":
        return f"Elevation {data['elevation'][0]:g} m · Open-Meteo"
    current = data["current"]
    when = current["time"].replace("T", " ")
    if layer == "air":
        return (f"AQI {current['european_aqi']} · PM2.5 {current['pm2_5']} µg/m³ · "
                f"PM10 {current['pm10']} µg/m³ · {when} local · Open-Meteo/CAMS")
    return (f"{current['temperature_2m']} °C · precipitation {current['precipitation']} mm · "
            f"wind {current['wind_speed_10m']} km/h from {current['wind_direction_10m']}° · {when} local · Open-Meteo")
