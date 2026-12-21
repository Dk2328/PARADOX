"""Durable, scoped verification certificates, separate from the scene."""
from fastapi import APIRouter

from .compositions import checked
from .models import Identifier
from .paradox.routes import Workers
from .paradox.storage import Archive
from .repair.context import manuals
from .verification import Certificate, Request, prepare, verify


class Certificates(Archive):
    def initialize(self):
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS verification_reports(
                id TEXT PRIMARY KEY, subject TEXT NOT NULL, stamp TEXT NOT NULL, name TEXT NOT NULL,
                status TEXT NOT NULL, data TEXT NOT NULL)""")

    def record(self,c):
        with self.connection() as db:
            db.execute("INSERT INTO verification_reports VALUES(?,?,?,?,?,?)",
                (c.id,c.fingerprint(),c.timestamp.isoformat(),c.plan.name,c.status,c.model_dump_json()))

    def get(self,key,store):
        with self.connection() as db:
            row=db.execute("SELECT data FROM verification_reports WHERE id=?",(key,)).fetchone()
            if not row:
                raise LookupError("Verification report not found.")
            c=Certificate.model_validate_json(row[0])
            last=db.execute("SELECT data FROM verification_reports WHERE subject=? ORDER BY rowid DESC LIMIT 1",
                            (c.fingerprint(),)).fetchone()
            latest=Certificate.model_validate_json(last[0])
            c.stale=(c.ruleHeads!=dict(db.execute("SELECT id,MAX(version) FROM requirements GROUP BY id"))
                     or c.request.domains!=latest.request.domains or c.request.rules!=latest.request.rules
                     or c.request.demonstrationIds!=latest.request.demonstrationIds)
            for ref in c.plan.versions:
                if db.execute("SELECT MAX(version) FROM dna_functions WHERE id=?",(ref.id,)).fetchone()[0]!=ref.version:
                    c.stale=True
        if c.evidence:
            events=manuals(store.load())
            for e in c.evidence:
                if e.kind=="manual" and (e.id not in events or
                        (events[e.id].before,events[e.id].after)!=(e.before,e.after)):
                    c.stale=True
        return c


def verification_routes(store,library,archive,repairs,certificates, *, pools=None):
    router=APIRouter(prefix="/api/verification",tags=["Verification Laboratory"])
    workers=Workers(certificates)
    if pools is not None:
        pools.append(workers)

    @router.post("/scope")
    def scope(request:Request):
        with checked():
            c=prepare(request,store,library,archive,repairs).cert
            return dict(roles=[b.id for b in c.roles],domains=c.request.domains,
                        rules=c.rules,evidence=c.evidence,plan=c.plan)

    @router.post("/jobs",status_code=202)
    def start(request:Request):
        with checked():
            return workers.start(prepare(request,store,library,archive,repairs),compute=verify)

    @router.get("/jobs/{key}")
    def status(key:Identifier):
        return workers.get(key)

    @router.delete("/jobs/{key}")
    def cancel(key:Identifier):
        return workers.get(key,True)

    @router.get("/reports")
    def history():
        with certificates.connection() as db:
            return [dict(id=i,timestamp=t,name=n,status=s) for i,t,n,s in db.execute(
                "SELECT id,stamp,name,status FROM verification_reports ORDER BY rowid DESC")]

    @router.get("/reports/{key}")
    def report(key:Identifier)->Certificate:
        with checked():
            return certificates.get(key,store)
    return router
