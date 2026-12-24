"""Synthetic fixtures only. Run via scripts/rehearse.sh in a disposable cluster."""
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError

from backend.models import Assignment, Complaint, Prediction, StatusHistory, User, db

# Keep the Phase 2 importer scoped to the original SQLite schema.
TABLES = [model.__table__ for model in (User, Complaint, Prediction, Assignment, StatusHistory)]


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def seed(path):
    engine = create_engine(f"sqlite:///{path}")
    db.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(User.__table__.insert().values(
            id=7, username="fixture", email="demo@example.invalid",
            password_hash="disabled", role="staff"))
        for cid, category in [(10, "ENCAMPMENT"), (42, "HEAT/HOT WATER")]:
            conn.execute(Complaint.__table__.insert().values(
                id=cid, reference_number=f"CF-DEMO-{cid}", complaint_type=category,
                user_id=None if cid == 10 else 7, description="نمونہ",
                status="submitted" if cid == 10 else "in_progress"))
            conn.execute(Prediction.__table__.insert().values(
                id=cid, complaint_id=cid, model_version="fixture",
                prediction_status="human_review" if cid == 10 else "predicted",
                recommended_agency=None if cid == 10 else "HPD"))
        for aid, agency in [(3, "HPD"), (8, "OTHER")]:
            conn.execute(Assignment.__table__.insert().values(
                id=aid, complaint_id=42, agency=agency, assigned_by=7))
        conn.execute(StatusHistory.__table__.insert().values(
            id=11, complaint_id=42, old_status="submitted", new_status="in_progress",
            changed_by=7, note="Synthetic note"))
    engine.dispose()


def backup(source, destination):
    with closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)
        check(dst.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")
        check(not dst.execute("PRAGMA foreign_key_check").fetchall(), "SQLite orphan")


def snapshot(conn):
    # Only the generated fixture is known to use naive UTC in SQLite.
    def utc(value):
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    return {table.name: [
        {k: utc(v) for k, v in row.items()}
        for row in conn.execute(select(*[
            col for col in table.c
            if col.name not in {"decision_reason", "model_score", "score_threshold"}
        ]).order_by(table.c.id)).mappings()
    ] for table in TABLES}


def transfer(engine, rows):
    with engine.begin() as conn:
        check(not any(snapshot(conn).values()), "Target must be empty")
        for table in TABLES:
            records = rows[table.name]
            if records:
                conn.execute(table.insert(), records)
            # Names come exclusively from the five application tables.
            next_id = max((r["id"] for r in records), default=0) + 1
            conn.execute(text(f"ALTER SEQUENCE {table.name}_id_seq RESTART WITH {next_id}"))
        check(snapshot(conn) == rows, "Row comparison failed")


def main():
    target = create_engine(os.environ["DATABASE_URL"], hide_parameters=True)
    check(target.url.database == "civicfix_dev" and target.url.host == "127.0.0.1"
          and target.url.port == int(os.environ["PGPORT"]), "Unexpected target")
    with TemporaryDirectory() as folder:
        original, copy, restored = [Path(folder) / f"{name}.db"
                                    for name in ("fixture", "backup", "restored")]
        seed(original)
        backup(original, copy)
        backup(copy, restored)
        snapshots = []
        for path in (original, copy, restored):
            source = create_engine(f"sqlite:///{path}")
            with source.connect() as conn:
                snapshots.append(snapshot(conn))
            source.dispose()
        rows = snapshots[2]
        check(rows == snapshots[0] == snapshots[1], "Backup or restore mismatch")

    for table, field, value, code in [
        ("status_history", "complaint_id", 999, "23503"),
        ("complaints", "reference_number", "CF-DEMO-10", "23505"),
    ]:
        invalid = {name: [dict(row) for row in records] for name, records in rows.items()}
        invalid[table][-1][field] = value
        try:
            transfer(target, invalid)
        except IntegrityError as error:
            check(error.orig.sqlstate == code, "Unexpected constraint failure")
        else:
            raise RuntimeError("Invalid input accepted")
        with target.connect() as conn:
            check(not any(snapshot(conn).values()), "Partial import survived rollback")

    transfer(target, rows)
    with target.connect() as conn:
        check(snapshot(conn) == rows, "Committed rows differ")
        for table in TABLES:
            next_id = conn.scalar(text(f"SELECT nextval('{table.name}_id_seq')"))
            check(next_id == rows[table.name][-1]["id"] + 1, "Sequence mismatch")
    print("Backup, restore, rollback, constraints, sequences and all values verified")
    print({name: len(records) for name, records in rows.items()})


if __name__ == "__main__":
    main()
