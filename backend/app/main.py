from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import SessionLocal
from .migrations import run_migrations
from .notifications import close_bot
from .routers import admin, clubs, games, users
from .seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_migrate:
        run_migrations()
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_demo_data(db)
    yield
    await close_bot()


app = FastAPI(title="TableUp API", version="0.2.0", description="API пилотной версии TableUp", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(users.router)
app.include_router(games.router)
app.include_router(clubs.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "tableup-api"}
