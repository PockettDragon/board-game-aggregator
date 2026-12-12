import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .config import settings
from .database import SessionLocal
from .migrations import run_migrations
from .models import PilotEvent
from .request_limits import ApiRequestLimits
from .routers import admin, analytics, clubs, games, privacy, telegram, users
from .seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_migrate:
        run_migrations()
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_demo_data(db)
    yield


class AccessLogRedaction(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            _address, method, _path, version, status_code = record.args
            record.args = ("-", method, "/", version, status_code)
        return True


logging.getLogger("uvicorn.access").addFilter(AccessLogRedaction())

app = FastAPI(title="TableUp API", version="0.2.0", description="API пилотной версии TableUp", lifespan=lifespan)
app.add_middleware(ApiRequestLimits)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(analytics.router)
app.include_router(analytics.operator)
app.include_router(users.router)
app.include_router(telegram.router)
app.include_router(games.router)
app.include_router(clubs.router)
app.include_router(admin.router)
app.include_router(privacy.router)
app.include_router(privacy.operator)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    details = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "tableup-api"}


@app.get("/api/ready")
def readiness():
    try:
        with SessionLocal() as db:
            db.execute(select(PilotEvent.key).limit(1))
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}
