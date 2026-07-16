"""
Preference Service - Manage user tastes and adapt AI detection parameters.
"""
from sqlalchemy.orm import Session
from database import UserPreferences, Segment, Clip
from datetime import datetime

def get_or_create_prefs(db: Session) -> UserPreferences:
    """Get the singleton user preferences record."""
    prefs = db.query(UserPreferences).first()
    if not prefs:
        prefs = UserPreferences()
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs

def update_preferences_from_rating(db: Session, segment_id: int, rating: int):
    """
    Update preference weights based on a user rating.
    This is the "Improvement Algo" - the more you like a category, the more weight it gets.
    """
    segment = db.query(Segment).filter(Segment.id == segment_id).first()
    if not segment:
        return

    prefs = get_or_create_prefs(db)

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
    if rating >= 4:
        # Move preferred duration towards this clip's duration
        prefs.preferred_min_duration = int((1 - alpha) * prefs.preferred_min_duration + alpha * (segment.duration - 5))
        prefs.preferred_max_duration = int((1 - alpha) * prefs.preferred_max_duration + alpha * (segment.duration + 5))

    prefs.data_points += 1
    prefs.updated_at = datetime.utcnow()
    db.commit()

def get_preference_instructions(db: Session) -> str:
    """Generate natural language instructions for the AI based on user preferences."""
    prefs = get_or_create_prefs(db)

    if prefs.data_points < 3:
        return "No specific user preferences yet. Focus on generally high-quality viral moments."

    instructions = []

    # Identify high weights
    weights = [
        ("hooks", prefs.pref_hooks),
        ("comedy", prefs.pref_comedy),
        ("insights", prefs.pref_insights),
        ("emotional moments", prefs.pref_emotional),
        ("controversial takes", prefs.pref_controversial),
        ("quotable one-liners", prefs.pref_quotable)
    ]

    # Sort by weight
    weights.sort(key=lambda x: x[1], reverse=True)

    high_prefs = [w[0] for w in weights if w[1] > 0.6]
    low_prefs = [w[0] for w in weights if w[1] < 0.4]

    if high_prefs:
        instructions.append(f"PRIORITIZE these types of content: {', '.join(high_prefs)}.")
    if low_prefs:
        instructions.append(f"AVOID or de-prioritize these types: {', '.join(low_prefs)}.")

    instructions.append(f"TARGET DURATION: Preferred length is between {max(15, prefs.preferred_min_duration)} and {min(90, prefs.preferred_max_duration)} seconds.")

    return " ".join(instructions)
