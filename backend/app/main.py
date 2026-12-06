"""PRISM backend entrypoint:  uvicorn app.main:app --port 8000"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import exports, pipeline, repositories, tasks, validation
from .core import database as dbm
from .core.config import settings
from .services import execution_engine as ee
from .services import llm
from .services import snapshot

app = FastAPI(title="PRISM - Proof-Carrying Coding Task Factory", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
for r in (repositories.router, pipeline.router, tasks.router, validation.router, exports.router):
    app.include_router(r)


@app.on_event("startup")
def startup() -> None:
    settings.ensure_dirs()
    dbm.init_db()
    snapshot.import_if_empty()


@app.get("/api/health")
def health():
    docker_ok, docker_info = ee.docker_available()
    return {"status": "ok", "docker": {"available": docker_ok, "info": docker_info},
            "harbor": {"version": ee.harbor_version(), "bin": settings.harbor_bin},
            "llm": llm.status(), "database": str(settings.db_path)}
