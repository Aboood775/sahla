"""Test fixtures.

DB tests run against DATABASE_URL inside one outer transaction that is rolled back after each
test (route commits become savepoints), so nothing persists. They are skipped without a DB.
Auth uses a locally generated ES256 key instead of Supabase's JWKS.
"""

import time
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.core.db import get_session
from app.core.security import JWTVerifier, get_jwt_verifier
from app.main import create_app

ISSUER = "https://test.supabase.co/auth/v1"
AUDIENCE = "authenticated"
_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())


@dataclass
class _SigningKey:
    key: Any


class _StaticJWKS:
    def get_signing_key_from_jwt(self, token: str) -> _SigningKey:
        return _SigningKey(_PRIVATE_KEY.public_key())


def make_token(user_id: uuid.UUID, **overrides: Any) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "email": f"{user_id.hex[:8]}@example.com",
        "role": "authenticated",
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "exp": now + 3600,
    }
    claims.update(overrides)
    return jwt.encode(claims, _PRIVATE_KEY, algorithm="ES256")


def auth_headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_id)}"}


@pytest.fixture
def test_verifier() -> JWTVerifier:
    return JWTVerifier(_StaticJWKS(), ISSUER, AUDIENCE)  # type: ignore[arg-type]


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    settings = get_settings()
    if not settings.database_url:
        pytest.skip("DATABASE_URL not set")
    engine = create_async_engine(settings.async_database_url, poolclass=NullPool)
    async with engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
    await engine.dispose()


@pytest.fixture
async def client(test_verifier: JWTVerifier) -> AsyncIterator[AsyncClient]:
    """Client without a database (health, auth checks)."""
    app = create_app()
    app.dependency_overrides[get_jwt_verifier] = lambda: test_verifier
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def db_client(
    test_verifier: JWTVerifier, db_session: AsyncSession
) -> AsyncIterator[AsyncClient]:
    app = create_app()
    app.dependency_overrides[get_jwt_verifier] = lambda: test_verifier

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
def new_user() -> Callable[[], dict[str, str]]:
    return lambda: auth_headers(uuid.uuid4())


BUSINESS = {"name": "مطعم أبو علي", "type": "restaurant", "dialect": "eg"}
