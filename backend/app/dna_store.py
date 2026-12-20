"""Immutable, version-pinned Function DNA definitions in the project database."""
from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4

from .dna import (
    MAX_NESTING, Call, Compiled, Definition, Function, Provenance,
    analyze, compile_calls, validate_arguments,
)
from .store import Conflict


def _latest(db: sqlite3.Connection, key: str) -> int:
    row = db.execute("SELECT MAX(version) FROM dna_functions WHERE id=?", (key,)).fetchone()
    if row[0] is None:
        raise LookupError(f"Unknown function {key}")
    return row[0]


def _get(db: sqlite3.Connection, key: str, version: int) -> Function:
    row = db.execute("SELECT data FROM dna_functions WHERE id=? AND version=?", (key, version)).fetchone()
    if row is None:
        raise LookupError(f"Missing function {key} version {version}")
    return Function.model_validate_json(row[0])


def assert_current(db: sqlite3.Connection, heads: dict[str, int]) -> None:
    """Recheck previewed library revisions inside the scene write transaction."""
    for key, expected in heads.items():
        try:
            if _latest(db, key) == expected:
                continue
        except LookupError:
            pass
        raise Conflict("A referenced function changed or was removed. Preview again.")


def _compile(db: sqlite3.Connection, calls: list[Call], owner: str | None = None
             ) -> tuple[Compiled, dict[str, int]]:
    # Heads guard a preview against later edits. The program itself always comes
    # from the exact pinned version, even after newer versions have been saved.
    heads: dict[str, int] = {}
    loaded: dict[tuple[str, int], Function] = {}

    def resolve(key: str, version: int) -> Function:
        if key not in heads:
            heads[key] = _latest(db, key)
        if (key, version) not in loaded:
            loaded[key, version] = _get(db, key, version)
        return loaded[key, version]

    def check_path(items: list[Call], ancestors: tuple[str, ...]) -> None:
        # Count saved definitions only. A transient workspace can still
        # invoke a six-level composition, subject to the DSL's total budget.
        if len(ancestors) + int(owner is not None) > MAX_NESTING:
            raise ValueError(f"Maximum composition depth is {MAX_NESTING}")
        for item in items:
            key = item.functionId
            # Check logical IDs too. An edit cannot point back to its own
            # earlier version, either directly or through another composition.
            if key == owner or key in ancestors:
                raise ValueError("Circular function dependency")
            function = resolve(key, item.version)
            if function.calls:
                check_path(function.calls, (*ancestors, key))

    check_path(calls, ())
    return compile_calls(calls, resolve), heads


class Library:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _connection(self, *, write: bool = False):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            # The complete graph, current heads and dependency edges must all
            # come from one snapshot. Serialize writers before validating.
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS dna_functions (
                    id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (id,version)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS dna_references (
                    parent TEXT NOT NULL, parent_version INTEGER NOT NULL,
                    child TEXT NOT NULL, child_version INTEGER NOT NULL,
                    PRIMARY KEY (parent,parent_version,child,child_version),
                    FOREIGN KEY (parent,parent_version)
                        REFERENCES dna_functions(id,version) ON DELETE CASCADE,
                    FOREIGN KEY (child,child_version)
                        REFERENCES dna_functions(id,version) ON DELETE RESTRICT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS dna_child ON dna_references(child,child_version)")

    def get(self, id: str, version: int | None = None) -> Function:
        with self._connection() as db:
            return _get(db, id, _latest(db, id) if version is None else version)

    def versions(self, id: str) -> list[Function]:
        with self._connection() as db:
            rows = db.execute("SELECT data FROM dna_functions WHERE id=? ORDER BY version DESC", (id,))
            items = [Function.model_validate_json(raw) for raw, in rows]
            if not items:
                raise LookupError(f"Unknown function {id}")
            return items

    def list(self, history: bool = False) -> list[Function]:
        with self._connection() as db:
            rows = db.execute("""
                SELECT data FROM dna_functions AS f
                WHERE ? OR version=(SELECT MAX(version) FROM dna_functions WHERE id=f.id)
                ORDER BY rowid DESC
            """, (history,))
            return [Function.model_validate_json(raw) for raw, in rows]

    def compile(self, calls: list[Call]) -> tuple[Compiled, dict[str, int]]:
        with self._connection() as db:
            return _compile(db, calls)

    def save(self, draft: Definition, id: str | None = None, expected: int | None = None,
             provenance: Provenance | None = None) -> Function:
        with self._connection(write=True) as db:
            if id is None:
                if expected is not None:
                    raise ValueError("A new function has no previous version")
                id, version = str(uuid4()), 1
                provenance = provenance or Provenance()
                if provenance.source == "discovered" and (draft.calls or draft.parameters):
                    raise ValueError("Save an unchanged discovery before creating a manual variant")
            else:
                current = _latest(db, id)
                if current != expected:
                    raise Conflict("Function version changed. Reload the library.")
                previous = _get(db, id, current)
                if previous.provenance.source == "discovered":
                    raise Conflict("Discovered functions are immutable. Create a manual variant.")
                if provenance is not None and provenance != previous.provenance:
                    raise ValueError("Function provenance cannot be edited")
                provenance = previous.provenance
                version = current + 1

            links = {(c.functionId, c.version) for c in draft.calls or []}
            if provenance.derivedFrom:
                original = provenance.derivedFrom
                validate_arguments(_get(db, original.functionId, original.version), original)
                links.add((original.functionId, original.version))
            if links and version > 1:
                # Deletion operates on all versions together. Include historical
                # and provenance edges so two IDs can never lock each other in.
                ancestors = db.execute("""
                    WITH RECURSIVE ancestors(id) AS (
                        SELECT ?
                        UNION SELECT parent FROM dna_references JOIN ancestors ON child=ancestors.id
                    )
                    SELECT id FROM ancestors
                """, (id,))
                children = {child for child, _ in links}
                if any(parent in children for parent, in ancestors):
                    raise ValueError("Circular function dependency")
            if draft.calls:
                info, _ = _compile(db, draft.calls, owner=id)
            else:
                info = analyze(draft.program)
            function = Function(
                id=id, version=version, createdAt=datetime.now(timezone.utc),
                name=draft.name, description=draft.description, program=info.program,
                pseudocode=info.pseudocode, reads=info.reads, writes=info.writes,
                calls=draft.calls, parameters=draft.parameters, provenance=provenance, valid=True,
            )
            db.execute("INSERT INTO dna_functions(id,version,data) VALUES(?,?,?)",
                       (id, version, function.model_dump_json()))
            db.executemany("INSERT INTO dna_references VALUES(?,?,?,?)",
                           [(id, version, child, v) for child, v in links])
            return function

    def delete(self, id: str, expected: int) -> None:
        with self._connection(write=True) as db:
            if _latest(db, id) != expected:
                raise Conflict("Function version changed. Reload the library.")
            if db.execute("SELECT 1 FROM dna_references WHERE child=? LIMIT 1", (id,)).fetchone():
                raise Conflict("A saved composition or variant references this function.")
            db.execute("DELETE FROM dna_functions WHERE id=?", (id,))
