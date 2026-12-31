from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .config import get_settings
from .db import engine
from .routers import auth, economy, finance, insight, intellect, observatory, planning
from .services.csv_import import ImportError_

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    sched = None
    if settings.scheduler_enabled:
        from .worker import start
        sched = start()
    yield
    if sched:
        sched.shutdown(wait=False)


app = FastAPI(title="Financial Intelligence API", version="0.1.0", lifespan=lifespan,
              docs_url=None if settings.production else "/api/docs", openapi_url=None if settings.production else "/api/openapi.json", redoc_url=None)


@app.middleware("http")
async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """CSRF: state-changing calls need a custom header, which cross-site forms cannot set, and a known origin when one is sent."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if request.headers.get("x-requested-with") != "fi" or (origin and origin not in settings.origins):
            return JSONResponse({"detail": "Request refused."}, 403)
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > settings.max_upload_bytes * 1.2:
            return JSONResponse({"detail": "This file is too large."}, 413)
    response = await call_next(request)
    response.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})
    return response


@app.exception_handler(ImportError_)
async def import_error(_: Request, e: ImportError_) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/api/health")
def health() -> dict[str, str]:
    with engine.connect() as c:
        c.execute(text("select 1"))
    return {"status": "ok"}


for r in (auth, finance, insight, planning, economy, intellect, observatory):
    app.include_router(r.router, prefix="/api")
