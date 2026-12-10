"""Meta WhatsApp Cloud API webhook: verification handshake + signed message delivery."""

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.config import Settings, get_settings
from app.whatsapp.inbound import parse_webhook, verify_signature
from app.workers.queue import QueueDep

log = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])

SettingsDep = Annotated[Settings, Depends(get_settings)]
PROCESS_TASK = "process_whatsapp_message"


@router.get("/whatsapp", response_class=PlainTextResponse)
async def verify(
    settings: SettingsDep,
    mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> str:
    if (
        mode == "subscribe"
        and settings.whatsapp_verify_token
        and token == settings.whatsapp_verify_token
        and challenge
    ):
        return challenge
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Verification failed")


@router.post("/whatsapp")
async def receive(request: Request, settings: SettingsDep, queue: QueueDep) -> dict[str, int]:
    """Verify the signature, enqueue each message, and return 200 immediately."""
    body = await request.body()
    if not verify_signature(
        body, request.headers.get("X-Hub-Signature-256"), settings.whatsapp_app_secret
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad signature")
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid JSON") from exc
    messages = parse_webhook(payload if isinstance(payload, dict) else {})
    for message in messages:
        # The job id dedupes Meta's retries while a job is still queued.
        await queue.enqueue(PROCESS_TASK, message.model_dump(), job_id=f"wa:{message.message_id}")
    return {"received": len(messages)}
