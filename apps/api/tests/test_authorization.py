from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.documents import repository
from app.routes.documents import _require_role
from app.security.auth import AuthenticatedUser
from app.security.authorization import require_document_access


def test_document_access_returns_not_found_for_unshared_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(repository, "has_document_permission", lambda **kwargs: False)
    user = AuthenticatedUser(
        subject="user-a",
        workspace_id="workspace-a",
        roles=frozenset({"document_reader"}),
    )
    with pytest.raises(HTTPException) as error:
        require_document_access(user, uuid4(), "read")
    assert error.value.status_code == 404


def test_document_admin_bypass_remains_workspace_scoped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def exists(**kwargs: object) -> bool:
        calls.append(kwargs)
        return True

    monkeypatch.setattr(repository, "document_exists", exists)
    user = AuthenticatedUser(
        subject="admin-a",
        workspace_id="workspace-a",
        roles=frozenset({"document_admin"}),
    )
    document_id = uuid4()
    require_document_access(user, document_id, "read")
    assert calls == [{"workspace_id": "workspace-a", "document_id": document_id}]


def test_document_acl_management_requires_writer_or_admin() -> None:
    reader = AuthenticatedUser(
        subject="reader-a",
        workspace_id="workspace-a",
        roles=frozenset({"document_reader"}),
    )
    writer = AuthenticatedUser(
        subject="writer-a",
        workspace_id="workspace-a",
        roles=frozenset({"document_writer"}),
    )
    admin = AuthenticatedUser(
        subject="admin-a",
        workspace_id="workspace-a",
        roles=frozenset({"document_admin"}),
    )

    with pytest.raises(HTTPException) as error:
        _require_role(reader, "document_writer", "document_admin")
    assert error.value.status_code == 403
    _require_role(writer, "document_writer", "document_admin")
    _require_role(admin, "document_writer", "document_admin")
