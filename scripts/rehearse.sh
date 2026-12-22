#!/usr/bin/env bash
# Run from the repository root as an unprivileged user with PostgreSQL tools on PATH.
set -euo pipefail
umask 077
unset PGHOST PGHOSTADDR PGPORT PGSERVICE PGUSER PGDATABASE PGPASSWORD PGOPTIONS
work=$(mktemp -d /tmp/civicfix.XXXXXXXX)
export PGHOST=127.0.0.1
export PGPORT=$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
export PGPASSWORD=$(python -c 'import secrets; print(secrets.token_hex(32))')
printf '%s\n' "$PGPASSWORD" > "$work/password"
initdb -D "$work/data" --auth-local=peer --auth-host=scram-sha-256 --pwfile="$work/password" --encoding=UTF8 --locale=C > "$work/init.log"
pg_ctl -D "$work/data" -l "$work/server.log" -o "-c unix_socket_directories='' -h 127.0.0.1 -p $PGPORT" -w start
trap 'pg_ctl -D "$work/data" -m fast -w stop && rm -rf -- "$work"' EXIT
export PGPASSFILE="$work/pgpass"
python - <<'PYTHON'
import os
import secrets

import psycopg
from psycopg import sql

with psycopg.connect(dbname="postgres", autocommit=True) as conn, open(
    os.environ["PGPASSFILE"], "x"
) as credentials:
    for name in ("civicfix_dev", "civicfix_test"):
        role = sql.Identifier(name)
        password = secrets.token_hex(32)
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password)))
        conn.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(role, role))
        conn.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(role))
        print(f"127.0.0.1:{os.environ['PGPORT']}:{name}:{name}:{password}", file=credentials)
PYTHON
unset PGPASSWORD
export DATABASE_URL="postgresql+psycopg://civicfix_dev@127.0.0.1:$PGPORT/civicfix_dev"
export TEST_DATABASE_URL="postgresql+psycopg://civicfix_test@127.0.0.1:$PGPORT/civicfix_test"
export FLASK_APP=backend.app:create_app
python -m flask db upgrade
python -m flask db check
python -m flask db downgrade base
python -m flask db upgrade eff26a105203
python -m scripts.rehearse_data
python - <<'PYTHON'
import os
import subprocess

from sqlalchemy import create_engine, text
from scripts.rehearse_data import snapshot

engine = create_engine(os.environ["DATABASE_URL"])
with engine.connect() as conn:
    before = snapshot(conn)
subprocess.run(["python", "-m", "flask", "db", "upgrade"], check=True)
with engine.connect() as conn:
    if snapshot(conn) != before:
        raise RuntimeError("Phase 3 upgrade changed existing records")
    if conn.scalar(text("SELECT count(*) FROM staff_access")):
        raise RuntimeError("Unexpected automatic staff enrollment")
print("Populated Phase 2 upgrade verified")
PYTHON
pg_dump -Fc -U civicfix_dev -d civicfix_dev -f "$work/dev.dump"
PGPASSWORD=$(cat "$work/password") createdb -O civicfix_dev civicfix_restore
PGPASSWORD=$(cat "$work/password") pg_restore --exit-on-error -d civicfix_restore "$work/dev.dump"
PGPASSWORD=$(cat "$work/password") python - <<'PYTHON'
import psycopg
from psycopg import sql

with psycopg.connect(dbname="civicfix_dev") as src, psycopg.connect(dbname="civicfix_restore") as dst:
    for table in ("users", "complaints", "assignments", "predictions", "status_history", "departments", "staff_access", "assignment_scope", "alembic_version"):
        query = sql.SQL("SELECT * FROM {} ORDER BY 1").format(sql.Identifier(table))
        if src.execute(query).fetchall() != dst.execute(query).fetchall():
            raise RuntimeError(f"PostgreSQL restore mismatch in {table}")
print("PostgreSQL dump and restore verified")
PYTHON
python -m pytest -q
