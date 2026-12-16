"""Named routines built from JARVIS's existing local actions."""
from __future__ import annotations

from core import local_organizer
from core.scene_data import PRESETS

BUILT_INS = {
    "Daily brief": [{"kind": "brief", "value": "all"}, {"kind": "calendar"}],
    "Study setup": [{"kind": "brief", "value": "school"}, {"kind": "notes"}],
    "Electronics bench": [{"kind": "model", "value": "esp32"}, {"kind": "schematic", "value": "esp32"}],
}
KINDS = ("brief", "calendar", "notes", "model", "globe", "schematic", "workspace")


def _plan(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
        raise ValueError("A routine needs one to eight steps.")
    plans = []
    for step in steps:
        if not isinstance(step, dict) or step.get("kind") not in KINDS:
            raise ValueError("Choose a supported routine step.")
        kind = step["kind"]
        value = str(step.get("value") or "").strip()[:80]
        if kind == "brief" and value not in {"", "all", "school", "projects"}:
            raise ValueError("Choose a general, school or projects briefing.")
        if kind == "model" and value not in PRESETS:
            raise ValueError("Choose a supported 3D preset.")
        if kind == "schematic" and value != "esp32":
            raise ValueError("The routine's bundled schematic is ESP32.")
        if kind == "globe" and not value:
            raise ValueError("Give the map step a place.")
        if kind == "workspace" and not local_organizer.workspaces(value):
            raise ValueError("Choose an existing app workspace.")
        plans.append((kind, value))
    return plans


def _action(kind, value):
    return {
        "brief": ("assistant_brief", {"focus": value or "all"}),
        "calendar": ("organizer", {"action": "calendar"}),
        "notes": ("organizer", {"action": "notes"}),
        "model": ("show_3d", {"preset": value}),
        "globe": ("globe", {"place": value}),
        "schematic": ("schematic", {"source": value}),
        "workspace": ("desktop_control", {"action": "open_workspace", "name": value}),
    }[kind]


def routine(parameters, player=None, registry=None):
    action = parameters.get("action", "list")
    name = " ".join(str(parameters.get("name") or "").split())[:65]
    options = {key.casefold(): (key, steps)
               for key, steps in (BUILT_INS | local_organizer.routines()).items()}
    if action == "list":
        report = "Available routines\n" + "\n".join(name for name, _ in options.values())
        if player:
            player.show_content("ROUTINES", report)
        return report
    if not name:
        return "Give the routine a name."
    if action == "save":
        try:
            steps = [{"kind": kind, "value": value} for kind, value in _plan(parameters.get("steps"))]
        except ValueError as exc:
            return str(exc)
        local_organizer.save_routine(name, steps)
        return f"Saved {name} with {len(steps)} steps. Say “Run routine {name}” to start it."
    saved = options.get(name.casefold())
    if not saved:
        return f'No saved routine named “{name}”.'
    name, steps = saved
    try:
        plans = _plan(steps)
    except ValueError as exc:
        return str(exc)
    if action == "inspect":
        return f"{name}\n" + "\n".join(f"{index}. {kind.title()} {value}".rstrip()
                                       for index, (kind, value) in enumerate(plans, 1))
    if action != "run" or registry is None:
        return "Run the named routine in JARVIS."
    results = []
    for index, (kind, value) in enumerate(plans, 1):
        tool, args = _action(kind, value)
        result = registry.run(tool, args, {"player": player})
        results.append(f"{index}. {(kind + ' ' + value).strip().title()}\n{result[:550]}")
    report = "\n\n".join(results)
    if player:
        player.show_content(name.upper(), report)
    return f"{name} ran {len(results)} steps. {report}"


TOOL = {
    "name": "routine",
    "description": "List, inspect, save on request, or run a named local routine. Built-ins: Daily brief, Study setup, Electronics bench. "
                   "Compose steps for saved app workspaces, school or project briefings, notes, calendar, 3D models, maps and the ESP32 schematic.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["list", "inspect", "save", "run"]},
        "name": {"type": "STRING"},
        "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "kind": {"type": "STRING", "enum": list(KINDS)},
            "value": {"type": "STRING"},
        }, "required": ["kind"]}},
    }, "required": ["action"]},
    "handler": routine,
}
