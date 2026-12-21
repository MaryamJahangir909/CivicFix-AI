"""Staff sign-in checks. Case-level authorization belongs in the case service."""
from sqlalchemy.orm import joinedload, load_only
from werkzeug.security import check_password_hash, generate_password_hash

from backend.models import StaffAccess, User, db


def set_password(user, password):
    if not isinstance(password, str) or not 15 <= len(password) <= 256:
        raise ValueError("Use a password between 15 and 256 characters.")
    user.password_hash = generate_password_hash(password, method="scrypt:32768:8:3")


def eligible(user):
    if user is None or not user.staff_access or not user.staff_access.enabled:
        return False
    access = user.staff_access
    if user.role == "system_admin":
        return access.department_id is None and access.department is None
    if user.role in {"department_admin", "staff"}:
        return access.department is not None and bool(access.department.active)
    return False


def identity_query():
    return db.select(User).execution_options(populate_existing=True).options(
        load_only(User.id, User.username, User.role, User.password_hash),
        joinedload(User.staff_access).joinedload(StaffAccess.department),
    )


def authenticate(username, password):
    if not isinstance(username, str) or not 1 <= len(username) <= 80:
        return None
    if not isinstance(password, str) or not 1 <= len(password) <= 256:
        return None
    user = db.session.scalar(identity_query().filter_by(username=username))
    if not user or not user.password_hash.startswith("scrypt:32768:8:3$"):
        # Perform comparable work for unknown or legacy accounts.
        generate_password_hash(password, method="scrypt:32768:8:3")
        return None
    if check_password_hash(user.password_hash, password) and eligible(user):
        return user
    return None
