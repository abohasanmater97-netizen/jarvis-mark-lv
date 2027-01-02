"""Voice-accessible inspection of the active desktop scene, without changing scene data."""

import re

VIEWS = (
    "wireframe",
    "shaded",
    "ghost",
    "explode",
    "assemble",
    "top",
    "reset",
    "whole",
    "left",
    "right",
    "closer",
    "back",
    "isolate",
    "select",
    "explain",
    "next",
    "previous",
    "parts",
    "connections",
    "labels",
    "unlabel",
)


def phrase(text):
    text = re.sub(r"^(?:please |can you )", "", text)
    views = {
        "wireframe": (
            "wireframe",
            "wireframe mode",
            "show wireframe",
            "show the wireframe",
            "switch to wireframe",
            "show the model in wireframe",
            "اعرض الهيكل السلكي",
        ),
        "shaded": (
            "solid view",
            "studio shading",
            "switch to solid view",
            "restore shading",
        ),
        "ghost": ("ghost the other parts", "ghost unselected parts"),
        "explode": (
            "explode the model",
            "explode the assembly",
            "show exploded view",
            "separate the layers",
            "فكك النموذج",
        ),
        "assemble": (
            "reassemble the model",
            "assemble the model",
            "put the model back together",
            "ركب النموذج",
        ),
        "whole": ("show the whole model", "show all parts", "اعرض النموذج كامل"),
        "top": ("show the model from above", "top view of the model"),
        "left": ("rotate the model left", "لف النموذج لليسار"),
        "right": ("rotate the model right", "لف النموذج لليمين"),
        "closer": ("zoom in on the model", "كبر النموذج"),
        "back": ("zoom out of the model", "صغر النموذج"),
        "reset": ("reset the model view", "reset 3d view"),
        "explain": (
            "explain this part",
            "what does this part do",
            "explain the selected part",
            "اشرح هذا الجزء",
        ),
        "next": ("next part", "show the next part", "الجزء التالي"),
        "previous": ("previous part", "show the previous part", "الجزء السابق"),
        "parts": (
            "list model parts",
            "list the model parts",
            "what parts are in this model",
        ),
        "connections": (
            "trace connections",
            "trace the connections",
            "what is this part connected to",
        ),
        "labels": ("show part labels",),
        "unlabel": ("hide part labels",),
    }
    for action, words in views.items():
        if text in words:
            return "/view " + action
    match = re.fullmatch(
        r"(isolate|select part|inspect part|trace connections (?:from|for)|اعزل) (?:the )?(.{1,90})",
        text,
    )
    if match:
        mode = {
            "isolate": "isolate",
            "اعزل": "isolate",
            "select part": "select",
            "inspect part": "select",
        }.get(match[1], "connections")
        return f"/view {mode} {match[2]}"


def _key(text):
    return " ".join(re.sub(r"[\W_]+", " ", text.casefold()).split())


def resolve(parts, target, current):
    key = _key(target)
    if not target or key in {"selected", "selected part", "this part"}:
        return (
            (current, "")
            if current in parts
            else (None, "Select a part first, or say list model parts.")
        )
    if not key:
        return None, "Give me a part name or ID."
    for exact in (True, False):
        matches = []
        for part in parts.values():
            names = {_key(name) for name in (part.id, part.label, part.reference)}
            if (
                key in names
                if exact
                else any(f" {key} " in f" {name} " for name in names)
            ):
                matches.append(part)
        if len(matches) == 1:
            return matches[0].id, ""
        if matches:
            return None, "Which part? " + ", ".join(
                f"{p.label} ({p.id})" for p in matches[:6]
            )
    return None, "I can't match that part. Say list model parts."


def apply(panel, mode, target=""):
    """Run on the Qt thread. Keep the inspector, toolbar and voice selection aligned."""
    canvas = panel.canvas
    if panel.work_area.currentWidget() is not canvas:
        return "Return to the model from the instrument first."
    result = _control(canvas, mode, target, panel)
    panel._inspect(canvas.parts.get(canvas.selection))
    panel.view_actions[canvas.display_mode].setChecked(True)
    panel.label_action.setChecked(canvas.show_labels)
    panel.explode.setValue(round(canvas.exploded * 100))
    canvas.update()
    return result


def apply_holo(window, mode, target=""):
    if (
        window.mode not in {"Engineering", "Education", "Workshop", "Memory"}
        or window.graph
    ):
        return "Open a model in Holo Screen first."
    result = _control(window.model, mode, target)
    if mode in {"assemble", "explode", "reset"}:
        window.explode_to = window.model.exploded
    window.dirty = True
    window.update()
    return result


def _control(canvas, mode, target, panel=None):
    parts = canvas.parts
    if not parts:
        return "The model has no parts yet."
    if mode == "parts":
        names = [part.label for part in parts.values()]
        return (
            f"{len(names)} parts. "
            + ", ".join(names[:12])
            + ("… More in the inspector." if len(names) > 12 else ".")
        )
    if mode in {"select", "isolate", "explain", "connections", "previous", "next"}:
        if mode in {"previous", "next"}:
            ids = list(parts)
            step = 1 if mode == "next" else -1
            index = (
                ids.index(canvas.selection)
                if canvas.selection in parts
                else (-1 if step == 1 else 0)
            )
            ident = ids[(index + step) % len(ids)]
        else:
            ident, problem = resolve(parts, target, canvas.selection)
            if problem:
                return problem
        part = parts[ident]
        if panel is not None:
            panel.study.setChecked(False)
        isolate = mode == "isolate" or (
            canvas.isolated and mode in {"previous", "next", "explain"}
        )
        canvas.show_part_only(ident if isolate else None)
        canvas.select(ident)
        if mode == "connections":
            links = []
            for link in canvas.scene.links:
                if ident in (link.start, link.end):
                    other = link.end if ident == link.start else link.start
                    links.append(
                        parts[other].label
                        + (f" via {link.label}" if link.label else "")
                    )
            if not links:
                return f"No explicit connections are defined for {part.label} in this model."
            canvas.trace_id = ident
            canvas.update()
            noun = "link" if len(links) == 1 else "links"
            return (
                f"{part.label} has {len(links)} model {noun}. "
                + ", ".join(links[:10])
                + "."
            )
        return (
            ("Isolated " if isolate else "")
            + part.label
            + ". "
            + (part.detail or "No description is available.")
        )
    if mode in {"labels", "unlabel"}:
        canvas.show_labels = mode == "labels"
        return "Part labels on." if mode == "labels" else "Part labels off."
    if mode in {"shaded", "wireframe", "ghost"}:
        if mode == "ghost" and not canvas.selection:
            return "Select a part first."
        if mode == "ghost":
            canvas.show_part_only(None)
        canvas.display_mode = "ghosted" if mode == "ghost" else mode
        return {
            "wireframe": "Wireframe on.",
            "shaded": "Studio shading on.",
            "ghost": "Other parts dimmed.",
        }[mode]
    if mode in {"assemble", "explode", "whole", "reset"}:
        if mode in {"assemble", "explode"} and not any(
            part.layer for part in parts.values()
        ):
            return "This model has no separate layers. Try wireframe."
        if panel is not None:
            panel.study.setChecked(False)
        canvas.show_part_only(None)
        if mode in {"assemble", "explode"}:
            canvas.exploded = 1 if mode == "explode" else 0
            canvas.reset_view()
            return "Layers separated." if mode == "explode" else "Model reassembled."
        if mode == "reset":
            canvas.display_mode = "shaded"
            canvas.exploded = canvas.scene.separated
            canvas.show_labels = True
            canvas.select(None)
            canvas.reset_view()
            return "Model view reset."
        return "Showing all parts."
    if mode == "top":
        canvas.lon, canvas.lat = -90.0, 89.9
        return "Viewing from above."
    if mode in {"left", "right", "closer", "back"}:
        degrees = {"left": -30, "right": 30}.get(mode, 0)
        canvas.move_view(
            degrees * canvas.zoom, 0, {"closer": 1.35, "back": 1 / 1.35}.get(mode, 1)
        )
        return (
            f"Rotation {degrees} degrees."
            if degrees
            else f"Zoom {canvas.zoom:.1f} times."
        )
    return "Try /view parts, wireframe, isolate, explode, whole or reset."
