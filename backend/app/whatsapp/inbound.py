"""Parse Meta webhook payloads and verify their signature."""

import hashlib
import hmac
from typing import Any

from pydantic import BaseModel


class Inbound(BaseModel):
    """One customer message, flattened from the webhook payload."""

    phone_number_id: str
    wa_id: str
    message_id: str
    type: str
    text: str | None  # None for media we don't handle yet (audio, image, ...)
    profile_name: str | None = None
    timestamp: int = 0


def verify_signature(body: bytes, header: str | None, app_secret: str) -> bool:
    if not header or not app_secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def _text_of(message: dict[str, Any]) -> str | None:
    kind = message.get("type")
    if kind == "text":
        return str(message.get("text", {}).get("body", "")) or None
    if kind == "interactive":
        inter = message.get("interactive", {})
        reply = inter.get("button_reply") or inter.get("list_reply") or {}
        return reply.get("title") or None
    if kind == "button":  # quick reply on a template
        return message.get("button", {}).get("text") or None
    return None


def parse_webhook(payload: dict[str, Any]) -> list[Inbound]:
    """Extract customer messages; status updates (sent/delivered/read) are ignored."""
    out: list[Inbound] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            phone_number_id = str((value.get("metadata") or {}).get("phone_number_id", ""))
            names = {
                c.get("wa_id"): (c.get("profile") or {}).get("name")
                for c in value.get("contacts") or []
            }
            for message in value.get("messages") or []:
                wa_id = str(message.get("from", ""))
                if not (phone_number_id and wa_id and message.get("id")):
                    continue
                out.append(
                    Inbound(
                        phone_number_id=phone_number_id,
                        wa_id=wa_id,
                        message_id=str(message["id"]),
                        type=str(message.get("type", "unknown")),
                        text=_text_of(message),
                        profile_name=names.get(wa_id),
                        timestamp=int(message.get("timestamp") or 0),
                    )
                )
    return out
