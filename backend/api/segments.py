"""
Segments API - Manage AI-detected viral segments.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel

from database import get_db, Segment, Episode
from services.preference_service import update_preferences_from_rating

router = APIRouter()


# ============== SCHEMAS ==============

class SegmentResponse(BaseModel):
    id: int
    episode_id: int
    start_time: float
    end_time: float
    duration: Optional[float]
    transcript: Optional[str]
    speaker_name: Optional[str]
    viral_score: float
    confidence_score: float
    categories: Optional[List[str]]
    ai_reasoning: Optional[str]
    suggested_hook: Optional[str]
    suggested_caption: Optional[str]
    suggested_hashtags: Optional[List[str]]
    status: str
    user_rating: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class SegmentUpdate(BaseModel):
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    user_rating: Optional[int] = None
    user_notes: Optional[str] = None
    suggested_caption: Optional[str] = None


class BulkApproveRequest(BaseModel):
    segment_ids: List[int]


# ============== ENDPOINTS ==============

@router.get("/", response_model=List[SegmentResponse])
async def list_segments(
    episode_id: Optional[int] = None,
    status: Optional[str] = None,
    min_score: Optional[float] = None,
    category: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    sort_by: str = "viral_score",
    db: Session = Depends(get_db)
):
    """List segments with filtering and sorting."""
    query = db.query(Segment)

    if episode_id:
        query = query.filter(Segment.episode_id == episode_id)
    if status:
        query = query.filter(Segment.status == status)
    if min_score:
        query = query.filter(Segment.viral_score >= min_score)
    if category:
        # JSON array contains
        query = query.filter(Segment.categories.contains([category]))

    # Sorting
    if sort_by == "viral_score":
        query = query.order_by(Segment.viral_score.desc())
    elif sort_by == "start_time":
        query = query.order_by(Segment.start_time.asc())
    elif sort_by == "duration":
        query = query.order_by(Segment.duration.desc())

    segments = query.offset(skip).limit(limit).all()
    return segments


@router.get("/{segment_id}", response_model=SegmentResponse)
async def get_segment(segment_id: int, db: Session = Depends(get_db)):
    """Get segment details."""
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")
    return segment


@router.patch("/{segment_id}", response_model=SegmentResponse)
async def update_segment(
    segment_id: int,
    update: SegmentUpdate,
    db: Session = Depends(get_db)
):
    """Update segment details (timing, rating, etc.)."""
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")

    if update.start_time is not None:
        segment.start_time_adjusted = update.start_time
    if update.end_time is not None:
        segment.end_time_adjusted = update.end_time
    if update.user_rating is not None:
        segment.user_rating = update.user_rating
        # Update AI preferences
        update_preferences_from_rating(db, segment_id, update.user_rating)
    if update.user_notes is not None:
        segment.user_notes = update.user_notes
    if update.suggested_caption is not None:
        segment.suggested_caption = update.suggested_caption

    segment.status = "modified"
    segment.reviewed_at = datetime.utcnow()
    db.commit()
    db.refresh(segment)

    return segment


@router.post("/{segment_id}/approve", response_model=SegmentResponse)
async def approve_segment(segment_id: int, db: Session = Depends(get_db)):
    """Approve a segment for clip generation."""
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")

    segment.status = "approved"
    segment.reviewed_at = datetime.utcnow()
    db.commit()
    db.refresh(segment)

    return segment


@router.post("/{segment_id}/reject", response_model=SegmentResponse)
async def reject_segment(
    segment_id: int,
    reason: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Reject a segment."""
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")

    segment.status = "rejected"
    if reason:
        segment.user_notes = reason
    segment.reviewed_at = datetime.utcnow()
    db.commit()
    db.refresh(segment)

    return segment


@router.post("/bulk-approve")
async def bulk_approve_segments(
    request: BulkApproveRequest,
    db: Session = Depends(get_db)
):
    """Approve multiple segments at once."""
    updated = 0
    for segment_id in request.segment_ids:
        segment = db.query(Segment).filter(Segment.id == segment_id).first()
        if segment:
            segment.status = "approved"
            segment.reviewed_at = datetime.utcnow()
            updated += 1

    db.commit()
    return {"message": f"Approved {updated} segments"}


@router.post("/bulk-reject")
async def bulk_reject_segments(
    request: BulkApproveRequest,
    db: Session = Depends(get_db)
):
    """Reject multiple segments at once."""
    updated = 0
    for segment_id in request.segment_ids:
        segment = db.query(Segment).filter(Segment.id == segment_id).first()
        if segment:
            segment.status = "rejected"
            segment.reviewed_at = datetime.utcnow()
            updated += 1

    db.commit()
    return {"message": f"Rejected {updated} segments"}


@router.post("/approve-top/{episode_id}")
async def approve_top_segments(
    episode_id: int,
    count: int = 100,
    db: Session = Depends(get_db)
):
    """Auto-approve top N segments by viral score for an episode."""
    segments = db.query(Segment).filter(
        Segment.episode_id == episode_id,
        Segment.status == "pending"
    ).order_by(Segment.viral_score.desc()).limit(count).all()

    updated = 0
    for segment in segments:
        segment.status = "approved"
        segment.reviewed_at = datetime.utcnow()
        updated += 1

    db.commit()
    return {"message": f"Approved top {updated} segments"}
