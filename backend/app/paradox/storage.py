"""Versioned requirements and durable analysis snapshots, separate from the city."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4

from ..store import Conflict
from .constraints import Constraint, Draft


class Archive:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            yield db

    def initialize(self):
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS requirements (
                    id TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL,
                    PRIMARY KEY(id, version)
                );
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, status TEXT NOT NULL,
                    subject TEXT NOT NULL, data TEXT NOT NULL,
                    name TEXT, regression INTEGER NOT NULL DEFAULT 0
                );
            """)

    def write(self, draft: Draft, key: str | None = None, expected: int | None = None) -> Constraint:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            created = datetime.now(timezone.utc)
            version = 1
            if key:
                row = db.execute("SELECT data FROM requirements WHERE id=? ORDER BY version DESC LIMIT 1",
                                 (key,)).fetchone()
                if not row:
                    raise LookupError("Requirement not found.")
                prior = Constraint.model_validate_json(row[0])
                if prior.version != expected:
                    raise Conflict("Requirement changed. Reload its latest version first.")
                version = prior.version + 1
                created = prior.createdAt
            item = Constraint(**dict(draft), id=key or str(uuid4()), version=version, createdAt=created)
            db.execute("INSERT INTO requirements VALUES (?,?,?)", (item.id, version, item.model_dump_json()))
            return item

    def rules(self, key: str | None = None) -> list[Constraint]:
        with self.connection() as db:
            rows = db.execute("SELECT data FROM requirements WHERE id=? ORDER BY version DESC",(key,)) if key else db.execute("""
                SELECT data FROM requirements r WHERE version=(
                    SELECT MAX(version) FROM requirements WHERE id=r.id)
                ORDER BY rowid DESC""")
            return [Constraint.model_validate_json(row[0]) for row in rows]

    def rule(self, key: str, version: int) -> Constraint:
        with self.connection() as db:
            row = db.execute("SELECT data FROM requirements WHERE id=? AND version=?", (key,version)).fetchone()
            if not row:
                raise LookupError("Requirement version not found.")
            return Constraint.model_validate_json(row[0])

    def record(self, report):
        with self.connection() as db:
            db.execute("INSERT INTO analyses(id,created,status,subject,data) VALUES(?,?,?,?,?)",
                       (report.id, report.createdAt.isoformat(), report.status, report.plan.name, report.model_dump_json()))
            db.execute("""DELETE FROM analyses WHERE name IS NULL AND rowid NOT IN
                       (SELECT rowid FROM analyses WHERE name IS NULL ORDER BY rowid DESC LIMIT 24)""")

    def history(self):
        with self.connection() as db:
            return [dict(id=i,createdAt=t,status=s,subject=p,name=n,regression=bool(r))
                    for i,t,s,p,n,r in db.execute(
                        "SELECT id,created,status,subject,name,regression FROM analyses ORDER BY rowid DESC")]

    def save(self, key: str, name: str, regression: bool):
        with self.connection() as db:
            changed = db.execute("UPDATE analyses SET name=?,regression=MAX(regression,?) WHERE id=?",
                                 (name.strip(), int(regression), key))
            if not changed.rowcount:
                raise LookupError("Unknown or expired report.")

    def load(self, key: str):
        from .engine import Report
        with self.connection() as db:
            row = db.execute("SELECT data FROM analyses WHERE id=?", (key,)).fetchone()
            if not row:
                raise LookupError("Unknown or expired report.")
            return Report.model_validate_json(row[0])
