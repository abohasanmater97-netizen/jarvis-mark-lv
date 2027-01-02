from core.model_controls import VIEWS
from core.scene_data import PRESETS, SHAPES, Scene
from core.reference_models import ASSETS


def show_3d(parameters, player=None):
    if player is None:
        return "Open the desktop HUD to see the 3D model."
    operation = parameters.get("operation", "replace")
    if operation == "view":
        return player.control_scene(parameters.get("view", ""), str(parameters.get("part_id") or "")[:120])
    if operation == "close":
        player.close_model()
        return "Closed the 3D panel if it was open."
    if operation in {"holo", "strings"}:
        (player.show_holo if operation == "holo" else player.show_strings)()
        return "Opened Holo Desk." if operation == "holo" else "Opened the gesture strings. Sweep across a string to play."
    if operation == "inspect":
        scene = player.scene_state.current()
        if scene is None:
            return "There is no 3D model open yet."
        if parameters.get("part_id"):
            ident = parameters["part_id"]
            part = next((part for part in scene.parts if part.id == ident), None)
            if part is None:
                return f"There is no part with the ID {ident}."
            reference = f" Reference CAD: {ASSETS[part.asset]}." if part.asset else ""
            links = [f"{link.label or link.id}: {link.start} → {link.end}"
                     for link in scene.links if ident in (link.start, link.end)]
            shape = "reconstructed mesh" if part.id in dict(scene.surfaces) else part.shape
            return (f"{part.label} ({part.id}), {shape}, at {part.position}. {part.detail} "
                    f"{reference} "
                    f"Connections: {', '.join(links) or 'none'}.")
        parts = ", ".join(f"{part.id} ({part.label}) at ({part.x:g}, {part.y:g}, {part.z:g})"
                          for part in scene.parts)
        links = ", ".join(f"{link.id}: {link.start} → {link.end}" for link in scene.links)
        return f"{scene.title}, revision {scene.revision}. Parts: {parts}. Connections: {links or 'none'}."
    try:
        if operation in {"generate", "sketch"}:
            revision = player.scene_state.revision
            wants_photo = operation == "generate" and parameters.get("from_image") is True
            image_path = player.current_file if wants_photo else None
            if wants_photo and not image_path:
                return "Add a reference photo to the dashboard first, then ask me to turn it into 3D."
            subject = parameters.get("subject")
            if operation == "generate":
                from core.scene_reconstruction import create_scene

                scene = None
                if not wants_photo and isinstance(subject, str) and 0 < len(subject.strip()) <= 500:
                    from core.scene_catalog import catalog_model
                    from core.scene_templates import model_template

                    try:
                        scene = model_template(subject)
                    except ImportError:
                        pass
                    scene = scene or catalog_model(subject)
                if scene is None:
                    if hasattr(player, "write_log"):
                        player.write_log("SYS: Reconstructing the attached photo locally." if wants_photo else
                                         "SYS: Generating a reference image, then building the 3D mesh.")
                    scene = create_scene(subject, image_path=image_path, full_detail=parameters.get("full_detail") is True)
                scene = player.scene_state.navigate("install", scene=scene, expected_revision=revision)
                reset = True
            else:
                from core.scene_generator import generate_scene

                data = generate_scene(subject)
                scene, reset = player.scene_state.apply(data, expected_revision=revision)
        elif operation in {"undo", "redo", "drill", "clear"}:
            blank = Scene("Empty workspace", "Open a model or undo to restore your scene.", ()) if operation == "clear" else None
            scene = player.scene_state.navigate("install" if blank else operation, ident=parameters.get("part_id"),
                                               expected=parameters.get("base_revision"), scene=blank)
            reset = True
        else:
            scene, reset = player.scene_state.apply(parameters)
    except (ValueError, TypeError, AttributeError, KeyError, RuntimeError, OSError) as exc:
        return f"Could not display the 3D model: {exc}"
    player.show_scene(scene, reset=reset)
    if parameters.get("holo"):
        player.show_holo()
    if operation in {"generate", "sketch"}:
        return f"Opened {scene.title}. {scene.description}"
    parts = ", ".join(part.id for part in scene.parts[:12])
    action = "Opened" if reset else "Updated"
    return f"{action} {scene.title}, revision {scene.revision}. Parts: {parts}. {scene.description}"


STRING = {"type": "STRING"}
NUMBER = {"type": "NUMBER"}
PART = {"type": "OBJECT", "properties": {
    "id": STRING, "label": STRING, "detail": STRING, "color": STRING, "reference": STRING,
    "asset": {"type": "STRING", "enum": list(ASSETS)},
    "shape": {"type": "STRING", "enum": list(SHAPES)},
    "x": NUMBER, "y": NUMBER, "z": NUMBER,
    "width": NUMBER, "depth": NUMBER, "height": NUMBER, "layer": NUMBER,
    "rx": NUMBER, "ry": NUMBER, "rz": NUMBER,
}, "required": ["id"]}
LINK = {"type": "OBJECT", "properties": {
    "id": STRING, "start": STRING, "end": STRING, "label": STRING,
    "style": {"type": "STRING", "enum": ["line", "trace"]},
    "waypoints": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "x": NUMBER, "y": NUMBER, "z": NUMBER,
    }, "required": ["x", "y", "z"]}},
}, "required": ["id", "start", "end", "style"]}

TOOL = {
    "name": "show_3d",
    "description": (
        "Show an interactive 3D object, layout, diagram or teaching model in the central display. For any new "
        "subject outside the presets or a realistic request, use operation=generate to reconstruct a detailed mesh. "
        "Set subject to the requested object and details. Use operation=sketch for a quick editable block model when asked. "
        "Set from_image=true only when the user asks to turn their attached dashboard photo into 3D. "
        "Set full_detail=true when the user specifically asks to use the full-resolution pipeline. "
        "Use preset=human-hand for an illustrative anatomical hand, or supply custom parts and links for a precise "
        "structured scene. For a PCB, use "
        "a board, chips/cylinders/connectors and links with style=trace. Each part has a stable id, label, detail, "
        "shape, x/y/z center, width/depth/height, and optional rx/ry/rz rotations in degrees. For an edit, inspect if needed, then use operation=update "
        "and the existing IDs. Omitted part fields stay as they are. Use replace for a different model. "
        "Use the cpu preset when showing a processor, esp32 for the DevKitC V4, or framework-card for Framework reference CAD. "
        "Use asset to place a known engineering reference component. Set reference to the exact part designation "
        "if it also appears in an open schematic. For custom assembly layers set a part's layer to its exploded Z offset "
        "and separated between zero and one. Drill into a part, clear, undo or redo the scene on request. "
        "For the open model use operation=view with view=wireframe, explode, assemble, isolate, whole, "
        "select, next, previous, connections, explain, parts, reset or a camera view. Supply part_id as an ID "
        "or label for a named part, omit it for the selection. Never generate a replacement to change the view. "
        "Use operation=close to close an open 3D model or map, operation=holo to open the live camera workspace, "
        "operation=strings for the hand-controlled musical instrument, or holo=true to show the camera alongside a requested model. "
        "Describe guessed details as illustrative."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "operation": {"type": "STRING", "enum": ["view", "generate", "sketch", "replace", "update", "inspect", "drill", "undo", "redo", "clear", "close", "holo", "strings"]},
        "view": {"type": "STRING", "enum": list(VIEWS)},
        "subject": STRING,
        "from_image": {"type": "BOOLEAN"},
        "full_detail": {"type": "BOOLEAN"},
        "base_revision": {"type": "INTEGER"}, "part_id": STRING,
        "separated": NUMBER, "holo": {"type": "BOOLEAN"},
        "preset": {"type": "STRING", "enum": list(PRESETS)},
        "title": STRING, "description": STRING,
        "parts": {"type": "ARRAY", "items": PART},
        "links": {"type": "ARRAY", "items": LINK},
        "remove_parts": {"type": "ARRAY", "items": STRING},
        "remove_links": {"type": "ARRAY", "items": STRING},
    }},
    "handler": show_3d,
}
