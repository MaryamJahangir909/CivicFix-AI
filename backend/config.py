import os
import secrets
from pathlib import Path

INSTANCE_DIR = Path(__file__).resolve().parent / "instance"
DATABASE_PATH = INSTANCE_DIR / "civicfix.db"


def development_config():
    return {
        "SECRET_KEY": os.getenv("SECRET_KEY") or secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL") or f"sqlite:///{DATABASE_PATH}",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    }
