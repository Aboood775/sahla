"""Supabase JWT verification (asymmetric keys via the project's JWKS endpoint)."""

import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from app.config import get_settings

ALLOWED_ALGORITHMS = ["ES256", "RS256"]

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: uuid.UUID
    email: str | None


class JWTVerifier:
    """Verifies Supabase access tokens. Keys are fetched from JWKS and cached by PyJWKClient."""

    def __init__(self, jwks_client: jwt.PyJWKClient, issuer: str, audience: str) -> None:
        self._jwks = jwks_client
        self._issuer = issuer
        self._audience = audience

    def verify(self, token: str) -> dict[str, Any]:
        signing_key = self._jwks.get_signing_key_from_jwt(token)
        claims: dict[str, Any] = jwt.decode(
            token,
            signing_key.key,
            algorithms=ALLOWED_ALGORITHMS,
            audience=self._audience,
            issuer=self._issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
        return claims


@lru_cache
def get_jwt_verifier() -> JWTVerifier:
    settings = get_settings()
    client = jwt.PyJWKClient(settings.supabase_jwks_url, cache_keys=True, lifespan=3600)
    return JWTVerifier(client, settings.supabase_issuer, settings.supabase_jwt_audience)


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[JWTVerifier, Depends(get_jwt_verifier)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        # JWKS fetch is blocking network I/O on cache miss: keep it off the event loop.
        claims = await run_in_threadpool(verifier.verify, credentials.credentials)
        user_id = uuid.UUID(str(claims["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise _unauthorized("Invalid or expired token") from exc
    if claims.get("role") != "authenticated":
        raise _unauthorized("Invalid token role")
    email = claims.get("email")
    return CurrentUser(id=user_id, email=email if isinstance(email, str) else None)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
