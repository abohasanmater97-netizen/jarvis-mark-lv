"""Chat entry point for the local CAD workshop."""
from core import workshop


def cad_workshop(parameters, player=None):
    action = parameters.get("action", "open")
    project = str(parameters.get("name", "")).strip()
    number = parameters.get("revision")
    try:
        if action == "import":
            scene = workshop.import_model(parameters.get("source", ""))
            if player:
                player.show_scene(player.scene_state.navigate("install", scene=scene), reset=True)
            return f"Opened {scene.title}. {scene.description}."
        if action == "history":
            history = workshop.revisions(project)
            return ("Available revisions: " + ", ".join(str(int(path.name[1:])) for path in history)
                    if history else "There are no saved revisions for that project.")
        if action == "preview_print":
            scene, estimate = workshop.slice_preview(project, number)
            if player:
                scene = player.scene_state.navigate("install", scene=scene)
                player.show_scene(scene, reset=True)
            return scene.description
        if action == "slice":
            path = workshop.revision(project, number) / "model.stl"
            slicer = workshop.open_slicer(path)
            return f"Opened the exported STL in {slicer} for printer profile selection and slicing."
        if action in {"create", "update", "restore"}:
            if action == "restore" and number is None:
                return "Choose the revision to restore."
            path, scene = workshop.save_design(project, parameters.get("template", ""),
                                                parameters.get("dimensions"), update=action == "update",
                                                restore=number if action == "restore" else None)
        else:
            path, scene = workshop.open_design(project, number)
        if player:
            scene = player.scene_state.navigate("install", scene=scene)
            player.show_scene(scene, reset=True)
            player.show_content("CAD FILES", f"{scene.description}\n\nSTEP  {path / 'model.step'}\nSTL  {path / 'model.stl'}")
        return f"{scene.description}. STEP and STL are saved in {path}."
    except (OSError, ValueError, TypeError, ImportError, RuntimeError, TimeoutError) as exc:
        return f"CAD workshop: {exc}"


TOOL = {
    "name": "cad_workshop",
    "description": "Create, revise or preview a real dimensioned CAD solid and export STEP/STL in a local versioned project. "
                   "Templates are plate with mounting holes, open-top enclosure, and right-angle mounting bracket. "
                   "All input dimensions are millimetres. Update only supplied dimensions. Restore saves a new revision. "
                   "Use preview_print for a local toolpath preview and estimated time. Use slice to open the STL "
                   "in an installed slicer to select the actual printer and material. Use import with source for a local STEP, STL, BREP or GLB model.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["create", "update", "open", "history", "restore", "preview_print", "slice", "import"]},
        "name": {"type": "STRING"}, "source": {"type": "STRING"}, "template": {"type": "STRING", "enum": list(workshop.TEMPLATES)},
        "revision": {"type": "INTEGER"},
        "dimensions": {"type": "OBJECT", "properties": {field: {"type": "NUMBER"} for field in workshop.FIELDS}},
    }, "required": ["action"]},
    "handler": cad_workshop,
}
