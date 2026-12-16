"""Prepare addressed messages and leave delivery with the verified transport."""
from core import confirm, personal_brief, telephone, windows_bridge


def send_message(parameters, response=None, player=None, session_memory=None, *, user_command=False):
    params = parameters or {}
    receiver = str(params.get("receiver") or "").strip()
    message = str(params.get("message_text") or "").strip()
    platform = str(params.get("platform") or "whatsapp").strip().lower()
    if not 0 < len(message) <= 240:
        return "Provide a message of up to 240 characters."
    if platform in {"sms", "text", "text message"}:
        if personal_brief.settings().get("native_windows"):
            return windows_bridge.phone_draft(receiver, message)
        from actions.phone import phone

        return phone({"action": "sms", "number": receiver, "message": message}, player)
    if platform not in {"whatsapp", "telegram"}:
        return "Choose WhatsApp, Telegram, or SMS."
    if platform == "whatsapp" and not telephone.E164.fullmatch(receiver):
        return "Give me the WhatsApp phone number in international format, such as +447700900000."
    if platform == "telegram" and not windows_bridge.TELEGRAM_USER.fullmatch(receiver.lstrip("@")):
        return "Give me the recipient's Telegram @username."

    def open_draft():
        if windows_bridge.open_message(platform, receiver, message):
            return f"Opened a {platform} draft for {receiver}. Review the send status in the app."
        return f"The {platform} draft could not open."

    if user_command:
        if platform == "whatsapp":
            return windows_bridge.verified_send_whatsapp(receiver, message)
        return open_draft()
    return confirm.request(f"{platform}-draft", f"Open {platform} draft for {receiver}", message, open_draft)


TOOL = {
    "name": "send_message",
    "description": "Prepare an addressed WhatsApp, Telegram or SMS draft. Use the international number for WhatsApp or SMS, and an exact @username for Telegram. Preserve the user's wording and do not say a draft was sent.",
    "parameters": {"type": "OBJECT", "properties": {
        "receiver": {"type": "STRING", "description": "International number or Telegram @username"},
        "message_text": {"type": "STRING", "description": "The requested message, maximum 240 characters"},
        "platform": {"type": "STRING", "enum": ["whatsapp", "telegram", "sms"]},
    }, "required": ["receiver", "message_text", "platform"]},
    "handler": send_message,
}
