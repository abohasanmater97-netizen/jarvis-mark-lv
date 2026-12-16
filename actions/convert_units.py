"""Quick offline unit conversions inspired by sukeesh/Jarvis's converter skills."""
import math


UNITS = {
    # Aliases, scale to the base unit, offset into the base unit.
    "mm": ("length", 0.001, 0, "mm", "millimeter", "millimetre"),
    "cm": ("length", 0.01, 0, "cm", "centimeter", "centimetre"),
    "m": ("length", 1, 0, "m", "meter", "metre"),
    "km": ("length", 1000, 0, "km", "kilometer", "kilometre"),
    "in": ("length", 0.0254, 0, "in", "inch", "inches"),
    "ft": ("length", 0.3048, 0, "ft", "foot", "feet"),
    "mi": ("length", 1609.344, 0, "mi", "mile"),
    "g": ("mass", 1, 0, "g", "gram"),
    "kg": ("mass", 1000, 0, "kg", "kilogram"),
    "oz": ("mass", 28.349523125, 0, "oz", "ounce"),
    "lb": ("mass", 453.59237, 0, "lb", "pound"),
    "s": ("time", 1, 0, "s", "sec", "second"),
    "min": ("time", 60, 0, "min", "minute"),
    "h": ("time", 3600, 0, "h", "hr", "hour"),
    "°C": ("temperature", 1, 0, "c", "celsius", "centigrade"),
    "°F": ("temperature", 5 / 9, -160 / 9, "f", "fahrenheit"),
    "K": ("temperature", 1, -273.15, "k", "kelvin"),
    "km/h": ("speed", 1 / 3.6, 0, "km/h", "kph", "kmh", "kilometers per hour", "kilometres per hour"),
    "mph": ("speed", 0.44704, 0, "mph", "miles per hour"),
    "m/s": ("speed", 1, 0, "m/s", "meters per second", "metres per second"),
}
ALIASES = {alias: key for key, entry in UNITS.items() for alias in entry[3:]}


def _unit(value):
    name = str(value or "").strip().casefold().replace("°", "")
    name = " ".join(name.split())
    for prefix in ("degrees ", "degree "):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return ALIASES.get(name) or ALIASES.get(name.rstrip("s"))


def convert_units(parameters):
    source = _unit(parameters.get("from_unit"))
    target = _unit(parameters.get("to_unit"))
    try:
        raw = parameters.get("value")
        if isinstance(raw, bool):
            raise ValueError
        value = float(raw)
        if not math.isfinite(value):
            raise ValueError
    except (ValueError, TypeError):
        return "Give a finite number and both units."
    if not source or not target:
        return "Choose compatible length, mass, speed, time, or temperature units."
    kind, source_scale, source_offset, *_ = UNITS[source]
    target_kind, scale, offset, *_ = UNITS[target]
    if kind != target_kind:
        return "Those units measure different things."
    result = (value * source_scale + source_offset - offset) / scale
    if not math.isfinite(result):
        return "That number is too large to convert."
    if result == 0:
        result = 0.0
    return f"{value:.10g} {source} is {result:.10g} {target}."


TOOL = {
    "name": "convert_units",
    "description": "Convert a number between supported length, mass, temperature, speed, or time units. Use this for exact offline conversions, such as miles to kilometres or Fahrenheit to Celsius.",
    "parameters": {"type": "OBJECT", "properties": {
        "value": {"type": "NUMBER"}, "from_unit": {"type": "STRING"}, "to_unit": {"type": "STRING"},
    }, "required": ["value", "from_unit", "to_unit"]},
    "handler": convert_units,
}
