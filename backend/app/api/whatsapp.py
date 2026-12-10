"""Connect the business's WhatsApp number (token stored encrypted)."""

import logging
from collections.abc import Callable
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import Settings, get_settings
from app.core.crypto import CryptoError, decrypt, encrypt
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.models import WhatsAppAccount
from app.schemas.whatsapp import WhatsAppConnect, WhatsAppStatus
from app.whatsapp.client import WhatsAppClient, WhatsAppError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


class PhoneInfoClient(Protocol):
    async def phone_info(self) -> dict[str, Any]: ...

    async def subscribe_app(self, waba_id: str) -> None: ...


async def _check(client: PhoneInfoClient, waba_id: str) -> str | None:
    """Verify the token, then make sure Meta sends this account's messages to us.

    Returns the verified business name. Raises WhatsAppError if the token is rejected.
    A failed webhook subscription is logged but does not fail the connection.
    """
    info = await client.phone_info()
    try:
        await client.subscribe_app(waba_id)
    except WhatsAppError as exc:
        log.warning("whatsapp: webhook subscription failed (%s)", exc.status)
    name = info.get("verified_name")
    return str(name) if name else None


ClientFactory = Callable[[str, str], PhoneInfoClient]


def get_whatsapp_client_factory(settings: SettingsDep) -> ClientFactory:
    """Overridable in tests: builds a client for (phone_number_id, token)."""
    return lambda phone_id, token: WhatsAppClient(phone_id, token, settings.whatsapp_graph_url)


FactoryDep = Annotated[ClientFactory, Depends(get_whatsapp_client_factory)]


async def _account(session: SessionDep, business_id: object) -> WhatsAppAccount | None:
    return await session.scalar(
        select(WhatsAppAccount).where(WhatsAppAccount.business_id == business_id)
    )


def _status(account: WhatsAppAccount | None, verified_name: str | None = None) -> WhatsAppStatus:
    if account is None:
        return WhatsAppStatus(connected=False)
    return WhatsAppStatus(
        connected=True,
        phone_number_id=account.phone_number_id,
        waba_id=account.waba_id,
        display_phone=account.display_phone,
        verified=account.verified,
        verified_name=verified_name,
    )


@router.get("/account")
async def get_account(business: CurrentBusinessDep, session: SessionDep) -> WhatsAppStatus:
    return _status(await _account(session, business.id))


@router.put("/account")
async def connect(
    payload: WhatsAppConnect,
    business: CurrentBusinessDep,
    session: SessionDep,
    factory: FactoryDep,
) -> WhatsAppStatus:
    """Save (or replace) the connection, then check it against the Graph API."""
    try:
        token_encrypted = encrypt(payload.access_token)
    except CryptoError as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Server encryption key missing"
        ) from exc

    account = await _account(session, business.id)
    if account is None:
        account = WhatsAppAccount(business_id=business.id)
        session.add(account)
    account.phone_number_id = payload.phone_number_id
    account.waba_id = payload.waba_id
    account.display_phone = payload.display_phone
    account.access_token_encrypted = token_encrypted
    account.verified = False

    verified_name = None
    try:
        client = factory(payload.phone_number_id, payload.access_token)
        verified_name = await _check(client, payload.waba_id)
        account.verified = True
    except WhatsAppError as exc:
        log.info("whatsapp: verification failed (%s)", exc.status)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "number_in_use", "message": "This number is connected to another business"},
        ) from exc
    return _status(account, verified_name)


@router.post("/account/verify")
async def verify(
    business: CurrentBusinessDep,
    session: SessionDep,
    factory: FactoryDep,
) -> WhatsAppStatus:
    account = await _account(session, business.id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not connected")
    verified_name = None
    try:
        token = decrypt(account.access_token_encrypted)
        verified_name = await _check(factory(account.phone_number_id, token), account.waba_id)
        account.verified = True
    except (WhatsAppError, CryptoError):
        account.verified = False
    await session.commit()
    return _status(account, verified_name)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect(business: CurrentBusinessDep, session: SessionDep) -> None:
    account = await _account(session, business.id)
    if account is not None:
        await session.delete(account)
        await session.commit()
