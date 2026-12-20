"""One SQLite row holds an atomic snapshot of this single-user project."""

from contextlib import closing
from pathlib import Path
import sqlite3

from .generator import default_scene
from .models import Scene


class Conflict(Exception):
    """The caller's state differs from the current stored state."""


class SceneStore:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS scene (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    revision INTEGER NOT NULL,
                    snapshot TEXT NOT NULL
                )
            """)
            db.execute("CREATE TABLE IF NOT EXISTS programs (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS traces (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS teaching_sessions (id TEXT PRIMARY KEY, revision INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS discovered_rules (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS active_sessions (
                    id TEXT PRIMARY KEY,
                    version INTEGER NOT NULL,
                    snapshot TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    updated INTEGER UNIQUE NOT NULL
                )
            """)
            db.execute(
                "INSERT OR IGNORE INTO scene VALUES(1,0,?)",
                (default_scene().model_dump_json(),),
            )

    def load(self) -> Scene:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT snapshot FROM scene WHERE id=1").fetchone()
        return Scene.model_validate_json(row[0])

    def commit(self, scene: Scene, expected_revision: int,
               trace: tuple[str,str] | None = None, *, heads: dict[str,int] | None = None,
               on_commit=None) -> Scene:
        saved = scene.model_copy(update={"revision": expected_revision + 1})
        # Compare and write in a single statement, even across uvicorn workers.
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute(
                "UPDATE scene SET snapshot=?, revision=? WHERE id=1 AND revision=?",
                (saved.model_dump_json(), saved.revision, expected_revision),
            )
            if result.rowcount != 1:
                raise Conflict("Scene changed elsewhere. Reload before editing again.")
            if heads is not None:
                # The scene CAS has acquired the SQLite write lock. A concurrent
                # function update must precede this check or follow our commit.
                from .dna_store import assert_current
                assert_current(db, heads)
            if trace:
                self._insert_trace(db, *trace)
            if on_commit is not None:
                on_commit(db)
        return saved

    @staticmethod
    def _insert_trace(db: sqlite3.Connection, key: str, data: str) -> None:
        db.execute("INSERT INTO traces(id, data) VALUES(?,?)", (key,data))
        db.execute("DELETE FROM traces WHERE rowid NOT IN (SELECT rowid FROM traces ORDER BY rowid DESC LIMIT 32)")

    def add_trace(self, key: str, data: str) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            self._insert_trace(db, key, data)

    def trace(self, key: str) -> str | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT data FROM traces WHERE id=?", (key,)).fetchone()
        return row[0] if row else None

    def add_program(self, key: str, data: str) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO programs(id, data) VALUES(?,?)", (key,data))

    def programs(self, key: str | None = None) -> list[str]:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT data FROM programs WHERE id=?", (key,)) if key else db.execute(
                "SELECT data FROM programs ORDER BY rowid DESC")
            return [row[0] for row in rows]

    def start_teaching(self, key: str, revision: int) -> None:
        # Session membership is explicit. Never assume all edits after this
        # revision are training examples, even in a single-user project.
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute(
                "INSERT INTO teaching_sessions(id,revision) SELECT ?,revision FROM scene WHERE id=1 AND revision=?",
                (key, revision),
            )
            if result.rowcount != 1:
                raise Conflict("Scene changed elsewhere. Reload before teaching.")

    def has_session(self, key: str) -> bool:
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT 1 FROM teaching_sessions WHERE id=?", (key,)).fetchone() is not None

    def add_discovered_rule(self, key: str, data: str, revision: int) -> None:
        # Rechecking a search can take time. Avoid saving a rule from a
        # superseded or reset scene if another writer committed meanwhile.
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute(
                "INSERT INTO discovered_rules(id,data) SELECT ?,? FROM scene WHERE id=1 AND revision=?",
                (key, data, revision),
            )
            if result.rowcount != 1:
                raise Conflict("Scene changed during discovery. Reload and discover again.")

    def discovered_rules(self, key: str | None = None) -> list[str]:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT data FROM discovered_rules WHERE id=?", (key,)) if key else db.execute(
                "SELECT data FROM discovered_rules ORDER BY rowid DESC")
            return [row[0] for row in rows]

    def create_active(self, key: str, version: int, snapshot: str, summary: str, scene_revision: int) -> None:
        # Only creation depends on the city. Later clarifications use the
        # session's original snapshots, even after closing an unsaved editor.
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute("""
                INSERT INTO active_sessions(id,version,snapshot,summary,updated)
                SELECT ?,?,?,?,(SELECT COALESCE(MAX(updated),0)+1 FROM active_sessions)
                FROM scene WHERE id=1 AND revision=?
            """, (key, version, snapshot, summary, scene_revision))
            if result.rowcount != 1:
                raise Conflict("Scene changed during question generation. Reload and start again.")

    def active_snapshot(self, key: str) -> str | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT snapshot FROM active_sessions WHERE id=?", (key,)).fetchone()
            return row[0] if row else None

    def active_summaries(self) -> list[str]:
        with closing(sqlite3.connect(self.path)) as db:
            return [row[0] for row in db.execute("SELECT summary FROM active_sessions ORDER BY updated DESC")]

    def advance_active(self, key: str, version: int, snapshot: str, summary: str, expected: int) -> None:
        # Atomic comparison after the potentially long search. The monotonic
        # update counter keeps the resume list ordered even for rapid writes.
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute("""
                UPDATE active_sessions SET version=?, snapshot=?, summary=?,
                    updated=(SELECT MAX(updated)+1 FROM active_sessions)
                WHERE id=? AND version=?
            """, (version, snapshot, summary, key, expected))
            if result.rowcount != 1:
                raise Conflict("Another answer changed this session. Reload the session.")

    def add_confirmed_rule(self, key: str, data: str, active_id: str, version: int) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute("""
                INSERT INTO discovered_rules(id,data)
                SELECT ?,? FROM active_sessions WHERE id=? AND version=?
            """, (key, data, active_id, version))
            if result.rowcount != 1:
                raise Conflict("Session changed during verification. Reload before saving.")
