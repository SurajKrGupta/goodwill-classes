import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import DEFAULT_SECRET, settings
from .db import Base, SessionLocal, engine
from .routers import admin, auth, catalog, practice
from .seed import seed

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.env == "production":
        if settings.jwt_secret == DEFAULT_SECRET or len(settings.jwt_secret) < 32:
            raise RuntimeError("Set GW_JWT_SECRET to a random string of 32+ characters when GW_ENV=production.")
        if settings.demo_accounts:
            raise RuntimeError("Demo accounts must be off in production. Unset GW_SEED_DEMO_ACCOUNTS and create an admin with `python -m app.create_admin`.")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="Goodwill Classes API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(practice.router)
app.include_router(admin.router)

# Serve the built React app from the same process, with SPA fallback.
_dist = Path(settings.frontend_dist).resolve()
if (_dist / "index.html").exists():
    if (_dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        target = (_dist / full_path).resolve()
        if full_path and target.is_file() and target.is_relative_to(_dist):
            return FileResponse(target)
        return FileResponse(_dist / "index.html")
