"""WhatsApp Cloud API client (official Meta Graph API only)."""

import logging
from typing import Any, Protocol

import httpx

log = logging.getLogger(__name__)

MAX_BUTTONS = 3
BUTTON_TITLE_MAX = 20
BODY_MAX = 1024


class WhatsAppError(RuntimeError):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"WhatsApp API {status}: {detail}")
        self.status = status


class WhatsAppSender(Protocol):
    async def send_text(self, to: str, text: str) -> str: ...
    async def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str: ...
    async def send_template(
        self, to: str, name: str, language: str, params: list[str] | None = None
    ) -> str: ...
    async def mark_read(self, message_id: str, typing: bool = True) -> None: ...


class WhatsAppClient:
    def __init__(
        self,
        phone_number_id: str,
        access_token: str,
        graph_url: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = f"{graph_url.rstrip('/')}/{phone_number_id}/messages"
        self._graph = graph_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {access_token}"}
        self._transport = transport

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=20, transport=self._transport) as client:
            response = await client.post(self._url, json=payload, headers=self._headers)
        if response.status_code >= 400:
            # Meta error bodies don't contain message text, but keep logs short anyway.
            raise WhatsAppError(response.status_code, response.text[:300])
        data: dict[str, Any] = response.json()
        return data

    @staticmethod
    def _message_id(data: dict[str, Any]) -> str:
        messages = data.get("messages") or [{}]
        return str(messages[0].get("id", ""))

    async def send_text(self, to: str, text: str) -> str:
        data = await self._post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"body": text[:4096], "preview_url": False},
            }
        )
        return self._message_id(data)

    async def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str:
        """Interactive reply buttons: [(id, title)], max 3, titles max 20 chars."""
        data = await self._post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": text[:BODY_MAX]},
                    "action": {
                        "buttons": [
                            {
                                "type": "reply",
                                "reply": {"id": bid, "title": title[:BUTTON_TITLE_MAX]},
                            }
                            for bid, title in buttons[:MAX_BUTTONS]
                        ]
                    },
                },
            }
        )
        return self._message_id(data)

    async def send_template(
        self, to: str, name: str, language: str, params: list[str] | None = None
    ) -> str:
        template: dict[str, Any] = {"name": name, "language": {"code": language}}
        if params:
            template["components"] = [
                {"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}
            ]
        data = await self._post(
            {"messaging_product": "whatsapp", "to": to, "type": "template", "template": template}
        )
        return self._message_id(data)

    async def mark_read(self, message_id: str, typing: bool = True) -> None:
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
        }
        if typing:
            payload["typing_indicator"] = {"type": "text"}
        try:
            await self._post(payload)
        except WhatsAppError as exc:  # cosmetic: never fail processing over it
            log.warning("whatsapp: mark_read failed (%s)", exc.status)

    async def subscribe_app(self, waba_id: str) -> None:
        """Subscribe our Meta app to the WhatsApp Business Account's webhooks.

        Without this, Meta never delivers incoming messages for the account to our webhook,
        even when the app's webhook URL is configured and verified.
        """
        async with httpx.AsyncClient(timeout=20, transport=self._transport) as client:
            response = await client.post(
                f"{self._graph}/{waba_id}/subscribed_apps", headers=self._headers
            )
        if response.status_code >= 400:
            raise WhatsAppError(response.status_code, response.text[:300])

    async def phone_info(self) -> dict[str, Any]:
        """Used to verify a connection: returns display number and verified name."""
        url = self._url.rsplit("/messages", 1)[0]
        async with httpx.AsyncClient(timeout=20, transport=self._transport) as client:
            response = await client.get(
                url,
                params={"fields": "display_phone_number,verified_name"},
                headers=self._headers,
            )
        if response.status_code >= 400:
            raise WhatsAppError(response.status_code, response.text[:300])
        data: dict[str, Any] = response.json()
        return data
