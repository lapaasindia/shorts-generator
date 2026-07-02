"""SQLAlchemy models for the podcast -> reel batch workflow.

Ported from the ReelMaker prototype's backend/database.py. Uses a plain
SQLAlchemy sessionmaker (matching this project's existing lack of an
app-factory / Flask-SQLAlchemy pattern) rather than introducing a new
framework dependency. Lives alongside the existing JSON-file stores
(users.json, social_connections.json, ...) under the same DATA_DIR.
"""
import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

from shorts_generator.config import BASE_DIR

DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR)).resolve()
DATABASE_PATH = Path(os.getenv("PODCAST_DB_PATH") or (DATA_DIR / "podcast.db")).resolve()
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db_session() -> Session:
    """Return a new session. Callers must close it: `db = get_db_session(); try/finally: db.close()`."""
    return SessionLocal()


# ============== MODELS ==============

class Podcast(Base):
    """Podcast/show metadata."""
    __tablename__ = "podcasts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    hosts = Column(JSON)  # list of host names
    youtube_channel_id = Column(String(100))
    instagram_account_id = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)

    episodes = relationship("Episode", back_populates="podcast")


class Episode(Base):
    """Individual podcast episode."""
    __tablename__ = "episodes"

    id = Column(Integer, primary_key=True, index=True)
    podcast_id = Column(Integer, ForeignKey("podcasts.id"), nullable=True)
    owner_username = Column(String(150), index=True)
    episode_number = Column(Integer)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    guests = Column(JSON)
    topics = Column(JSON)
    source_url = Column(String(1000))
    source_kind = Column(String(20), default="upload")  # "youtube" | "upload"
    duration = Column(Integer)  # seconds
    subtitle_file = Column(String(500))
    video_file = Column(String(500))

    # Creative controls
    preset_id = Column(String(100), default="sudo")
    edit_template_id = Column(String(100), default="julian")
    aspect_ratio = Column(String(20), default="9:16")
    quality_preset = Column(String(20), default="high")
    min_clip_duration = Column(Integer, default=15)
    max_clip_duration = Column(Integer, default=90)

    # Processing
    status = Column(String(50), default="pending")  # pending, downloading, processing, ready, error
    target_reel_count = Column(Integer, default=100)
    actual_reel_count = Column(Integer, default=0)
    error_message = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)

    podcast = relationship("Podcast", back_populates="episodes")
    segments = relationship("Segment", back_populates="episode")


class Segment(Base):
    """AI-detected viral segment from an episode."""
    __tablename__ = "segments"

    id = Column(Integer, primary_key=True, index=True)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=False)

    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    duration = Column(Float)

    transcript = Column(Text)
    speaker_name = Column(String(100))

    viral_score = Column(Float, default=0)  # 0-100
    confidence_score = Column(Float, default=0)  # 0-1
    categories = Column(JSON)  # ["hook", "comedy", "insight", ...]
    ai_reasoning = Column(Text)  # may hold JSON: hook_segment/context_segments/clip_structure
    suggested_hook = Column(Text)
    suggested_caption = Column(Text)
    suggested_hashtags = Column(JSON)

    status = Column(String(50), default="pending")  # pending, approved, rejected, modified
    user_rating = Column(Integer)  # 1-5
    user_notes = Column(Text)

    start_time_adjusted = Column(Float)
    end_time_adjusted = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed_at = Column(DateTime)

    episode = relationship("Episode", back_populates="segments")
    clips = relationship("Clip", back_populates="segment")


class Clip(Base):
    """Generated video clip from a segment."""
    __tablename__ = "clips"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=False)

    file_path = Column(String(500))
    thumbnail_path = Column(String(500))
    file_size = Column(Integer)  # bytes
    format = Column(String(50), default="mp4")
    resolution = Column(String(20), default="1080x1920")

    title = Column(String(500))
    caption = Column(Text)
    hashtags = Column(JSON)
    duration = Column(Float)

    status = Column(String(50), default="generating")  # generating, ready, scheduled, published, archived, error
    error_message = Column(Text)
    user_rating = Column(Integer)  # 1-5

    generated_at = Column(DateTime, default=datetime.utcnow)
    scheduled_at = Column(DateTime)
    published_at = Column(DateTime)

    segment = relationship("Segment", back_populates="clips")


class UserPreferences(Base):
    """Learned preferences for AI clip suggestions (EMA weights updated from ratings)."""
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    owner_username = Column(String(150), index=True)

    pref_hooks = Column(Float, default=0.5)
    pref_comedy = Column(Float, default=0.5)
    pref_insights = Column(Float, default=0.5)
    pref_emotional = Column(Float, default=0.5)
    pref_controversial = Column(Float, default=0.5)
    pref_quotable = Column(Float, default=0.5)

    preferred_min_duration = Column(Integer, default=25)
    preferred_max_duration = Column(Integer, default=35)

    min_viral_score = Column(Float, default=50)
    min_confidence = Column(Float, default=0.6)

    data_points = Column(Integer, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow)


def create_tables() -> None:
    """Create all podcast tables (idempotent)."""
    Base.metadata.create_all(bind=engine)
    ensure_episode_schema()


def ensure_episode_schema() -> None:
    """Lightweight ALTER-TABLE migration for columns added after initial release (no Alembic)."""
    if engine.dialect.name != "sqlite":
        return

    episode_columns = {
        "owner_username": "VARCHAR(150)",
        "source_kind": "VARCHAR(20) DEFAULT 'upload'",
        "preset_id": "VARCHAR(100) DEFAULT 'sudo'",
        "edit_template_id": "VARCHAR(100) DEFAULT 'julian'",
        "aspect_ratio": "VARCHAR(20) DEFAULT '9:16'",
        "quality_preset": "VARCHAR(20) DEFAULT 'high'",
        "min_clip_duration": "INTEGER DEFAULT 15",
        "max_clip_duration": "INTEGER DEFAULT 90",
    }
    clip_columns = {
        "error_message": "TEXT",
    }
    preferences_columns = {
        "owner_username": "VARCHAR(150)",
    }

    with engine.begin() as connection:
        for table_name, columns in (
            ("episodes", episode_columns),
            ("clips", clip_columns),
            ("user_preferences", preferences_columns),
        ):
            existing = {
                row[1]
                for row in connection.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            }
            for column_name, ddl in columns.items():
                if column_name not in existing:
                    connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}"))
