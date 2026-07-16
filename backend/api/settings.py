"""
Settings API - Manage AI providers and app configuration.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import json
import os
from services.style_catalog import (
    DEFAULT_EDIT_TEMPLATE_ID,
    DEFAULT_QUICK_PRESET_ID,
    get_style_catalog,
)

router = APIRouter()

# Config path
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")


# ============== SCHEMAS ==============

class AIProviderSettings(BaseModel):
    active: str = "manual"
    google_cli: dict = {"enabled": False, "model": "gemini-1.5-pro", "command": "gemini"}
    codex_cli: dict = {"enabled": False, "model": "gpt-4o", "command": "codex"}
    openai_api: dict = {"enabled": False, "api_key": "", "model": "gpt-4o"}
    manual: dict = {"enabled": True}


class VideoSettings(BaseModel):
    default_target_reels: int = 100
    min_clip_duration: int = 15
    max_clip_duration: int = 90
    preferred_durations: List[int] = [15, 30, 45, 60]
    aspect_ratio: str = "9:16"
    quality_preset: str = "high"


class CreativeSettings(BaseModel):
    active_quick_preset_id: str = DEFAULT_QUICK_PRESET_ID
    active_edit_template_id: str = DEFAULT_EDIT_TEMPLATE_ID


class AppSettings(BaseModel):
    ai_provider: AIProviderSettings
    video: VideoSettings
    creative: CreativeSettings = CreativeSettings()


# ============== HELPERS ==============

def load_settings() -> dict:
    """Load settings from JSON file."""
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r') as f:
            return json.load(f)
    return {}


def save_settings(settings: dict):
    """Save settings to JSON file."""
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, 'w') as f:
        json.dump(settings, f, indent=2)


# ============== ENDPOINTS ==============

@router.get("/")
async def get_settings():
    """Get all settings."""
    return load_settings()


@router.put("/")
async def update_settings(settings: dict):
    """Update all settings."""
    current = load_settings()
    current.update(settings)
    save_settings(current)
    return current


@router.get("/ai-provider")
async def get_ai_provider_settings():
    """Get AI provider settings."""
    settings = load_settings()
    return settings.get("ai_provider", {})


@router.put("/ai-provider")
async def update_ai_provider_settings(ai_settings: AIProviderSettings):
    """Update AI provider settings."""
    settings = load_settings()
    settings["ai_provider"] = ai_settings.model_dump()
    save_settings(settings)
    return settings["ai_provider"]


@router.post("/ai-provider/test/{provider}")
async def test_ai_provider(provider: str):
    """Test connection to an AI provider."""
    import subprocess

    settings = load_settings()
    ai_config = settings.get("ai_provider", {})

    if provider == "google_cli":
        command = ai_config.get("google_cli", {}).get("command", "gemini")
        try:
            result = subprocess.run(
                [command, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                return {"status": "success", "message": f"Google CLI available: {result.stdout.strip()}"}
            else:
                return {"status": "error", "message": result.stderr}
        except FileNotFoundError:
            return {"status": "error", "message": f"Command '{command}' not found"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    elif provider == "codex_cli":
        command = ai_config.get("codex_cli", {}).get("command", "codex")
        try:
            result = subprocess.run(
                [command, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                return {"status": "success", "message": f"Codex CLI available: {result.stdout.strip()}"}
            else:
                return {"status": "error", "message": result.stderr}
        except FileNotFoundError:
            return {"status": "error", "message": f"Command '{command}' not found"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    elif provider == "openai_api":
        api_key = os.environ.get("OPENAI_API_KEY") or ai_config.get("openai_api", {}).get("api_key", "")
        if not api_key:
            return {"status": "error", "message": "No API key configured"}
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            client.models.list()
            return {"status": "success", "message": "OpenAI API connection successful"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    elif provider == "manual":
        return {"status": "success", "message": "Manual mode always available"}

    else:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider}")


@router.get("/video")
async def get_video_settings():
    """Get video processing settings."""
    settings = load_settings()
    return settings.get("video", {})


@router.put("/video")
async def update_video_settings(video_settings: VideoSettings):
    """Update video processing settings."""
    settings = load_settings()
    settings["video"] = video_settings.model_dump()
    save_settings(settings)
    return settings["video"]


@router.get("/creative")
async def get_creative_settings():
    """Get default creative preset/template selection."""
    settings = load_settings()
    return settings.get("creative", CreativeSettings().model_dump())


@router.put("/creative")
async def update_creative_settings(creative_settings: CreativeSettings):
    """Update default creative preset/template selection."""
    settings = load_settings()
    settings["creative"] = creative_settings.model_dump()
    save_settings(settings)
    return settings["creative"]


@router.get("/style-catalog")
async def get_styles():
    """Get selectable quick presets, edit templates, and planned templates."""
    return get_style_catalog()


@router.get("/prompt-template")
async def get_prompt_template():
    """Get the AI prompt template for manual mode."""
    return {
        "template": """You are an expert Hindi podcast clip curator specializing in viral short-form content.

PODCAST CONTEXT:
- Episode Title: {episode_title}
- Target Clips: {target_count}

TRANSCRIPT (with timestamps):
{transcript}

ANALYZE and identify the TOP {target_count} potentially viral moments. For each moment, provide:

1. start_time: Start timestamp in seconds
2. end_time: End timestamp in seconds
3. viral_type: One of [hook, punchline, insight, emotional, controversial, quotable]
4. transcript_excerpt: The exact text (max 200 chars)
5. viral_score: 1-100
6. suggested_hook: Rewritten catchy opening (if applicable)
7. suggested_caption: Instagram/YouTube caption
8. suggested_hashtags: Array of 5 relevant hashtags
9. ai_reasoning: Why this will go viral (2-3 sentences)

Return as JSON array:
{
  "segments": [
    {
      "start_time": 125.5,
      "end_time": 155.2,
      "viral_type": "insight",
      "transcript_excerpt": "...",
      "viral_score": 87,
      "suggested_hook": "...",
      "suggested_caption": "...",
      "suggested_hashtags": ["#hindi", "#podcast", ...],
      "ai_reasoning": "..."
    }
  ]
}""",
        "usage": "Copy this prompt, replace placeholders with your data, paste to any AI, then paste the response back."
    }
