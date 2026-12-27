"""Document intelligence, local memory map, and evidence-based reasoning."""

from __future__ import annotations

import math
from pathlib import Path

from core import knowledge, local_organizer, project_jobs
from memory.memory_manager import load_memory, remember, search_memory


def memory_graph():
    entries = [
        ("projects", "#75d6f5", [(p.name, str(p)) for p in project_jobs.available_projects()[:8]]),
        ("notes", "#6ee5ba", [(title, detail) for _, title, detail, _, _ in local_organizer.list_entries("note", limit=8)]),
        ("documents", "#ffd181", [(Path(path).name, f"{count} indexed passages · {path}")
                                 for path, count in knowledge.sources()[:8]]),
        ("jobs", "#c0aaf5", [(item["title"], f"Job #{item['id']} · {item['state']} · {item['due']}")
                             for item in project_jobs.jobs(limit=8)]),
    ]
    nodes = [{"id": "memory", "label": "Local memory", "shape": "sphere", "width": 1.2, "height": 1.2,
              "depth": 1.2, "color": "#92f6db", "detail": "Click a branch and its items to inspect stored context."}]
    links = []
    for n, (kind, color, children) in enumerate(entries):
        angle = math.pi * n / 2 + .4
        x, z = math.cos(angle), math.sin(angle)
        nodes.append({"id": kind, "label": kind.title(), "shape": "sphere", "x": x*2, "z": z*2, "color": color,
                      "detail": f"{len(children)} recent items shown."})
        links.append({"id": "edge-" + kind, "start": "memory", "end": kind})
        for i, (title, detail) in enumerate(children, 1):
            key = f"{kind}-{i}"
            offset = (i - (len(children) + 1) / 2) * .72
            nodes.append({"id": key, "label": title[:60], "shape": "sphere", "width": .3, "depth": .3,
                          "height": .3, "x": 4.6*x - offset*z, "z": 4.6*z + offset*x, "y": (i % 3) * .48,
                          "color": color, "detail": str(detail)[:580]})
            links.append({"id": "edge-" + key, "start": kind, "end": key})
    return {"title": "Memory Galaxy", "parts": nodes, "links": links}


def _memory_galaxy(player):
    graph = memory_graph()
    nodes = graph["parts"]
    if player:
        scene, reset = player.scene_state.apply(graph)
        player.show_scene(scene, reset=reset)
    return f"Memory Galaxy · {len(nodes) - 5} local items across projects, notes, documents, and jobs."


def _workshop(parameters):
    from actions import bench_inventory
    from core import workshop
    from contextlib import closing

    items = parameters.get("parts") or []
    rows = bench_inventory._rows(items)
    name = str(parameters.get("project") or "").strip()
    result = []
    if name:
        revisions = workshop.revisions(name)
        result.append(f"{name} · {len(revisions)} saved CAD revisions.")
    with closing(bench_inventory._connect()) as db:
        stock = {ident: (count, places) for ident, count, places in db.execute(
            "SELECT ident, sum(count), group_concat(place, ', ') FROM stock GROUP BY ident",
        )}
    for item in rows:
        name = item["name"]
        need = item["count"]
        if name.casefold() in stock:
            have, places = stock[name.casefold()]
            result.append(f"{name} · need {need}, {have} recorded · {places or 'location unset'}"
                          + (f" · short by {need-have}" if have < need else ""))
        else:
            result.append(f"{name} · need {need} · stock unknown")
    if not rows:
        result.append(f"{len(stock)} distinct parts in saved bench inventory. Supply a parts list to compare against it.")
    return "\n".join(result)


def intelligence(parameters, player=None):
    mode = parameters.get("action", "sources")
    query = str(parameters.get("question") or "").strip()
    try:
        if mode == "index":
            value = parameters.get("path") or (player.current_file if player else "")
            if not value:
                return "Drop a file into JARVIS or give a document path to index."
            name, count = knowledge.ingest(value)
            return f"Indexed {name} locally as {count} searchable passages."
        if mode == "galaxy":
            return _memory_galaxy(player)
        if mode == "presence":
            from core import speech_profiles

            selected = parameters.get("presence", "normal")
            manner = {"calm": "warm", "focus": "concise", "normal": "natural"}.get(selected)
            if manner is None:
                return "Choose calm, focus, or normal."
            if player:
                player.set_presence(selected)
            speech_profiles.configure(manner=manner)
            return f"{selected.title()} mode is active."
        if mode == "sources":
            text = "\n".join(f"{Path(path).name} · {count} passages\n{path}" for path, count in knowledge.sources())
            result = text or "No documents are indexed yet."
        elif mode == "project":
            project = project_jobs.resolve_project(parameters.get("project"))
            result = project_jobs.review(project)
        elif mode == "simulate":
            project = project_jobs.resolve_project(parameters.get("project"))
            lines = [f"Project rehearsal for {project.name}", project_jobs.review(project)]
            for step in ("test", "build"):
                try:
                    command = project_jobs._project_command(project, step)
                    lines.append(f"{step.title()} command available · {' '.join(Path(value).name if index == 0 else value for index, value in enumerate(command))}")
                except (ValueError, OSError) as exc:
                    lines.append(str(exc))
            result = "\n\n".join(lines)
        elif mode == "recall":
            from datetime import datetime
            from core import conversation_recall

            memory = load_memory()
            terms = query.casefold().split()
            sessions = [entry for entry in reversed(memory.get("sessions") or [])
                        if isinstance(entry, dict) and entry.get("summary")
                        and all(term in str(entry["summary"]).casefold() for term in terms)]
            rows = [" · ".join((str(entry.get("date", "")), str(entry["summary"]))) for entry in sessions[:6]]
            rows.extend(f"{datetime.fromtimestamp(when):%d %b %H:%M}\nYou: {request[:350]}\nJARVIS: {reply[:500]}"
                        for when, request, reply in conversation_recall.recall(query))
            if query:
                rows.append(search_memory(query, limit=5))
            result = "\n\n".join(rows) or "No conversation summaries have been saved yet."
        elif mode == "learning-profile":
            if query:
                remember("learning_style", query[:300], category="preferences")
                result = f"Saved your study preference: {query[:300]}"
            else:
                entry = load_memory().get("preferences", {}).get("learning_style", {})
                value = entry.get("value", "") if isinstance(entry, dict) else str(entry)
                result = f"Your study preference is {value}." if value else "Tell me how you want study answers explained."
        elif mode == "code":
            if not query:
                return "Describe the code you want to draft."
            from core import llm_client

            result = llm_client.call_llm([
                {"role": "system", "content": "Draft a small, readable piece of code for the user. Include assumptions "
                                               "and a concise usage example. Ask for missing details when they "
                                               "materially affect the result. Your response is a draft for review."},
                {"role": "user", "content": query[:4000]},
            ], timeout=75)["content"]
            if not result:
                return "The local model did not return a code draft."
            if player:
                player.show_content("CODE DRAFT", result)
            return result
        elif mode == "workshop":
            result = _workshop(parameters)
        elif mode == "predict":
            rows = project_jobs.jobs(30)
            queued = [job for job in rows if job["state"] in {"queued", "preparing", "running"}]
            todos = [f"#{job['id']} · {job['title']}" for job in rows if job["state"] == "to do"]
            drafts = [f"#{job['id']} · {job['title']} · {job['due']}" for job in rows if job["state"] == "awaiting prompt"]
            upcoming = [f"#{job['id']} · {job['title']} · {job['due']}" for job in queued]
            decisions = [f"#{job['id']} · {job['approval']}" for job in rows if job["approval"]]
            checks = [f"#{job['id']} · {job['title']}" for job in rows if job["state"] in {"failed", "expired"}]
            events = [f"{title} · {local_organizer.local_date(start).strftime('%d %b %H:%M')}"
                      for _, title, _, start, _ in local_organizer.list_entries("event", upcoming=True, limit=5)]
            sections = [heading+"\n"+"\n".join(items[:8]) for heading, items in [
                ("Decisions to make", decisions), ("Waiting for a message", drafts),
                ("Upcoming jobs and reminders", upcoming), ("To do", todos),
                ("Upcoming calendar items", events), ("Jobs to review", checks),
            ] if items]
            if decisions:
                sections.insert(0, "Suggested next action\nReview the job waiting for your decision.")
            elif checks:
                sections.insert(0, "Suggested next action\nOpen the report for the latest failed or expired job.")
            result = "\n\n".join(sections) if sections else "No upcoming jobs or calendar entries are in the local organizer."
        elif mode in knowledge.MODES:
            source = None
            if parameters.get("path"):
                source = str(Path(parameters["path"]).expanduser().resolve())
                knowledge.ingest(source)
            if not query:
                return "Give a question, claim, or decision to review."
            evidence = [(f"{Path(path).name}, {where}", text) for path, where, text in knowledge.find(query, source=source)]
            if parameters.get("web") is True:
                from actions.web_search import _ddg_search

                for item in _ddg_search(query, max_results=4):
                    if item.get("url") and item.get("snippet"):
                        evidence.append((f"{item.get('title', 'Web result')} · {item['url']} · search snippet", item["snippet"]))
            result = knowledge.analyze(mode, query, evidence[:10])
        else:
            return "Choose document index, sources, memory galaxy, project review, predictions, or evidence analysis."
        if player:
            player.show_content("INTELLIGENCE", result)
        return result
    except (ValueError, OSError) as exc:
        return str(exc)
    except Exception as exc:
        return f"Intelligence request needs attention ({type(exc).__name__})."


TOOL = {
    "name": "intelligence",
    "description": (
        "Index selected local documents, show sources, open an interactive Memory Galaxy, review project files, "
        "compare a workshop parts list against saved inventory and CAD revisions, suggest priorities from actual "
        "jobs/calendar, adapt the dashboard and speaking manner to an explicitly stated calm/focus/normal mode, "
        "or analyze evidence. Use recall to search saved session summaries and facts, learning-profile to view "
        "or set a study preference if the user explicitly asks, simulate to rehearse a project review without "
        "running its commands, and code to draft a small programming example for review. Use synthesize, fact_check, hypotheses, "
        "uncertainty, or decide with the user's question. Set web=true only for a requested external lookup. "
        "Citations and uncertainty come from the analysis result."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["index", "sources", "galaxy", "project", "workshop", "predict",
                                               "presence", "recall", "learning-profile", "simulate", "code", *knowledge.MODES]},
        "presence": {"type": "STRING", "enum": ["calm", "focus", "normal"]},
        "path": {"type": "STRING"}, "project": {"type": "STRING"}, "question": {"type": "STRING"},
        "web": {"type": "BOOLEAN"},
        "parts": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "name": {"type": "STRING"}, "count": {"type": "INTEGER"},
        }, "required": ["name", "count"]}},
    }, "required": ["action"]},
    "handler": intelligence,
}
