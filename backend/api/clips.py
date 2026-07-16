"""
Clips API - Generate and manage video clips.
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel

from database import get_db, Clip, Segment, Episode
from services.preference_service import update_preferences_from_rating

router = APIRouter()


# ============== SCHEMAS ==============

class ClipResponse(BaseModel):
    id: int
    segment_id: int
    episode_id: int
    file_path: Optional[str]
    thumbnail_path: Optional[str]
    duration: Optional[float]
    title: Optional[str]
    caption: Optional[str]
    hashtags: Optional[List[str]]
    status: str
    user_rating: Optional[int]
    generated_at: datetime

    class Config:
        from_attributes = True


class GenerateClipsRequest(BaseModel):
    segment_ids: List[int]


class ClipUpdate(BaseModel):
    title: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[List[str]] = None
    user_rating: Optional[int] = None


# ============== ENDPOINTS ==============

@router.get("/", response_model=List[ClipResponse])
async def list_clips(
    episode_id: Optional[int] = None,
    status: Optional[str] = None,
    min_rating: Optional[int] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """List clips with filtering."""
    query = db.query(Clip)

    if episode_id:
        query = query.filter(Clip.episode_id == episode_id)
    if status:
        query = query.filter(Clip.status == status)
    if min_rating:
        query = query.filter(Clip.user_rating >= min_rating)

    clips = query.order_by(Clip.generated_at.desc()).offset(skip).limit(limit).all()
    return clips


@router.get("/{clip_id}", response_model=ClipResponse)
async def get_clip(clip_id: int, db: Session = Depends(get_db)):
    """Get clip details."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip


@router.post("/generate")
async def generate_clips(
    request: GenerateClipsRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Generate clips from approved segments."""
    from services.clip_generator import generate_clip_batch

    # Verify all segments exist and are approved
    segments = db.query(Segment).filter(
        Segment.id.in_(request.segment_ids),
        Segment.status == "approved"
    ).all()

    if len(segments) != len(request.segment_ids):
        raise HTTPException(
            status_code=400,
            detail="Some segments not found or not approved"
        )

    # Create clip records
    clips_created = []
    for segment in segments:
        clip = Clip(
            segment_id=segment.id,
            episode_id=segment.episode_id,
            title=segment.suggested_hook or segment.transcript[:100] if segment.transcript else "Untitled",
            caption=segment.suggested_caption,
            hashtags=segment.suggested_hashtags,
            duration=segment.duration,
            status="generating"
        )
        db.add(clip)
        clips_created.append(clip)

    db.commit()

    # Start generation in background
    clip_ids = [c.id for c in clips_created]
    background_tasks.add_task(generate_clip_batch, clip_ids)

    return {
        "message": f"Generating {len(clips_created)} clips",
        "clip_ids": clip_ids
    }


@router.post("/generate-from-episode/{episode_id}")
async def generate_clips_from_episode(
    episode_id: int,
    count: Optional[int] = None,
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db)
):
    """Generate clips from all approved segments in an episode."""
    from services.clip_generator import generate_clip_batch

    query = db.query(Segment).filter(
        Segment.episode_id == episode_id,
        Segment.status == "approved"
    ).order_by(Segment.viral_score.desc())

    if count:
        query = query.limit(count)

    segments = query.all()

    if not segments:
        raise HTTPException(status_code=400, detail="No approved segments found")

    # Create clip records
    clips_created = []
    for segment in segments:
        clip = Clip(
            segment_id=segment.id,
            episode_id=segment.episode_id,
            title=segment.suggested_hook or (segment.transcript[:100] if segment.transcript else "Untitled"),
            caption=segment.suggested_caption,
            hashtags=segment.suggested_hashtags,
            duration=segment.duration,
            status="generating"
        )
        db.add(clip)
        clips_created.append(clip)

    db.commit()

    # Start generation in background
    clip_ids = [c.id for c in clips_created]
    background_tasks.add_task(generate_clip_batch, clip_ids)

    return {
        "message": f"Generating {len(clips_created)} clips",
        "clip_ids": clip_ids
    }


@router.patch("/{clip_id}", response_model=ClipResponse)
async def update_clip(
    clip_id: int,
    update: ClipUpdate,
    db: Session = Depends(get_db)
):
    """Update clip metadata."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")

    if update.title is not None:
        clip.title = update.title
    if update.caption is not None:
        clip.caption = update.caption
    if update.hashtags is not None:
        clip.hashtags = update.hashtags
    if update.user_rating is not None:
        clip.user_rating = update.user_rating
        # Update AI preferences using the source segment
        update_preferences_from_rating(db, clip.segment_id, update.user_rating)

    db.commit()
    db.refresh(clip)
    return clip


@router.delete("/{clip_id}")
async def delete_clip(clip_id: int, db: Session = Depends(get_db)):
    """Delete a clip."""
    import os

    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")

    # Delete files
    if clip.file_path and os.path.exists(clip.file_path):
        os.remove(clip.file_path)
    if clip.thumbnail_path and os.path.exists(clip.thumbnail_path):
        os.remove(clip.thumbnail_path)

    db.delete(clip)
    db.commit()

    return {"message": "Clip deleted"}


@router.get("/export/{episode_id}")
async def export_clips_metadata(episode_id: int, db: Session = Depends(get_db)):
    """Export all clip metadata for an episode as JSON."""
    clips = db.query(Clip).filter(
        Clip.episode_id == episode_id,
        Clip.status == "ready"
    ).all()

    export_data = []
    for clip in clips:
        export_data.append({
            "id": clip.id,
            "title": clip.title,
            "caption": clip.caption,
            "hashtags": clip.hashtags,
            "duration": clip.duration,
            "file_path": clip.file_path,
            "rating": clip.user_rating
        })

    return {"episode_id": episode_id, "clips": export_data}


@router.get("/export-zip/{episode_id}")
async def export_clips_zip(episode_id: int, db: Session = Depends(get_db)):
    """Export all ready clips for an episode as a ZIP file."""
    import zipfile
    import io
    import os
    from fastapi.responses import StreamingResponse

    clips = db.query(Clip).filter(
        Clip.episode_id == episode_id,
        Clip.status == "ready"
    ).all()

    if not clips:
        raise HTTPException(status_code=404, detail="No ready clips found for this episode")

    # Create zip in memory
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
        # Add clips
        for clip in clips:
            if clip.file_path and os.path.exists(clip.file_path):
                zip_file.write(clip.file_path, os.path.basename(clip.file_path))
            if clip.thumbnail_path and os.path.exists(clip.thumbnail_path):
                zip_file.write(clip.thumbnail_path, os.path.basename(clip.thumbnail_path))

        # Add metadata JSON
        metadata = []
        for clip in clips:
            metadata.append({
                "id": clip.id,
                "title": clip.title,
                "caption": clip.caption,
                "hashtags": clip.hashtags,
                "duration": clip.duration,
                "rating": clip.user_rating
            })

        import json
        zip_file.writestr("metadata.json", json.dumps({"episode_id": episode_id, "clips": metadata}, indent=2))

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=reelmaker_episode_{episode_id}_clips.zip"}
    )
