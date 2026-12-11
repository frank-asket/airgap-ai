from dataclasses import dataclass
from functools import lru_cache
import re
from typing import Any

import jwt
from fastapi import Header, HTTPException
from jwt import PyJWKClient

from app.config import settings

WORKSPACE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True)
class AuthenticatedUser:
    subject: str
    workspace_id: str
    roles: frozenset[str]


@lru_cache(maxsize=1)
def _jwk_client() -> PyJWKClient:
    if not settings.oidc_jwks_url:
        raise RuntimeError("OIDC JWKS URL is not configured")
    return PyJWKClient(settings.oidc_jwks_url, cache_keys=True, timeout=5)


def _configuration_ready() -> bool:
    return bool(
        settings.oidc_issuer and settings.oidc_audience and settings.oidc_jwks_url
    )


async def get_current_user(
    authorization: str | None = Header(default=None),  # noqa: B008
) -> AuthenticatedUser:
    if not _configuration_ready():
        raise HTTPException(status_code=503, detail="OIDC authentication is not configured")
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")

    token = authorization[7:].strip()
    if not token or len(token) > 16_384:
        raise HTTPException(status_code=401, detail="Invalid access token")

    try:
        signing_key = _jwk_client().get_signing_key_from_jwt(token)
        claims: dict[str, Any] = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except (jwt.PyJWTError, Exception) as exc:
        # Do not expose key-discovery, signature, issuer, or claim-validation details.
        raise HTTPException(status_code=401, detail="Invalid access token") from exc

    subject = claims.get("sub")
    workspace_id = claims.get("workspace_id")
    roles = claims.get("roles", [])
    if (
        not isinstance(subject, str)
        or not subject
        or not isinstance(workspace_id, str)
        or not WORKSPACE_PATTERN.fullmatch(workspace_id)
        or not isinstance(roles, list)
        or any(not isinstance(role, str) for role in roles)
    ):
        raise HTTPException(status_code=403, detail="Required identity claims are missing")

    return AuthenticatedUser(
        subject=subject,
        workspace_id=workspace_id,
        roles=frozenset(roles),
    )


def require_roles(*required_roles: str):
    async def dependency(
        user: AuthenticatedUser = __import__("fastapi").Depends(get_current_user),  # noqa: B008
    ) -> AuthenticatedUser:
        if not user.roles.intersection(required_roles):
            raise HTTPException(status_code=403, detail="Insufficient role")
        return user

    return dependency
