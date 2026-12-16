def globe(parameters, player=None):
    if player is None:
        return "Open the desktop HUD to use the globe."
    import requests
    from core.globe import Marker, geography, marker_update, place_key
    from core.map_layers import SOURCES, distance, geocode, report

    place = str(parameters.get("place") or "").strip()
    places = geography()[2]
    found = places.get(place_key(place)) if place else None
    try:
        markers, remove = marker_update(parameters)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        return f"Invalid map data: {exc}"
    if place and not found:
        try:
            found = geocode(place)
        except (requests.RequestException, TypeError, KeyError, ValueError):
            pass
        if not found:
            return f"The map could not find {place}. Try a city and country, or a marker by coordinates."
    action = parameters.get("operation", "update")
    focus = player.map_history.visit(found, action)
    layer = parameters.get("layer")
    destination = str(parameters.get("destination") or "").strip()
    detail = ""
    if focus and layer in SOURCES:
        try:
            detail = report(focus, layer)
        except (requests.RequestException, ValueError, TypeError, KeyError, IndexError):
            detail = f"{layer.capitalize()} data is currently unavailable."
    if focus and destination:
        other = places.get(place_key(destination))
        if not other:
            return f"{destination} is outside the map's offline index."
        trip = f"{distance(focus, other):,.0f} km straight-line distance to {other[0]}"
        detail = " · ".join(filter(None, (detail, trip)))
        markers["comparison-destination"] = Marker("comparison-destination", *other, trip)
    display = (*focus, detail) if focus and (found or detail or action in {"back", "forward"}) else None
    player.show_globe(display, markers=markers, remove=remove, replace=action == "replace")
    result = f"Showing {focus[0]} on the 3D globe." if focus else "Opened the 3D globe."
    if detail:
        result += " " + detail + "."
    if markers:
        result += f" Updated {len(markers)} map markers."
    return result


TOOL = {
    "name": "globe",
    "description": (
        "Show a geographic globe centered on a country or major city. Add or update pins with stable IDs, "
        "labels, true WGS84 coordinates and details. For follow-ups, supply only changed markers. "
        "Switch cities while preserving the workspace, or use back/forward. Weather, air quality and terrain elevation "
        "are live layers for the focused location. Supply destination for a straight-line comparison. "
        "Use the 3D scene tool for non-geographic spatial maps such as room layouts."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "place": {"type": "STRING", "description": "Country or major city"},
        "operation": {"type": "STRING", "enum": ["update", "replace", "back", "forward"]},
        "layer": {"type": "STRING", "enum": ["weather", "air", "terrain"]},
        "destination": {"type": "STRING"},
        "markers": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "id": {"type": "STRING"}, "label": {"type": "STRING"}, "detail": {"type": "STRING"},
            "longitude": {"type": "NUMBER"}, "latitude": {"type": "NUMBER"},
        }, "required": ["id", "longitude", "latitude"]}},
        "remove": {"type": "ARRAY", "items": {"type": "STRING"}},
    }},
    "handler": globe,
}
