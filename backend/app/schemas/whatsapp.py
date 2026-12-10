from typing import Annotated

from pydantic import BaseModel, StringConstraints

Digits = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{5,32}$")]


class WhatsAppConnect(BaseModel):
    phone_number_id: Digits
    waba_id: Digits
    display_phone: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=32)
    ]
    access_token: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=20, max_length=2048)
    ]


class WhatsAppStatus(BaseModel):
    connected: bool
    phone_number_id: str | None = None
    waba_id: str | None = None
    display_phone: str | None = None
    verified: bool = False
    verified_name: str | None = None
    webhook_path: str = "/webhooks/whatsapp"
