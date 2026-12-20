"""Immutable repair runs, explicitly named versions and single-use approval records."""
from datetime import datetime, timezone
import json

from ..dna import Function, Provenance, analyze
from ..dna_store import assert_current
from ..paradox.storage import Archive
from ..store import Conflict
from .models import Context, Result, uid
from .validation import sequence


def current(db,ctx):
    assert_current(db,ctx.heads)
    versions=dict(db.execute("SELECT id,MAX(version) FROM requirements GROUP BY id"))
    if ctx.ruleHeads!=versions:
        raise Conflict("Requirements changed. Run a new analysis and repair search.")


class Repairs(Archive):
    def initialize(self):
        with self.connection() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS repair_runs (
                id TEXT PRIMARY KEY, source TEXT NOT NULL, subject TEXT NOT NULL,
                created TEXT NOT NULL, status TEXT NOT NULL, context TEXT NOT NULL, result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS repair_versions (
                name TEXT NOT NULL, version INTEGER NOT NULL, run TEXT NOT NULL, candidate TEXT NOT NULL,
                function_id TEXT, PRIMARY KEY(name,version));
            CREATE TABLE IF NOT EXISTS repair_previews (
                id TEXT PRIMARY KEY, run TEXT NOT NULL, candidate TEXT NOT NULL, targets TEXT NOT NULL,
                fingerprint TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS repair_applications (
                id TEXT PRIMARY KEY, run TEXT NOT NULL, candidate TEXT NOT NULL,
                revision INTEGER NOT NULL, preview TEXT UNIQUE NOT NULL);
            """)

    def record_run(self,ctx,result):
        with self.connection() as db:
            db.execute("INSERT INTO repair_runs VALUES(?,?,?,?,?,?,?)",
                       (result.id,ctx.report.id,ctx.report.plan.name,result.createdAt.isoformat(),
                        result.status,ctx.model_dump_json(),result.model_dump_json()))

    def get(self,key):
        with self.connection() as db:
            row=db.execute("SELECT context,result FROM repair_runs WHERE id=?",(key,)).fetchone()
        if not row:
            raise LookupError("Repair run not found.")
        return Context.model_validate_json(row[0]),Result.model_validate_json(row[1])

    def history(self):
        with self.connection() as db:
            saved={}
            for run,cid,name,v,fn in db.execute(
                    "SELECT run,candidate,name,version,function_id FROM repair_versions ORDER BY rowid DESC"):
                saved.setdefault(run,[]).append(dict(candidateId=cid,name=name,version=v,functionId=fn))
            return [dict(id=k,reportId=src,subject=name,createdAt=created,status=status,saved=saved.get(k,[]))
                    for k,src,name,created,status in db.execute(
                    "SELECT id,source,subject,created,status FROM repair_runs ORDER BY rowid DESC")]

    def remember(self,key,run,cid,targets,fingerprint,ctx):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current(db,ctx)
            db.execute("INSERT INTO repair_previews VALUES(?,?,?,?,?)",
                        (key,run,cid,json.dumps(targets),fingerprint))
            db.execute("DELETE FROM repair_previews WHERE rowid NOT IN "
                       "(SELECT rowid FROM repair_previews ORDER BY rowid DESC LIMIT 32)")

    def preview(self,preview,run,cid):
        with self.connection() as db:
            row=db.execute("SELECT targets,fingerprint FROM repair_previews WHERE id=? AND run=? AND candidate=?",
                           (preview,run,cid)).fetchone()
        if not row:
            raise Conflict("Unknown, expired or consumed preview. Preview this repair again.")
        return json.loads(row[0]),row[1]

    def save_version(self,run,candidate,ctx,name):
        # ID-specific instructions must retain their targets. Only a uniform
        # program can be represented faithfully as an ordinary DNA definition.
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current(db,ctx)
            name=name.strip()
            v=db.execute("SELECT IFNULL(MAX(version),0)+1 FROM repair_versions WHERE name=?",
                         (name,)).fetchone()[0]
            key=None
            if all(o.ids is None for o in candidate.operations):
                key=uid()
                info=analyze(sequence(candidate.operations))
                fn=Function(id=key,version=1,name=name,description=f"Repair v{v} · {run} · {candidate.id}",
                            createdAt=datetime.now(timezone.utc),provenance=Provenance(),valid=True,
                            parameters=[],calls=None,**dict(info))
                db.execute("INSERT INTO dna_functions(id,version,data) VALUES(?,?,?)",
                           (key,1,fn.model_dump_json()))
            db.execute("INSERT INTO repair_versions VALUES(?,?,?,?,?)",(name,v,run,candidate.id,key))
        return dict(name=name,version=v,functionId=key)
