"""
Preference Service - learn user tastes from segment ratings and adapt future
AI detection prompts.

Adapted from the ReelMaker prototype's preference_service.py: imports switch
from `database` to `.models`, and every function takes an `owner_username`
so preferences don't bleed across accounts in this app's multi-user
deployment (ReelMaker's original was a single-tenant singleton).
"""
from typing import Optional

from sqlalchemy.orm import Session
from datetime import datetime

from .models import UserPreferences, Segment


def get_or_create_prefs(db: Session, owner_username: Optional[str] = None) -> UserPreferences:
    """Get (or create) the preferences record for one user."""
    prefs = db.query(UserPreferences).filter(
        UserPreferences.owner_username == owner_username
    ).first()
    if not prefs:
        prefs = UserPreferences(owner_username=owner_username)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def update_preferences_from_rating(
    db: Session, segment_id: int, rating: int, owner_username: Optional[str] = None
) -> None:
    """
    Update preference weights based on a user rating.
    The more a category is liked, the more weight it gets (EMA update).
    """
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        return

    prefs = get_or_create_prefs(db, owner_username)

    # Learning rate (how fast we adapt)
    alpha = 0.1

    # Target weight based on rating (stars 1-5 maps to 0.0-1.0)
    target = (rating - 1) / 4.0

    # Update weights for all categories in this segment
    categories = segment.categories or []
    for cat in categories:
        cat = cat.lower()
        if "hook" in cat:
            prefs.pref_hooks = (1 - alpha) * prefs.pref_hooks + alpha * target
        elif "comedy" in cat or "punchline" in cat:
            prefs.pref_comedy = (1 - alpha) * prefs.pref_comedy + alpha * target
        elif "insight" in cat or "knowledge" in cat:
            prefs.pref_insights = (1 - alpha) * prefs.pref_insights + alpha * target
        elif "emotional" in cat:
            prefs.pref_emotional = (1 - alpha) * prefs.pref_emotional + alpha * target
        elif "controversial" in cat:
            prefs.pref_controversial = (1 - alpha) * prefs.pref_controversial + alpha * target
        elif "quotable" in cat:
            prefs.pref_quotable = (1 - alpha) * prefs.pref_quotable + alpha * target

    # Update preferred duration if highly rated
    if rating >= 4 and segment.duration:
        prefs.preferred_min_duration = int((1 - alpha) * prefs.preferred_min_duration + alpha * (segment.duration - 5))
        prefs.preferred_max_duration = int((1 - alpha) * prefs.preferred_max_duration + alpha * (segment.duration + 5))

    prefs.data_points += 1
    prefs.updated_at = datetime.utcnow()
    db.commit()


def get_preference_instructions(db: Session, owner_username: Optional[str] = None) -> str:
    """Generate natural language instructions for the AI based on learned preferences."""
    prefs = get_or_create_prefs(db, owner_username)

    if prefs.data_points < 3:
        return "No specific user preferences yet. Focus on generally high-quality viral moments."

    instructions = []

    weights = [
        ("hooks", prefs.pref_hooks),
        ("comedy", prefs.pref_comedy),
        ("insights", prefs.pref_insights),
        ("emotional moments", prefs.pref_emotional),
        ("controversial takes", prefs.pref_controversial),
        ("quotable one-liners", prefs.pref_quotable),
    ]
    weights.sort(key=lambda x: x[1], reverse=True)

    high_prefs = [w[0] for w in weights if w[1] > 0.6]
    low_prefs = [w[0] for w in weights if w[1] < 0.4]

    if high_prefs:
        instructions.append(f"PRIORITIZE these types of content: {', '.join(high_prefs)}.")
    if low_prefs:
        instructions.append(f"AVOID or de-prioritize these types: {', '.join(low_prefs)}.")

    instructions.append(
        f"TARGET DURATION: Preferred length is between {max(15, prefs.preferred_min_duration)} "
        f"and {min(90, prefs.preferred_max_duration)} seconds."
    )

    return " ".join(instructions)
