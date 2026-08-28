"""FastAPI application entry point. Run with: uvicorn app.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import SessionLocal, init_db
from app.routers import admin, estimate, leads, legal, pages
from app.seed_data import seed


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    # Safe to call unconditionally: seed() is a no-op once the vertical
    # is already populated (see seed_data.py), so this never clobbers
    # admin-entered data on a normal restart.
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    yield


app = FastAPI(title="B2B Pricing Intelligence Platform", lifespan=lifespan)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(pages.router)
app.include_router(estimate.router)
app.include_router(leads.router)
app.include_router(admin.router)
app.include_router(legal.router)


@app.get("/healthz", tags=["ops"])
def healthz() -> dict:
    return {"status": "ok"}
