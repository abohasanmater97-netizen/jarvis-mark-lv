"""Drafts are previewed locally and only opened in Gmail on request."""
from __future__ import annotations

import re
import tempfile
from email import policy
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlencode

from core import personal_brief, telephone, windows_sources

DRAFTS = Path(__file__).resolve().parent.parent / "memory" / "drafts"
EMAIL = re.compile(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+")


def message_draft(parameters, player=None):
    action = parameters.get("action", "draft")
    name = " ".join(str(parameters.get("name") or "").split())[:100]
    recipient = str(parameters.get("recipient") or "").strip()
    subject = " ".join(str(parameters.get("subject") or "").split())[:150]
    body = str(parameters.get("body") or "").strip()[:4000]
    if recipient and not EMAIL.fullmatch(recipient):
        return "Use a single email address, or leave the address blank until you review the draft."
    if action == "callback":
        note = telephone.latest_call_message()
        if not note:
            return "There is no recorded caller message to use."
        subject = subject or "Following up on your call"
        greeting = f"Hi {name}," if name else "Hi,"
        body = f"{greeting}\n\nI got your message. When would be a good time for me to call you back?"
    if not body:
        return "What should the draft say?"
    subject = subject or "Draft"
    draft = EmailMessage(policy=policy.SMTP)
    draft["Subject"] = subject
    draft["X-Unsent"] = "1"
    if recipient:
        draft["To"] = recipient
    draft.set_content(body)
    try:
        DRAFTS.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=DRAFTS, prefix="draft-", suffix=".eml", delete=False) as file:
            file.write(draft.as_bytes())
            path = Path(file.name)
    except OSError:
        return "The draft could not be written on this PC."
    destination = recipient or name
    preview = (f"To  {destination}\n" if destination else "") + f"Subject  {subject}\n\n{body}"
    if player:
        player.show_content("MESSAGE DRAFT", preview)
    if action == "open_gmail":
        account = "school_chrome_profile" if parameters.get("account") == "school" else "personal_chrome_profile"
        query = urlencode({"view": "cm", "fs": 1, "to": recipient, "su": subject, "body": body})
        if len(query) > 6500:
            return f"Saved the draft at {path}. Open the local draft to review this longer message."
        try:
            opened = windows_sources.open_in_profile("https://mail.google.com/mail/u/0/?" + query,
                                                     str(personal_brief.settings().get(account, "")))
        except OSError:
            opened = False
        if opened:
            return "Saved the local draft and opened it for review in Gmail."
    return f"Saved the draft for review at {path}.\n{preview}"


TOOL = {
    "name": "message_draft",
    "description": "Save and preview a local unsent email or message draft. For a callback draft check the latest recorded caller "
                   "message and use approved recipient information only. Open the draft in Gmail only if the user explicitly asks. "
                   "This tool never sends anything.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["draft", "callback", "open_gmail"]},
        "name": {"type": "STRING"}, "recipient": {"type": "STRING"}, "subject": {"type": "STRING"},
        "body": {"type": "STRING"}, "account": {"type": "STRING", "enum": ["personal", "school"]},
    }, "required": ["action"]},
    "handler": message_draft,
}
