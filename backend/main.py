"""
ReelMaker Backend - AI-Powered Viral Reel & Short Maker
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os

from database import create_tables, DATABASE_PATH
from api import episodes, segments, clips, settings, performance


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    # Ensure data directory exists
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    create_tables()
    print(f"✅ Database initialized at {DATABASE_PATH}")
    yield
    print("👋 Shutting down ReelMaker Backend")


app = FastAPI(
    title="ReelMaker API",
    description="AI-Powered Viral Reel & Short Maker",
    version="1.0.0",
    lifespan=lifespan
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1):[0-9]+$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount storage for serving clips
STORAGE_PATH = os.path.join(os.path.dirname(__file__), "..", "storage")
os.makedirs(STORAGE_PATH, exist_ok=True)
app.mount("/storage", StaticFiles(directory=STORAGE_PATH), name="storage")

# API Routes
app.include_router(episodes.router, prefix="/api/v1/episodes", tags=["episodes"])
app.include_router(segments.router, prefix="/api/v1/segments", tags=["segments"])
app.include_router(clips.router, prefix="/api/v1/clips", tags=["clips"])
app.include_router(settings.router, prefix="/api/v1/settings", tags=["settings"])
app.include_router(performance.router, prefix="/api/v1/performance", tags=["performance"])


@app.get("/")
async def root():
    return {
        "name": "ReelMaker API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
