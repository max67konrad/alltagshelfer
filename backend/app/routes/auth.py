from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)

from sqlalchemy.orm import Session

from app.auth import (
    COOKIE_SECURE,
    SESSION_COOKIE_NAME,
    SESSION_DAYS,
    authenticate_user,
    create_session,
    delete_session,
    require_user,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    LoginRequest,
    UserRead,
)


router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


DbSession = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "/login",
    response_model=UserRead,
)
def login(
    payload: LoginRequest,
    response: Response,
    db: DbSession,
):
    user = authenticate_user(
        db,
        payload.username,
        payload.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    token = create_session(
        db,
        user,
    )

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return user


@router.get(
    "/me",
    response_model=UserRead,
)
def me(
    user: Annotated[
        User,
        Depends(require_user),
    ],
):
    return user


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout(
    request: Request,
    db: DbSession,
):
    token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if token:
        delete_session(
            db,
            token,
        )

    response = Response(
        status_code=status.HTTP_204_NO_CONTENT
    )

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
    )

    return response
