import hashlib
import hmac
import os
import secrets

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, status
from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuthSession, User


SESSION_COOKIE_NAME = os.getenv(
    "AUTH_COOKIE_NAME",
    "ideas_session",
)

SESSION_DAYS = int(
    os.getenv(
        "AUTH_SESSION_DAYS",
        "30",
    )
)

COOKIE_SECURE = os.getenv(
    "AUTH_COOKIE_SECURE",
    "false",
).lower() in {
    "1",
    "true",
    "yes",
    "on",
}

INTERNAL_API_KEY = os.getenv(
    "INTERNAL_API_KEY",
    "",
)


password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash(
    "this-is-not-a-real-password"
)


@dataclass
class AuthContext:
    kind: Literal["user", "service"]
    user: User | None


DbSession = Annotated[
    Session,
    Depends(get_db),
]


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str,
) -> bool:
    return password_hasher.verify(
        password,
        password_hash,
    )


def authenticate_user(
    db: Session,
    username: str,
    password: str,
) -> User | None:
    normalized_username = username.strip().lower()

    user = db.scalar(
        select(User).where(
            User.username == normalized_username,
            User.is_active.is_(True),
        )
    )

    if user is None:
        verify_password(
            password,
            DUMMY_HASH,
        )
        return None

    if not verify_password(
        password,
        user.password_hash,
    ):
        return None

    return user


def hash_session_token(
    token: str,
) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_session(
    db: Session,
    user: User,
) -> str:
    now = datetime.now(
        timezone.utc
    )

    db.execute(
        delete(AuthSession).where(
            AuthSession.expires_at <= now
        )
    )

    raw_token = secrets.token_urlsafe(
        32
    )

    session = AuthSession(
        user_id=user.id,
        token_hash=hash_session_token(
            raw_token
        ),
        expires_at=(
            now
            + timedelta(
                days=SESSION_DAYS
            )
        ),
    )

    db.add(session)
    db.commit()

    return raw_token


def delete_session(
    db: Session,
    raw_token: str,
) -> None:
    db.execute(
        delete(AuthSession).where(
            AuthSession.token_hash
            == hash_session_token(raw_token)
        )
    )

    db.commit()


def require_auth(
    request: Request,
    db: DbSession,
) -> AuthContext:
    internal_key = request.headers.get(
        "X-Internal-API-Key"
    )

    if (
        internal_key
        and INTERNAL_API_KEY
        and hmac.compare_digest(
            internal_key,
            INTERNAL_API_KEY,
        )
    ):
        return AuthContext(
            kind="service",
            user=None,
        )

    raw_token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    now = datetime.now(
        timezone.utc
    )

    user = db.scalar(
        select(User)
        .join(
            AuthSession,
            AuthSession.user_id == User.id,
        )
        .where(
            AuthSession.token_hash
            == hash_session_token(
                raw_token
            ),
            AuthSession.expires_at > now,
            User.is_active.is_(True),
        )
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
        )

    return AuthContext(
        kind="user",
        user=user,
    )


def require_user(
    auth: Annotated[
        AuthContext,
        Depends(require_auth),
    ],
) -> User:
    if (
        auth.kind != "user"
        or auth.user is None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User login required",
        )

    return auth.user
