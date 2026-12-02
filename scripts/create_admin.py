"""Create or promote an admin user.

Run from the project root: python -m scripts.create_admin EMAIL PASSWORD
"""

import sys

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.repositories import users as user_repo


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m scripts.create_admin EMAIL PASSWORD")
    email, password = sys.argv[1], sys.argv[2]
    if len(password) < 8:
        sys.exit("Password must have at least 8 characters")
    with SessionLocal() as db:
        user = user_repo.get_by_email(db, email)
        if user is None:
            user_repo.create(db, email, hash_password(password), role="admin")
        else:
            user.role = "admin"
            user.password_hash = hash_password(password)
            db.commit()
    print(f"Admin ready: {email}")


if __name__ == "__main__":
    main()
