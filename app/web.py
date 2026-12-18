"""Shared conventions for a small, private, single-instance FastAPI application."""

import asyncio
import base64
import json
import os
import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"


class Database:
    def __init__(self, path, schema):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(schema)

    @contextmanager
    def connect(self, write=False):
        conn = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def database_path(name):
    return Path(os.getenv("DATA_DIR", str(ROOT.parent / "var"))) / (name + ".sqlite3")


def application(name, version, db=None):
    mode = os.getenv("APP_ENV", "local")
    if mode not in {"local", "production"}:
        raise RuntimeError("Set APP_ENV to local or production.")
    private = mode == "production"
    password = os.getenv("APP_PASSWORD", "")
    if private and (len(password) < 24 or not password.isascii()):
        raise RuntimeError(
            "Set APP_PASSWORD to a random ASCII secret of at least 24 characters."
        )
    expected = b"Basic " + base64.b64encode(("demo:" + password).encode())
    app = FastAPI(
        title=name,
        version=version,
        docs_url=None if private else "/docs",
        redoc_url=None,
        openapi_url=None if private else "/openapi.json",
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if private and request.url.path != "/healthz":
            actual = request.headers.get("authorization", "").encode()
            if not secrets.compare_digest(actual, expected):
                return JSONResponse(
                    {"detail": "Sign in required"},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Private demo"'},
                )
        if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
            if (
                request.headers.get("content-type", "").split(";")[0].strip()
                != "application/json"
            ):
                return JSONResponse(
                    {"detail": "Expected application/json"}, status_code=415
                )
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    {"detail": "Cross-site write rejected"}, status_code=403
                )
            size = request.headers.get("content-length", "")
            if not size.isdigit() or len(size) > 8 or int(size) > 16384:
                return JSONResponse(
                    {
                        "detail": "Send a JSON request of at most 16 KiB with Content-Length"
                    },
                    status_code=413,
                )
        response = await call_next(request)
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            }
        )
        if request.url.path != "/docs":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'"
            )
        return response

    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(request, exc):
        return JSONResponse(
            {"detail": "Storage unavailable. Retry shortly."}, status_code=503
        )

    @app.get("/healthz")
    def health():
        if db:
            with db.connect() as c:
                c.execute("SELECT count(*) FROM sqlite_master").fetchone()
        return {"status": "ok"}

    if db:
        app.mount("/static", StaticFiles(directory=STATIC), name="static")

        @app.get("/", include_in_schema=False)
        def home():
            return FileResponse(STATIC / "index.html")

    return app


def snapshots(read):
    """Send a full snapshot on connect and change. Reconnection needs no event cursor."""

    async def generate():
        previous = None
        quiet = 0
        while True:
            state = await run_in_threadpool(read)
            data = json.dumps(state, separators=(",", ":"))
            if data != previous:
                yield f"data: {data}\n\n"
                previous = data
                quiet = 0
            elif quiet >= 14:
                yield ": keepalive\n\n"
                quiet = 0
            else:
                quiet += 1
            await asyncio.sleep(1)

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )
