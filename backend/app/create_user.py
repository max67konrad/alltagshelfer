import getpass
import sys

from sqlalchemy import select

from app.auth import hash_password
from app.database import SessionLocal
from app.models import User


def main() -> None:
    if len(sys.argv) != 2:
        print(
            "Usage: python -m app.create_user USERNAME"
        )
        raise SystemExit(1)

    username = sys.argv[1].strip().lower()

    if not username:
        raise SystemExit(
            "Username must not be empty"
        )

    password = getpass.getpass(
        "Password: "
    )

    confirmation = getpass.getpass(
        "Repeat password: "
    )

    if password != confirmation:
        raise SystemExit(
            "Passwords do not match"
        )

    if len(password) < 12:
        raise SystemExit(
            "Password must contain at least 12 characters"
        )

    with SessionLocal() as db:
        existing = db.scalar(
            select(User).where(
                User.username == username
            )
        )

        if existing is not None:
            raise SystemExit(
                "User already exists"
            )

        user = User(
            username=username,
            password_hash=hash_password(
                password
            ),
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print(
            f"Created user {user.username} with id {user.id}"
        )


if __name__ == "__main__":
    main()
