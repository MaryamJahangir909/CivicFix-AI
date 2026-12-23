import os
import secrets
from pathlib import Path

INSTANCE_DIR = Path(__file__).resolve().parent / "instance"
DATABASE_PATH = INSTANCE_DIR / "civicfix.db"


def development_config():
    return {
        "ROUTING_RELEASE": os.getenv("CIVNAVA_ROUTING_RELEASE", "legacy"),
        "SESSION_COOKIE_NAME": "civicfix_session",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.getenv("CIVICFIX_HTTPS") == "1",
        "PERMANENT_SESSION_LIFETIME": 1800,
        "SESSION_REFRESH_EACH_REQUEST": False,
        "SECRET_KEY": os.getenv("SECRET_KEY") or secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL") or f"sqlite:///{DATABASE_PATH}",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    }
