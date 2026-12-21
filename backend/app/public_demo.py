"""Optional single-process, browser-isolated demo. Never opens the local project."""
from collections import deque
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from dataclasses import dataclass, field
import asyncio
import json
import logging
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from time import monotonic, process_time

from starlette.applications import Starlette
from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.staticfiles import StaticFiles

from .main import create_app

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
COOKIE = "paradox_demo"
VIEW_SECONDS = 120
IDLE_SECONDS = 600
SWEEP_SECONDS = 15
LOG = logging.getLogger("uvicorn.error")
NOTICE = """<style>#root>.studio,#root>.fatal{height:calc(100dvh - 26px)}</style>
<div role="note" data-temporary-demo style="height:26px;text-align:center;font:12px/26px system-ui;background:#212a3c;color:#cde7ff;white-space:nowrap">
Temporary demo · <span id="demo-status">Sample data only</span>
<a id="new-demo" hidden href="/" style="color:#8be8f8">Reload</a>
<button id="end-demo" hidden style="padding:0 4px;color:#8be8f8;font:inherit;text-decoration:underline;background:none;border:0;cursor:pointer">End session</button></div>"""
BODY_LIMIT = 1024 * 1024
JOBS = {
    "/api/paradox/search": ("budget", dict(candidates=128, timeoutMs=3000, solverMs=1000, maxPairs=12000)),
    "/api/paradox/analyze": ("budget", dict(maxPairs=12000)),
    "/api/repairs/search": ("policy", dict(candidates=48, tests=8, timeoutMs=6000, solverMs=700)),
    "/api/verification/jobs": (None, dict(samples=64, timeoutMs=3000)),
}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                               "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


@dataclass
class Limits:
    requests: deque = field(default_factory=deque)
    writes: deque = field(default_factory=deque)
    jobs: deque = field(default_factory=deque)
    searches: deque = field(default_factory=deque)

    def allow(self, now, write, job, scale, synthesis=False):
        checks = [(self.requests, 300)]
        if write:
            checks.append((self.writes, 60))
        if job:
            checks.append((self.jobs, 6))
        if synthesis:
            checks.append((self.searches, 18))
        for queue, limit in checks:
            while queue and queue[0] <= now - 60:
                queue.popleft()
            if len(queue) >= limit * scale:
                return False
        for queue, _ in checks:
            queue.append(now)
        return True


@dataclass
class Visitor:
    app: Starlette
    db: Path
    stack: AsyncExitStack
    touched: float
    limits: Limits = field(default_factory=Limits)
    active: int = 0
    edited: bool = False
    generation: str = field(default_factory=lambda: secrets.token_urlsafe(12))

    def busy(self):
        return self.active or any(pool.running() for pool in self.app.state.worker_pools)

    def expired(self, now):
        return now - self.touched >= (IDLE_SECONDS if self.edited else VIEW_SECONDS) and not self.busy()


def usage(event, count):
    # Linux process totals only. No visitor identifiers, data or network addresses.
    try:
        stats = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines()
                     if line.startswith(("VmRSS:", "VmHWM:")))
        LOG.info("demo %s slots=%d rss=%s peak=%s cpu=%.3fs", event, count,
                 stats["VmRSS"].strip(), stats["VmHWM"].strip(), process_time())
    except (OSError, KeyError):
        pass


async def read_body(request):
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > BODY_LIMIT:
            raise OverflowError
        raw.extend(part)
    if raw:
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Expected a JSON object.")
        path = request.scope["path"].rstrip("/")
        if path in JOBS:
            key, caps = JOBS[path]
            obj = value.get(key, {}) if key else value
            if not isinstance(obj, dict):
                raise ValueError("Check the search settings.")
            for option, maximum in caps.items():
                if type(obj.get(option, 0)) is not int or obj.get(option, 0) > maximum:
                    raise ValueError(f"Public demo limit for {option} is {maximum}.")
        scene = value.get("scene", value)
        if isinstance(scene, dict):
            for key, cap in (("buildings", 100), ("demonstrations", 400)):
                if isinstance(scene.get(key), list) and len(scene[key]) > cap:
                    raise ValueError(f"Public demo allows {cap} {key} per submitted snapshot.")
    return bytes(raw)


class PublicDemo:
    """A bounded registry, private temporary directories and same-origin JSON routes."""
    def __init__(self, dist=DIST, capacity=3):
        if not 1 <= capacity <= 8:
            raise ValueError("Set PARADOX_DEMO_SESSIONS between 1 and 8.")
        self.capacity = capacity
        self.visitors = {}
        self.lock = asyncio.Lock()
        self.limits = Limits()
        self.dist = dist
        self.index = None
        self.site = Starlette(lifespan=self.lifespan)
        self.site.mount("/", StaticFiles(directory=dist, check_dir=False, html=True))

    @asynccontextmanager
    async def lifespan(self, _):
        if not (self.dist / "index.html").is_file():
            raise RuntimeError("Build the frontend before starting the public demo.")
        page = (self.dist / "index.html").read_text(encoding="utf-8")
        self.index = page.replace('<div id="root">', NOTICE + '<div id="root">', 1)
        sweeper = asyncio.create_task(self.sweep())
        usage("ready", 0)
        try:
            yield
        finally:
            sweeper.cancel()
            with suppress(asyncio.CancelledError):
                await sweeper
            for visitor in self.visitors.values():
                await visitor.stack.aclose()
            self.visitors.clear()

    async def close_locked(self, key, reason):
        visitor = self.visitors.pop(key)
        try:
            await visitor.stack.aclose()
        except OSError:
            LOG.warning("Temporary directory cleanup failed")
        usage(reason, len(self.visitors))

    async def expire_locked(self, now):
        for key, user in list(self.visitors.items()):
            if user.expired(now):
                await self.close_locked(key, "expired")

    async def sweep(self):
        while True:
            await asyncio.sleep(SWEEP_SECONDS)
            async with self.lock:
                await self.expire_locked(monotonic())

    async def lookup(self, token, create):
        async with self.lock:
            now = monotonic()
            await self.expire_locked(now)
            if token in self.visitors:
                return self.visitors[token], None
            if not create or len(self.visitors) >= self.capacity:
                return None, None
            usage("opening", len(self.visitors))
            async with AsyncExitStack() as stack:
                directory = stack.enter_context(TemporaryDirectory(prefix="paradox-demo-"))
                db = Path(directory) / "visitor.sqlite3"
                application = create_app(db)
                await stack.enter_async_context(application.router.lifespan_context(application))
                key = secrets.token_urlsafe(32)
                user = Visitor(application, db, stack.pop_all(), now)
                self.visitors[key] = user
                usage("opened", len(self.visitors))
                return user, key

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.site(scope, receive, send)
        req = Request(scope, receive)
        path, method = scope["path"], scope["method"]
        api = path.startswith("/api/")
        cookie = None
        started = False

        async def deliver(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.update(SECURITY_HEADERS)
                if api:
                    headers["Cache-Control"] = "private, no-store"
                elif path.startswith("/assets/") and message["status"] == 200:
                    # Vite fingerprints these filenames. Never cache the entry document this way.
                    headers["Cache-Control"] = "public, max-age=31536000, immutable"
                if cookie:
                    headers.append("set-cookie", cookie)
            await send(message)

        async def deny(code, reason):
            headers = {"Retry-After": "60"} if code == 429 else {"Retry-After": "30"} if code == 503 else {}
            await JSONResponse({"detail": reason}, status_code=code, headers=headers)(scope, receive, deliver)

        if path in ("/", "/index.html") and method in ("GET","HEAD") and self.index:
            return await HTMLResponse(self.index,headers={"Cache-Control":"no-cache"})(scope,receive,deliver)
        if not api:
            return await self.site(scope, receive, deliver)
        if path == "/api/health" and method == "GET":
            # A separate static page can test readiness without cookies or visitor allocation.
            return await JSONResponse({"status": "ok", "mode": "temporary-demo"},
                                      headers={"Access-Control-Allow-Origin": "*"})(scope, receive, deliver)
        if path == "/api/availability" and method == "GET":
            now = monotonic()
            used = sum(not u.expired(now) for u in self.visitors.values())
            return await JSONResponse({"available": self.capacity - used, "capacity": self.capacity},
                                      headers={"Access-Control-Allow-Origin": "*"})(scope, receive, deliver)
        write = method not in ("GET", "HEAD")
        job = path.rstrip("/") in JOBS and method == "POST"
        synthesis = write and path.startswith("/api/intelligence/")
        host = req.headers.get("host", "").lower()
        local = host.split(":")[0] in ("localhost", "127.0.0.1")
        expected = "http://" + host if local and scope["scheme"] == "http" else "https://" + host
        if req.headers.get("sec-fetch-site") in ("cross-site", "same-site") or (
            write and req.headers.get("origin") != expected
        ):
            return await deny(403, "Use this site's own editor for the temporary demo.")
        if not self.limits.allow(monotonic(), write, job, 3, synthesis):
            return await deny(429, "Demo busy. Retry in one minute.")
        create = method == "GET" and path == "/api/scene"
        token = req.cookies.get(COOKIE)
        visitor, key = await self.lookup(token, create)
        if not visitor:
            if create:
                return await deny(503, "All live editors are in use. Try the interactive showcase now or retry in 30 seconds.")
            return await deny(401, "Demo expired. Reload the page for a new temporary city.")
        if key:
            response = Response()
            response.set_cookie(COOKIE, key, httponly=True, secure=expected.startswith("https:"),
                                samesite="strict", path="/api")
            cookie = response.headers["set-cookie"]
        now = monotonic()
        if not visitor.limits.allow(now, write, job, 1, synthesis):
            return await deny(429, "Demo request limit reached. Retry in one minute.")
        # An older tab must never renew, edit or release a replacement session.
        generation = req.headers.get("x-demo-generation")
        if not create and (generation or path == "/api/session") and generation != visitor.generation:
            return await deny(401, "Session changed. Reload to rejoin this browser’s current demo.")
        if path == "/api/session" and method == "DELETE":
            async with self.lock:
                if self.visitors.get(token) is not visitor:
                    return await deny(401, "Session expired.")
                if visitor.busy():
                    return await deny(409, "A task is still running. Try ending the session again shortly.")
                await self.close_locked(token, "released")
            response = JSONResponse({"ended": True})
            response.delete_cookie(COOKIE, path="/api", secure=expected.startswith("https:"),
                                   httponly=True, samesite="strict")
            return await response(scope, receive, deliver)
        if path == "/api/session" and method == "GET":
            visitor.touched = now
            return await JSONResponse({"active": True})(scope, receive, deliver)
        visitor.touched = now
        visitor.active += 1
        async def reply(message):
            if message["type"] == "http.response.start" and 200 <= message["status"] < 300:
                if create:
                    MutableHeaders(scope=message)["X-Demo-Generation"] = visitor.generation
                if write:
                    visitor.edited = True
            await deliver(message)

        try:
            inbound = receive
            if write:
                if method in ("POST", "PUT") and req.headers.get("content-type","").split(";")[0].strip().lower() != "application/json":
                    return await deny(415, "This editor accepts JSON only.")
                if visitor.db.stat().st_size >= 32 * 1024 * 1024 and method != "DELETE":
                    return await deny(413, "Temporary storage limit reached. Export your work.")
                try:
                    raw = await asyncio.wait_for(read_body(req), timeout=8)
                except TimeoutError:
                    return await deny(408, "Upload timed out.")
                except OverflowError:
                    return await deny(413, "Request exceeds the public demo limit of 1 MiB.")
                except (json.JSONDecodeError, UnicodeError, RecursionError):
                    return await deny(400, "Invalid JSON.")
                except ValueError as exc:
                    return await deny(422, str(exc))

                async def replay():
                    nonlocal raw
                    if raw is None:
                        return await receive()
                    body, raw = raw, None
                    return {"type": "http.request", "body": body, "more_body": False}

                inbound = replay
            await visitor.app(scope, inbound, reply)
        except Exception:
            if started:
                raise
            await deny(500, "Temporary demo unavailable. Try reloading the editor.")
        finally:
            visitor.active -= 1
            visitor.touched = monotonic()


app = PublicDemo(capacity=int(os.getenv("PARADOX_DEMO_SESSIONS", "3")))
