from uuid import UUID

from fastapi import HTTPException

from app.documents import repository
from app.security.auth import AuthenticatedUser


def require_role(user: AuthenticatedUser, *roles: str) -> None:
    if not user.roles.intersection(roles):
        raise HTTPException(status_code=403, detail="Insufficient role")


def require_document_access(
    user: AuthenticatedUser,
    document_id: UUID,
    permission: str,
) -> None:
    if "document_admin" in user.roles:
        exists = repository.document_exists(
            workspace_id=user.workspace_id,
            document_id=document_id,
        )
        if exists:
            return
    elif repository.has_document_permission(
        workspace_id=user.workspace_id,
        document_id=document_id,
        subject=user.subject,
        permission=permission,
    ):
        return
    raise HTTPException(status_code=404, detail="Document not found")
