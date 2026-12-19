"""Reconcile a finished microphone turn with tool calls, without replaying automation."""
from core import conversation_recall, personal_memory
from core.scheduled_requests import prompt_request
from core.task_requests import task_request


def finish(request, reply, actions, assistant):
    """Return a concrete receipt for a missed local action, or an explicit warning.

    A Live response may span multiple chunks with intermediate tool calls. Never
    replay a send, app launch, project run or approval from an audio transcript.
    """
    if not request or personal_memory.sensitive(request):
        return None
    task = task_request(request) or prompt_request(request)
    if task:
        if actions.intersection({"project_job", "reminder"}):
            return None
        if task.get("error"):
            return task["error"]
        if task["action"] in {"todo", "remind", "list", "report", "set_reminder"}:
            return assistant.registry.run("project_job", task, {"player": assistant.player})
        return "I have no saved job confirmation for that voice request. Check /jobs before retrying."
    profile = personal_memory.parse(request)
    if profile:
        if profile["action"] == "save" and "save_memory" in actions:
            return None
        if profile["action"] in {"get", "list"} and "recall_memory" in actions:
            return None
        return assistant.command("/profile " + request)
    if "save_memory" not in actions:
        conversation_recall.save(request, reply)
    return None
