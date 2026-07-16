from fastapi import APIRouter, Depends
from typing import List, Dict
import random
from datetime import datetime, timedelta

router = APIRouter()

@router.get("/aggregate")
async def get_aggregate_performance():
    """Get aggregate metrics across all platforms."""
    return {
        "total_views": 1254300,
        "total_likes": 84200,
        "total_shares": 12500,
        "avg_engagement_rate": 7.8,
        "viral_prediction_accuracy": 92.4,
        "platform_breakdown": [
            {"name": "Instagram Reels", "views": 850000, "engagement": 8.2},
            {"name": "YouTube Shorts", "views": 320000, "engagement": 6.8},
            {"name": "TikTok", "views": 84300, "engagement": 9.1}
        ]
    }

@router.get("/trending")
async def get_trending_clips():
    """Get top performing clips."""
    # Mock data linked to clips
    return [
        {
            "clip_id": 1,
            "title": "The Secret to Success",
            "views": 45000,
            "likes": 3200,
            "platform": "Instagram",
            "trend": "up"
        },
        {
            "clip_id": 2,
            "title": "Failed Decisions",
            "views": 38000,
            "likes": 2800,
            "platform": "YouTube",
            "trend": "up"
        },
        {
            "clip_id": 5,
            "title": "Why Focus Matters",
            "views": 31000,
            "likes": 2100,
            "platform": "Instagram",
            "trend": "steady"
        }
    ]

@router.get("/accuracy")
async def get_prediction_accuracy():
    """Get viral score vs actual performance correlation."""
    data = []
    base_time = datetime.now() - timedelta(days=30)
    for i in range(30):
        data.append({
            "date": (base_time + timedelta(days=i)).strftime("%Y-%m-%d"),
            "predicted": random.randint(70, 95),
            "actual": random.randint(65, 98)
        })
    return data
