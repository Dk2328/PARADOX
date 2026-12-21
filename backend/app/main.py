"""Run from backend with python -m uvicorn app.main:app."""

from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import sqlite3

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .demonstrations import append_action, make_action, verify_save
from .generator import default_scene
from .compositions import composition_routes
from .dna_store import Library
from .intelligence.routes import intelligence_routes
from .models import Action, Building, Identifier, Revision, Scene
from .programs import program_routes
from .paradox.routes import paradox_routes
from .paradox.storage import Archive
from .repair.routes import repair_routes
from .repair.storage import Repairs
from .verification_routes import Certificates, verification_routes
from .store import Conflict, SceneStore


DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "paradox.sqlite3"


def find_building(scene: Scene, building_id: str) -> Building:
    for building in scene.buildings:
        if building.id == building_id:
            return building
    raise HTTPException(404, "Building not found")


def create_app(db_path: Path) -> FastAPI:
    store = SceneStore(db_path)
    library = Library(db_path)
    archive = Archive(db_path)
    repairs = Repairs(db_path)
    certificates = Certificates(db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        store.initialize()
        library.initialize()
        archive.initialize()
        repairs.initialize()
        certificates.initialize()
        yield

    app = FastAPI(title="PARADOX", version="12.0.0", lifespan=lifespan)
    router = APIRouter(prefix="/api")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, error: RequestValidationError):
        # Omit raw input, which may itself contain invalid JSON numbers or an
        # excessively large nested value. Give the editor the failing path.
        issue = error.errors()[0]
        path = ".".join(str(part) for part in issue["loc"] if part != "body")
        message = issue["msg"].removeprefix("Value error, ")[:320]
        return JSONResponse({"detail": f"{path} — {message}" if path else message}, status_code=422)

    @app.exception_handler(Conflict)
    async def conflict(_: Request, error: Conflict):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(sqlite3.Error)
    async def database_error(_: Request, error: sqlite3.Error):
        logging.exception("Scene storage failed", exc_info=error)
        return JSONResponse({"detail": "Scene storage unavailable"}, status_code=503)

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/scene")
    def load_scene() -> Scene:
        return store.load()

    @router.put("/scene")
    def save_scene(scene: Scene) -> Scene:
        """Accept a batch of edits only if the snapshots and action log agree."""
        verify_save(store.load(), scene)
        return store.commit(scene, scene.revision)

    @router.post("/reset")
    def reset(expected: Revision) -> Scene:
        """Restore the original neighbourhood and start a new history."""
        return store.commit(default_scene(), expected.revision)

    @router.get("/demonstrations")
    def history() -> list[Action]:
        return store.load().demonstrations

    def apply(scene: Scene, action: Action) -> Scene:
        return store.commit(append_action(scene, action), scene.revision)

    @router.post("/demonstrations", status_code=201)
    def record(action: Action) -> Scene:
        """Atomically apply and record an external demonstration."""
        return apply(store.load(), action)

    @router.get("/buildings/{building_id}")
    def get_building(building_id: Identifier) -> Building:
        return find_building(store.load(), building_id)

    @router.post("/buildings", status_code=201)
    def create_building(building: Building) -> Scene:
        return apply(store.load(), make_action("create", None, building))

    @router.put("/buildings/{building_id}")
    def update_building(building_id: Identifier, building: Building) -> Scene:
        if building.id != building_id:
            raise HTTPException(422, "Building ID cannot change")
        scene = store.load()
        return apply(scene, make_action("update", find_building(scene, building_id), building))

    @router.delete("/buildings/{building_id}")
    def delete_building(building_id: Identifier) -> Scene:
        scene = store.load()
        return apply(scene, make_action("delete", find_building(scene, building_id), None))

    app.include_router(router)
    app.include_router(program_routes(store))
    app.include_router(intelligence_routes(store))
    app.include_router(composition_routes(store, library))
    pools = app.state.worker_pools = []
    app.include_router(paradox_routes(store, library, archive, pools=pools))
    app.include_router(repair_routes(store, library, archive, repairs, pools=pools))
    app.include_router(verification_routes(store, library, archive, repairs, certificates, pools=pools))
    # A compiled UI and the API can share one loopback port. In development,
    # Vite proxies /api instead, so a frontend build is optional for API tests.
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="editor")
    return app


app = create_app(Path(os.environ.get("PARADOX_DB", DEFAULT_DB)))
