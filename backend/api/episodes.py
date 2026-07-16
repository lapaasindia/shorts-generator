"""
Episodes API - Create, process, and manage podcast episodes.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel
import os
import shutil

from database import get_db, Episode, Podcast, Segment
from services.style_catalog import DEFAULT_EDIT_TEMPLATE_ID, DEFAULT_QUICK_PRESET_ID

router = APIRouter()

# Storage paths
STORAGE_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "storage")
DOWNLOADS_PATH = os.path.join(STORAGE_BASE, "downloads")


# ============== SCHEMAS ==============

class EpisodeCreate(BaseModel):
    title: str
    source_url: Optional[str] = None
    episode_number: Optional[int] = None
    description: Optional[str] = None
    guests: Optional[List[str]] = []
    topics: Optional[List[str]] = []
    target_reel_count: int = 100
    preset_id: str = DEFAULT_QUICK_PRESET_ID
    edit_template_id: str = DEFAULT_EDIT_TEMPLATE_ID
    aspect_ratio: str = "9:16"
    quality_preset: str = "high"
    min_clip_duration: int = 15
    max_clip_duration: int = 90


class EpisodeResponse(BaseModel):
    id: int
    title: str
    source_url: Optional[str]
    duration: Optional[int]
    status: str
    target_reel_count: int
    actual_reel_count: int
    preset_id: Optional[str]
    edit_template_id: Optional[str]
    aspect_ratio: Optional[str]
    quality_preset: Optional[str]
    min_clip_duration: Optional[int]
    max_clip_duration: Optional[int]
    created_at: datetime
    processed_at: Optional[datetime]

    class Config:
        from_attributes = True


class EpisodeDetail(EpisodeResponse):
    description: Optional[str]
    guests: Optional[List[str]]
    topics: Optional[List[str]]
    video_file: Optional[str]
    subtitle_file: Optional[str]
    error_message: Optional[str]


# ============== ENDPOINTS ==============

@router.get("/", response_model=List[EpisodeResponse])
async def list_episodes(
    skip: int = 0,
    limit: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all episodes with optional filtering."""
    query = db.query(Episode)
    if status:
        query = query.filter(Episode.status == status)
    episodes = query.order_by(Episode.created_at.desc()).offset(skip).limit(limit).all()
    return episodes


@router.get("/{episode_id}", response_model=EpisodeDetail)
async def get_episode(episode_id: int, db: Session = Depends(get_db)):
    """Get episode details."""
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    return episode


@router.post("/", response_model=EpisodeResponse)
async def create_episode(
    episode: EpisodeCreate,
    db: Session = Depends(get_db)
):
    """Create a new episode."""
    db_episode = Episode(
        title=episode.title,
        source_url=episode.source_url,
        episode_number=episode.episode_number,
        description=episode.description,
        guests=episode.guests,
        topics=episode.topics,
        target_reel_count=episode.target_reel_count,
        preset_id=episode.preset_id,
        edit_template_id=episode.edit_template_id,
        aspect_ratio=episode.aspect_ratio,
        quality_preset=episode.quality_preset,
        min_clip_duration=episode.min_clip_duration,
        max_clip_duration=episode.max_clip_duration,
        status="pending"
    )
    db.add(db_episode)
    db.commit()
    db.refresh(db_episode)
    return db_episode


@router.post("/{episode_id}/upload-subtitle")
async def upload_subtitle(
    episode_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload SRT/VTT subtitle file for an episode."""
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    # Save subtitle file
    episode_dir = os.path.join(DOWNLOADS_PATH, str(episode_id))
    os.makedirs(episode_dir, exist_ok=True)

    subtitle_path = os.path.join(episode_dir, f"subtitles{os.path.splitext(file.filename)[1]}")
    with open(subtitle_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    episode.subtitle_file = subtitle_path
    if episode.status in ("pending", "error"):
        episode.status = "ready"
        episode.error_message = None
    db.commit()

    return {"message": "Subtitle uploaded", "path": subtitle_path}


@router.post("/{episode_id}/upload-video")
async def upload_video(
    episode_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload video file directly (alternative to YouTube URL)."""
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    # Save video file
    episode_dir = os.path.join(DOWNLOADS_PATH, str(episode_id))
    os.makedirs(episode_dir, exist_ok=True)

    video_path = os.path.join(episode_dir, f"video{os.path.splitext(file.filename)[1]}")
    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    episode.video_file = video_path
    episode.status = "ready"
    db.commit()

    return {"message": "Video uploaded", "path": video_path}


@router.post("/{episode_id}/download")
async def download_video(
    episode_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Download video from YouTube URL."""
    from services.video_downloader import download_youtube_video

    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    if not episode.source_url:
        raise HTTPException(status_code=400, detail="No source URL provided")

    episode.status = "downloading"
    db.commit()

    # Start download in background
    background_tasks.add_task(download_youtube_video, episode_id, episode.source_url)

    return {"message": "Download started", "status": "downloading"}


@router.post("/{episode_id}/process")
async def process_episode(
    episode_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Start AI analysis to find viral segments."""
    from services.ai_provider import analyze_transcript_for_viral_moments

    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    if not episode.subtitle_file:
        raise HTTPException(status_code=400, detail="No subtitle file uploaded")

    episode.status = "processing"
    db.commit()

    # Start processing in background
    background_tasks.add_task(
        analyze_transcript_for_viral_moments,
        episode_id,
        episode.subtitle_file,
        episode.target_reel_count
    )

    return {"message": "Processing started", "status": "processing"}


@router.get("/{episode_id}/status")
async def get_episode_status(episode_id: int, db: Session = Depends(get_db)):
    """Get processing status of an episode."""
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    segment_count = db.query(Segment).filter(Segment.episode_id == episode_id).count()

    return {
        "id": episode.id,
        "status": episode.status,
        "segments_found": segment_count,
        "target_reels": episode.target_reel_count,
        "error": episode.error_message
    }


@router.post("/{episode_id}/retry")
async def retry_episode(
    episode_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Retry a failed episode (download or processing)."""
    from services.video_downloader import download_youtube_video
    from services.ai_provider import analyze_transcript_for_viral_moments

    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    # Clear error
    episode.error_message = None

    # Determine what to retry based on what's missing
    if episode.source_url and not episode.video_file:
        # Retry download
        episode.status = "downloading"
        db.commit()
        background_tasks.add_task(download_youtube_video, episode_id, episode.source_url)
        return {"message": "Retrying download", "status": "downloading"}

    elif episode.subtitle_file and episode.status in ["error", "ready"]:
        # Retry AI processing
        episode.status = "processing"
        db.commit()
        background_tasks.add_task(
            analyze_transcript_for_viral_moments,
            episode_id,
            episode.subtitle_file,
            episode.target_reel_count
        )
        return {"message": "Retrying AI processing", "status": "processing"}

    else:
        episode.status = "pending"
        db.commit()
        return {"message": "Episode reset to pending", "status": "pending"}


@router.delete("/{episode_id}")
async def delete_episode(episode_id: int, db: Session = Depends(get_db)):
    """Delete an episode and its files."""
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    # Delete files
    episode_dir = os.path.join(DOWNLOADS_PATH, str(episode_id))
    if os.path.exists(episode_dir):
        shutil.rmtree(episode_dir)

    # Delete from database
    db.delete(episode)
    db.commit()

    return {"message": "Episode deleted"}


# ============== TRANSCRIPTION ENDPOINTS ==============

@router.get("/transcription/languages")
async def get_transcription_languages():
    """Get list of supported languages for Whisper transcription."""
    from services.whisper_transcription import get_supported_languages
    return get_supported_languages()


@router.post("/{episode_id}/transcribe")
async def transcribe_episode(
    episode_id: int,
    language: str = "auto",
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db)
):
    """
    Generate subtitles for an episode using OpenAI Whisper.
    Use when video doesn't have subtitles.
    """
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    if not episode.video_file:
        raise HTTPException(status_code=400, detail="No video file to transcribe")

    if not os.path.exists(episode.video_file):
        raise HTTPException(status_code=400, detail="Video file not found on disk")

    # Update status
    episode.status = "transcribing"
    db.commit()

    # Run transcription in background
    background_tasks.add_task(run_whisper_transcription, episode_id, language)

    return {
        "message": f"Transcription started with language: {language}",
        "status": "transcribing"
    }


def run_whisper_transcription(episode_id: int, language: str):
    """Background task to run Whisper transcription."""
    from database import SessionLocal
    from services.whisper_transcription import transcribe_video

    db = SessionLocal()

    try:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return

        # Generate output SRT path
        episode_dir = os.path.dirname(episode.video_file)
        srt_path = os.path.join(episode_dir, f"subtitles_{episode_id}.srt")

        print(f"🎙️ Starting Whisper transcription for episode {episode_id}")
        print(f"   Language: {language}")
        print(f"   Video: {episode.video_file}")

        # Run transcription
        result = transcribe_video(
            video_path=episode.video_file,
            language=language,
            output_srt_path=srt_path
        )

        if "error" in result:
            episode.status = "error"
            episode.error_message = result["error"]
            db.commit()
            print(f"❌ Transcription failed: {result['error']}")
            return

        # Update episode with subtitle file
        episode.subtitle_file = srt_path
        episode.status = "ready"
        db.commit()

        print(f"✅ Transcription complete: {srt_path}")
        print(f"   Detected language: {result.get('language')}")
        print(f"   Segments: {len(result.get('segments', []))}")

    except Exception as e:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if episode:
            episode.status = "error"
            episode.error_message = f"Transcription error: {str(e)}"
            db.commit()
        print(f"❌ Transcription error: {e}")
    finally:
        db.close()
