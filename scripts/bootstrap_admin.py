"""One-time local administrator provisioning for the CivicFix development database."""
from getpass import getpass
import re
import sys

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from backend.models import StaffAccess, User
from backend.services.identity import set_password


def provision(engine, username, email, password):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,80}", username):
        raise ValueError("Choose 3–80 letters, numbers, dots, underscores or hyphens.")
    if len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid account email.")
    user = User(username=username, email=email, role="system_admin")
    set_password(user, password)
    with Session(engine) as session, session.begin():
        target = session.execute(text(
            "SELECT current_database(), current_user, current_schema()"
        )).one()
        if tuple(target) != ("civicfix_dev", "civicfix_migrator", "public"):
            raise ValueError("Unexpected database, role or schema.")
        if session.scalar(text("SELECT version_num FROM public.alembic_version")) != "d93c2ea67f10":
            raise ValueError("Expected Phase 3A migration.")
        session.execute(text("LOCK TABLE public.users IN SHARE ROW EXCLUSIVE MODE"))
        if session.scalar(select(User.id).where(User.role == "system_admin").limit(1)) is not None:
            raise ValueError("Administrator already exists. No changes made.")
        if session.scalar(select(User.id).where(
            (User.username == username) | (User.email == email)
        ).limit(1)) is not None:
            raise ValueError("Username or email already exists.")
        session.add(StaffAccess(user=user, enabled=True))
        session.flush()
        session.execute(text(
            "GRANT SELECT (id, username, role, password_hash) ON public.users TO civicfix_app"
        ))
        session.execute(text(
            "GRANT SELECT ON public.staff_access, public.departments TO civicfix_app"
        ))


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run interactively in a terminal.")
    username = input("New CivicFix username: ").strip()
    email = input("Administrator email: ").strip()
    db_password = getpass("PostgreSQL civicfix_migrator password: ")
    password = getpass("New CivicFix password (15–256 characters): ")
    if not db_password or password == db_password or password != getpass("Confirm CivicFix password: "):
        raise SystemExit("Check password confirmation and use a separate password.")
    url = URL.create("postgresql+psycopg", username="civicfix_migrator",
                     password=db_password, host="127.0.0.1", port=5432, database="civicfix_dev")
    engine = create_engine(url, hide_parameters=True)
    try:
        provision(engine, username, email, password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except Exception as exc:
        raise SystemExit(f"Setup failed ({type(exc).__name__}). Verify database access.") from None
    finally:
        engine.dispose()
    print("Administrator created. Runtime identity read permissions granted.")


if __name__ == "__main__":
    main()
