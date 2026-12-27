"""FastAPI dependencies for auth — accepts JWT or MCP bearer token."""
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database.base import get_db
from app.models.user import User
from app.repositories.user import get_mcp_token_record, get_user_by_id

bearer_scheme = HTTPBearer(auto_error=False)


def resolve_user_from_token(token: str, db: Session) -> Optional[User]:
    """Resolve an active User from either a JWT access token or an MCP bearer token."""
    if not token:
        return None
    # 1. Try JWT
    payload = decode_access_token(token)
    if payload and payload.get("sub") is not None:
        try:
            user = get_user_by_id(db, int(payload["sub"]))
            if user and user.is_active:
                return user
        except (TypeError, ValueError):
            pass

    # 2. Try persistent MCP bearer token
    mcp_rec = get_mcp_token_record(db, token)
    if mcp_rec:
        user = get_user_by_id(db, mcp_rec.user_id)
        if user and user.is_active:
            return user

    return None


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = resolve_user_from_token(credentials.credentials, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_user_from_mcp_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    return get_current_user(credentials, db)
