import pytest
from fastapi import HTTPException

from app.config import Settings
from app.security import auth


class FakeJwkClient:
    def get_signing_key_from_jwt(self, token: str) -> object:
        assert token == "signed-token"
        return type("SigningKey", (), {"key": "verified-public-key"})()


def oidc_settings() -> Settings:
    return Settings(
        oidc_issuer="https://identity.internal/realms/airgap",
        oidc_audience="airgap-api",
        oidc_jwks_url="https://identity.internal/realms/airgap/protocol/openid-connect/certs",
    )


@pytest.mark.asyncio
async def test_authentication_fails_closed_when_oidc_is_not_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth,
        "settings",
        Settings(oidc_issuer="", oidc_audience="", oidc_jwks_url=""),
    )
    with pytest.raises(HTTPException) as error:
        await auth.get_current_user("Bearer signed-token")
    assert error.value.status_code == 503


@pytest.mark.asyncio
async def test_authentication_requires_bearer_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "settings", oidc_settings())
    with pytest.raises(HTTPException) as error:
        await auth.get_current_user(None)
    assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_authentication_uses_verified_workspace_and_role_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "settings", oidc_settings())
    monkeypatch.setattr(auth, "_jwk_client", lambda: FakeJwkClient())
    monkeypatch.setattr(
        auth.jwt,
        "decode",
        lambda *args, **kwargs: {
            "sub": "user-123",
            "workspace_id": "finance",
            "roles": ["document_reader", "document_admin"],
        },
    )

    user = await auth.get_current_user("Bearer signed-token")
    assert user.subject == "user-123"
    assert user.workspace_id == "finance"
    assert user.roles == frozenset({"document_reader", "document_admin"})


@pytest.mark.asyncio
async def test_authentication_rejects_invalid_workspace_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "settings", oidc_settings())
    monkeypatch.setattr(auth, "_jwk_client", lambda: FakeJwkClient())
    monkeypatch.setattr(
        auth.jwt,
        "decode",
        lambda *args, **kwargs: {
            "sub": "user-123",
            "workspace_id": "../other-tenant",
            "roles": ["document_reader"],
        },
    )

    with pytest.raises(HTTPException) as error:
        await auth.get_current_user("Bearer signed-token")
    assert error.value.status_code == 403
