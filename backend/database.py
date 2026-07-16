"""
Database configuration and models for ReelMaker.
Uses SQLite for local storage.
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, Boolean, ForeignKey, JSON, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

# Database path
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "reelmaker.db")
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency for getting database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============== MODELS ==============

class Podcast(Base):
    """Podcast/Show metadata."""
    __tablename__ = "podcasts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    hosts = Column(JSON)  # List of host names
    youtube_channel_id = Column(String(100))
    instagram_account_id = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)

    episodes = relationship("Episode", back_populates="podcast")


class Episode(Base):
    """Individual podcast episode."""
    __tablename__ = "episodes"

    id = Column(Integer, primary_key=True, index=True)
    podcast_id = Column(Integer, ForeignKey("podcasts.id"), nullable=True)
    episode_number = Column(Integer)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    guests = Column(JSON)  # List of guest names
    topics = Column(JSON)  # List of topics
    source_url = Column(String(1000))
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

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)

    podcast = relationship("Podcast", back_populates="episodes")
    segments = relationship("Segment", back_populates="episode")


class Segment(Base):
    """AI-detected viral segment from an episode."""
    __tablename__ = "segments"

    id = Column(Integer, primary_key=True, index=True)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=False)

    # Timing
    start_time = Column(Float, nullable=False)  # seconds
    end_time = Column(Float, nullable=False)
    duration = Column(Float)

    # Content
    transcript = Column(Text)
    speaker_name = Column(String(100))

    # AI Analysis
    viral_score = Column(Float, default=0)  # 0-100
    confidence_score = Column(Float, default=0)  # 0-1
    categories = Column(JSON)  # ["hook", "comedy", "insight", etc.]
    ai_reasoning = Column(Text)
    suggested_hook = Column(Text)
    suggested_caption = Column(Text)
    suggested_hashtags = Column(JSON)

    # User interaction
    status = Column(String(50), default="pending")  # pending, approved, rejected, modified
    user_rating = Column(Integer)  # 1-5
    user_notes = Column(Text)

    # Modified timestamps
    start_time_adjusted = Column(Float)
    end_time_adjusted = Column(Float)

    # Timestamps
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

    # File info
    file_path = Column(String(500))
    thumbnail_path = Column(String(500))
    file_size = Column(Integer)  # bytes
    format = Column(String(50), default="mp4")
    resolution = Column(String(20), default="1080x1920")

    # Metadata
    title = Column(String(500))
    caption = Column(Text)
    hashtags = Column(JSON)
    duration = Column(Float)

    # Status
    status = Column(String(50), default="generating")  # generating, ready, scheduled, published, archived
    user_rating = Column(Integer)  # 1-5

    # Timestamps
    generated_at = Column(DateTime, default=datetime.utcnow)
    scheduled_at = Column(DateTime)
    published_at = Column(DateTime)

    segment = relationship("Segment", back_populates="clips")


class PublishedPost(Base):
    """Record of a published clip on a platform."""
    __tablename__ = "published_posts"

    id = Column(Integer, primary_key=True, index=True)
    clip_id = Column(Integer, ForeignKey("clips.id"), nullable=False)
    platform = Column(String(50), nullable=False)  # youtube, instagram
    platform_post_id = Column(String(200))
    post_url = Column(String(1000))

    # Content as posted
    title = Column(String(500))
    caption = Column(Text)
    hashtags = Column(JSON)

    # Timing
    published_at = Column(DateTime, default=datetime.utcnow)
    last_metrics_update = Column(DateTime)

    # Metrics
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    saves = Column(Integer, default=0)

    # Derived
    engagement_rate = Column(Float, default=0)
    performance_category = Column(String(20))  # viral, high, average, low


class UserPreferences(Base):
    """Learned user preferences for AI suggestions."""
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)

    # Category weights (0-1)
    pref_hooks = Column(Float, default=0.5)
    pref_comedy = Column(Float, default=0.5)
    pref_insights = Column(Float, default=0.5)
    pref_emotional = Column(Float, default=0.5)
    pref_controversial = Column(Float, default=0.5)
    pref_quotable = Column(Float, default=0.5)

    # Duration preferences
    preferred_min_duration = Column(Integer, default=25)
    preferred_max_duration = Column(Integer, default=35)

    # Thresholds
    min_viral_score = Column(Float, default=50)
    min_confidence = Column(Float, default=0.6)

    # Tracking
    data_points = Column(Integer, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow)


def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)
    ensure_episode_schema()


def ensure_episode_schema():
    """Add newly introduced episode columns to existing SQLite databases."""
    if engine.dialect.name != "sqlite":
        return

    columns = {
        "preset_id": "VARCHAR(100) DEFAULT 'sudo'",
        "edit_template_id": "VARCHAR(100) DEFAULT 'julian'",
        "aspect_ratio": "VARCHAR(20) DEFAULT '9:16'",
        "quality_preset": "VARCHAR(20) DEFAULT 'high'",
        "min_clip_duration": "INTEGER DEFAULT 15",
        "max_clip_duration": "INTEGER DEFAULT 90",
    }

    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(episodes)")).fetchall()
        }

        for column_name, ddl in columns.items():
            if column_name not in existing:
                connection.execute(text(f"ALTER TABLE episodes ADD COLUMN {column_name} {ddl}"))
