"""
AI provider abstraction for the podcast batch workflow: CLI-based providers
(no API key needed), a manual copy-paste workflow, response caching, and the
batch-of-N hook+context viral analysis prompt.

This is deliberately a SEPARATE pipeline from shorts_generator/highlights.py,
not an extension of it -- the two have incompatible request/response shapes
(single-highlight-per-call vs. batch-of-up-to-100-with-hook/context
structure). shorts_generator/highlights.py is untouched; the existing
Create-tab flow keeps using it as-is.

Ported from the ReelMaker prototype's ai_provider.py with these changes:
- call_openai_api is dropped; the "openai" provider routes through
  shorts_generator/local/llm.py's call_openai_llm instead (near-duplicate).
- call_google_cli/call_codex_cli write the prompt to a real temp file
  (tempfile) instead of a hardcoded shared /tmp path.
- Provider selection and CLI command/model come from shorts_generator.config
  env vars instead of a config/settings.json file (this app has no such file).
- Response cache lives under DATA_DIR instead of a storage/cache folder.
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from typing import Optional

from .. import config as shorts_config
from ..local.llm import call_openai_llm
from .models import DATA_DIR, Episode, Segment, get_db_session
from .preferences import get_preference_instructions
from .scene_detector import detect_scenes
from .style_catalog import get_edit_template, get_quick_preset
from .subtitle_parser import get_transcript_chunks, parse_subtitle_file

CACHE_PATH = os.path.join(str(DATA_DIR), "podcast_cache")


def get_cache_key(prompt: str) -> str:
    """Generate cache key for a prompt."""
    return hashlib.md5(prompt.encode()).hexdigest()


def get_cached_response(prompt: str) -> Optional[dict]:
    """Check if response is cached."""
    cache_file = os.path.join(CACHE_PATH, f"{get_cache_key(prompt)}.json")
    if os.path.exists(cache_file):
        with open(cache_file, "r") as f:
            return json.load(f)
    return None


def cache_response(prompt: str, response: dict) -> None:
    """Cache an AI response."""
    os.makedirs(CACHE_PATH, exist_ok=True)
    cache_file = os.path.join(CACHE_PATH, f"{get_cache_key(prompt)}.json")
    with open(cache_file, "w") as f:
        json.dump(response, f)


def extract_json_from_text(text: str) -> Optional[dict]:
    """Extract a JSON object or array from a raw/markdown-wrapped text response."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    json_pattern = r"```(?:json)?\s*([\s\S]*?)```"
    for match in re.findall(json_pattern, text):
        try:
            return json.loads(match.strip())
        except json.JSONDecodeError:
            continue

    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start_idx = text.find(start_char)
        if start_idx != -1:
            depth = 0
            for i, char in enumerate(text[start_idx:]):
                if char == start_char:
                    depth += 1
                elif char == end_char:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[start_idx:start_idx + i + 1])
                        except json.JSONDecodeError:
                            break
    return None


def call_google_cli(prompt: str, config: dict) -> dict:
    """Call Google Gemini via a locally installed CLI (no API key needed)."""
    command = config.get("command", "gemini")
    model = config.get("model", "gemini-1.5-pro")

    prompt_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write(prompt)
            prompt_file = f.name

        cmd = [command, "-m", model, "-f", prompt_file]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"error": result.stderr}

        response_text = result.stdout.strip()
        parsed = extract_json_from_text(response_text)
        if parsed:
            return parsed
        return {"error": "Could not parse JSON from response", "raw": response_text}

    except FileNotFoundError:
        return {"error": f"Command '{command}' not found. Install the Google Gemini CLI."}
    except subprocess.TimeoutExpired:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}
    finally:
        if prompt_file and os.path.exists(prompt_file):
            os.remove(prompt_file)


def call_codex_cli(prompt: str, config: dict) -> dict:
    """Call OpenAI Codex via a locally installed CLI (no API key needed)."""
    command = config.get("command", "codex")
    model = config.get("model", "gpt-4o")

    try:
        cmd = [command, "-m", model, "-p", prompt]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"error": result.stderr}

        response_text = result.stdout.strip()
        parsed = extract_json_from_text(response_text)
        if parsed:
            return parsed
        return {"error": "Could not parse JSON from response", "raw": response_text}

    except FileNotFoundError:
        return {"error": f"Command '{command}' not found. Install the Codex CLI."}
    except subprocess.TimeoutExpired:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}


def _call_openai(prompt: str) -> dict:
    """Route the 'openai' provider through local/llm.py's existing OpenAI
    backend (shares OPENAI_API_KEY/OPENAI_MODEL with the Create-tab pipeline)
    instead of a second, near-identical OpenAI client call."""
    try:
        response_text = call_openai_llm(prompt)
    except Exception as e:
        return {"error": str(e)}

    parsed = extract_json_from_text(response_text)
    if parsed:
        return parsed
    return {"error": "Could not parse JSON from response", "raw": response_text}


def generate_viral_analysis_prompt(
    episode_title: str,
    transcript: str,
    target_count: int = 100,
    user_prefs: str = "",
    edit_template: Optional[dict] = None,
    quick_preset: Optional[dict] = None,
    min_clip_duration: int = 15,
    max_clip_duration: int = 60,
    aspect_ratio: str = "9:16",
) -> str:
    """Generate the prompt for batch viral moment detection with the
    non-linear "hook first, then context" timeline strategy."""
    template_name = edit_template.get("name", "Storyteller") if edit_template else "Storyteller"
    template_guidance = edit_template.get("prompt_guidance", "") if edit_template else ""
    hook_strategy = edit_template.get("hook_strategy", "") if edit_template else ""
    preset_name = quick_preset.get("name", "Sudo") if quick_preset else "Sudo"
    preset_guidance = quick_preset.get("prompt_guidance", "") if quick_preset else ""
    caption_style = quick_preset.get("caption_style", "") if quick_preset else ""

    return f"""You are an expert podcast clip curator specializing in viral short-form content for Instagram Reels, YouTube Shorts, and TikTok.

PODCAST CONTEXT:
- Episode Title: {episode_title}
- Target Clips: {target_count}
- Edit Template: {template_name}
- Quick Preset: {preset_name}
- Output Aspect Ratio: {aspect_ratio}
- Target Duration Window: {min_clip_duration}-{max_clip_duration} seconds

USER PREFERENCES & TASTE:
{user_prefs}

CREATIVE TEMPLATE DIRECTION:
- Hook Strategy: {hook_strategy}
- Selection Guidance: {template_guidance}

QUICK PRESET / CAPTION DIRECTION:
- Caption Style: {caption_style}
- Preset Guidance: {preset_guidance}

TRANSCRIPT (with timestamps):
{transcript}

=== NON-LINEAR TIMELINE STRATEGY ===
Create clips using the "Hook First" technique:
1. START with the most SHOCKING, VALUABLE, or CONTROVERSIAL moment - even if it's from later in the video
2. Then CUT BACK to earlier parts to provide CONTEXT
3. Keep pacing FAST and ENGAGING
4. Ensure the COMPLETE clip makes narrative sense

=== ANALYZE and identify the TOP {target_count} viral clip opportunities ===

For each clip, provide:

1. hook_segment: The SHOCKING/VALUABLE opening moment
   - start_time: Timestamp in SECONDS where the hook starts
   - end_time: Timestamp in SECONDS where the hook ends (5-15 seconds)
   - text: The exact hook text
   - hook_type: One of ["shocking_statement", "controversial_take", "valuable_insight", "emotional_moment", "funny_punchline", "cliffhanger"]

2. context_segments: Array of 1-3 segments that provide CONTEXT (shown AFTER the hook)
   Each context segment has:
   - start_time: Timestamp in SECONDS
   - end_time: Timestamp in SECONDS
   - text: The context text
   - purpose: Why this context is needed

3. viral_score: 1-100 (be VERY selective - only high-impact moments)

4. clip_structure: How to assemble the final clip
   - opening_hook_duration: Seconds to show hook at start (5-15s)
   - context_order: Array of context segment indices in playback order
   - return_to_hook: Boolean - whether to return to hook moment at end
   - total_duration: Estimated final clip duration ({min_clip_duration}-{max_clip_duration} seconds ideal)

5. suggested_hook: Catchy text overlay for the opening
6. suggested_caption: Instagram/YouTube caption (max 150 chars)
7. suggested_hashtags: Array of 5 relevant hashtags
8. ai_reasoning: Why this will go viral + why this structure works (2-3 sentences)

=== IMPORTANT RULES ===
- Focus on QUALITY over quantity - not everything is viral-worthy
- Hook must be IMMEDIATELY attention-grabbing (first 3 seconds critical)
- Context should be CONCISE (cut ruthlessly)
- Ensure logical flow even with non-linear timeline
- Total clip should be {min_clip_duration}-{max_clip_duration} seconds for this preset
- Clips must make COMPLETE SENSE when played in the non-linear order
- Suggested hooks and captions should fit the selected template and caption style

Return ONLY valid JSON:
{{
  "segments": [
    {{
      "hook_segment": {{
        "start_time": 612.5,
        "end_time": 625.2,
        "text": "...",
        "hook_type": "shocking_statement"
      }},
      "context_segments": [
        {{
          "start_time": 202.0,
          "end_time": 220.5,
          "text": "...",
          "purpose": "Background context"
        }}
      ],
      "viral_score": 87,
      "clip_structure": {{
        "opening_hook_duration": 12,
        "context_order": [0],
        "return_to_hook": true,
        "total_duration": 45
      }},
      "suggested_hook": "...",
      "suggested_caption": "...",
      "suggested_hashtags": ["#podcast", "#viral", "#trending", "#reels", "#shorts"],
      "ai_reasoning": "..."
    }}
  ]
}}"""


def auto_generate_segments_from_entries(
    entries: list,
    start: float,
    end: float,
    target_count: int,
    min_duration: int = 15,
    max_duration: int = 60,
) -> list:
    """Auto-generate segments from subtitle entries without AI, using simple
    heuristics. Used by the 'manual' provider so the workflow is usable with
    zero AI configuration."""
    import random

    chunk_entries = [e for e in entries if start <= e.start_time <= end]
    if not chunk_entries:
        return []

    segments = []
    segment_duration = min(max(30, min_duration), max_duration)

    current_segment_start = None
    current_text: list = []

    for entry in chunk_entries:
        if current_segment_start is None:
            current_segment_start = entry.start_time
            current_text = [entry.text]
        elif entry.start_time - current_segment_start < segment_duration:
            current_text.append(entry.text)
        else:
            if len(current_text) >= 3:
                segment_end = min(entry.start_time, current_segment_start + segment_duration)
                transcript = " ".join(current_text)[:200]
                segments.append({
                    "start_time": current_segment_start,
                    "end_time": segment_end,
                    "transcript_excerpt": transcript,
                    "viral_score": random.randint(40, 85),
                    "viral_type": random.choice(["insight", "hook", "quotable", "emotional"]),
                    "suggested_hook": f"{transcript[:50]}..." if len(transcript) > 50 else transcript,
                    "suggested_caption": f"{transcript[:100]}... #podcast #viral",
                    "suggested_hashtags": ["#podcast", "#clips", "#viral", "#reels", "#shorts"],
                    "ai_reasoning": "Auto-generated segment from subtitle timing (manual mode)",
                })
            current_segment_start = entry.start_time
            current_text = [entry.text]

    if current_segment_start and len(current_text) >= 3:
        transcript = " ".join(current_text)[:200]
        segments.append({
            "start_time": current_segment_start,
            "end_time": min(end, current_segment_start + segment_duration),
            "transcript_excerpt": transcript,
            "viral_score": random.randint(40, 85),
            "viral_type": "insight",
            "suggested_hook": f"{transcript[:50]}..." if len(transcript) > 50 else transcript,
            "suggested_caption": f"{transcript[:100]}... #podcast #viral",
            "suggested_hashtags": ["#podcast", "#clips", "#viral", "#reels", "#shorts"],
            "ai_reasoning": "Auto-generated segment from subtitle timing (manual mode)",
        })

    if len(segments) > target_count:
        segments = sorted(segments, key=lambda x: x["viral_score"], reverse=True)[:target_count]
    return segments


def _provider_config_for(active_provider: str) -> dict:
    if active_provider == "google_cli":
        return {"command": shorts_config.PODCAST_GEMINI_CLI_COMMAND, "model": shorts_config.PODCAST_GEMINI_CLI_MODEL}
    if active_provider == "codex_cli":
        return {"command": shorts_config.PODCAST_CODEX_CLI_COMMAND, "model": shorts_config.PODCAST_CODEX_CLI_MODEL}
    return {}


def analyze_with_ai(
    prompt: str,
    active_provider: Optional[str] = None,
    provider_config: Optional[dict] = None,
    use_cache: bool = True,
) -> dict:
    """Analyze content using the configured AI provider.

    Returns a dict with a 'segments' key on success, an 'error' key on
    failure, or the manual-mode sentinel {'manual_mode': True, ...}.
    """
    if use_cache:
        cached = get_cached_response(prompt)
        if cached:
            return cached

    active_provider = (active_provider or shorts_config.PODCAST_AI_PROVIDER or "openai").lower()
    provider_config = provider_config if provider_config is not None else _provider_config_for(active_provider)

    result = None
    if active_provider == "google_cli":
        result = call_google_cli(prompt, provider_config)
    elif active_provider == "codex_cli":
        result = call_codex_cli(prompt, provider_config)
    elif active_provider == "openai":
        result = _call_openai(prompt)
    elif active_provider == "manual":
        return {
            "manual_mode": True,
            "auto_generate": True,
            "message": "Manual mode - auto-generating segments from subtitle timing",
        }

    if result and "error" not in result:
        cache_response(prompt, result)
        return result
    return result or {"error": f"Provider '{active_provider}' not configured or failed"}


def analyze_transcript_for_viral_moments(
    episode_id: int,
    subtitle_path: str,
    target_count: int = 100,
) -> None:
    """Background job: chunk the transcript, rank viral moments per chunk via
    the configured AI provider, and create Segment rows."""
    db = get_db_session()
    episode = None
    try:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return

        user_prefs_text = get_preference_instructions(db, episode.owner_username)

        quick_preset = get_quick_preset(getattr(episode, "preset_id", None))
        edit_template = get_edit_template(getattr(episode, "edit_template_id", None))
        min_duration = episode.min_clip_duration or quick_preset.get("min_clip_duration", 15)
        max_duration = episode.max_clip_duration or quick_preset.get("max_clip_duration", 60)
        aspect_ratio = episode.aspect_ratio or quick_preset.get("aspect_ratio", "9:16")

        scenes = detect_scenes(episode.video_file) if episode.video_file else []
        scenes_text = ""
        if scenes:
            display_scenes = scenes[:100]
            scenes_text = "\nVIDEO SCENE CUTS (use these to snap clip start/end times):\n"
            scenes_text += ", ".join([f"{s:.2f}" for s in display_scenes])
            if len(scenes) > 100:
                scenes_text += "... [truncated]"

        entries = parse_subtitle_file(subtitle_path)
        if not entries:
            episode.status = "error"
            episode.error_message = "No subtitles found in file"
            db.commit()
            return

        chunks = get_transcript_chunks(entries, chunk_duration=600)
        target_per_chunk = max(10, target_count // max(1, len(chunks)))

        all_segments = []
        active_provider = shorts_config.PODCAST_AI_PROVIDER
        provider_config = _provider_config_for(active_provider)

        for start, end, transcript in chunks:
            prompt = generate_viral_analysis_prompt(
                episode_title=episode.title,
                transcript=transcript,
                target_count=target_per_chunk,
                user_prefs=user_prefs_text + scenes_text,
                edit_template=edit_template,
                quick_preset=quick_preset,
                min_clip_duration=min_duration,
                max_clip_duration=max_duration,
                aspect_ratio=aspect_ratio,
            )

            result = analyze_with_ai(prompt, active_provider=active_provider, provider_config=provider_config)

            if result.get("manual_mode") and result.get("auto_generate"):
                all_segments.extend(
                    auto_generate_segments_from_entries(
                        entries, start, end, target_per_chunk,
                        min_duration=min_duration, max_duration=max_duration,
                    )
                )
                continue

            if "error" in result:
                continue

            all_segments.extend(result.get("segments", []))

        for seg_data in all_segments:
            if "hook_segment" in seg_data:
                hook = seg_data.get("hook_segment", {})
                context = seg_data.get("context_segments", [])
                clip_structure = seg_data.get("clip_structure", {})

                all_times = [hook.get("start_time", 0), hook.get("end_time", 0)]
                for ctx in context:
                    all_times.extend([ctx.get("start_time", 0), ctx.get("end_time", 0)])
                start_time = min(all_times) if all_times else 0
                end_time = max(all_times) if all_times else 0

                transcript_parts = [hook.get("text", "")] + [ctx.get("text", "") for ctx in context]
                transcript = " | ".join(filter(None, transcript_parts))[:500]

                segment = Segment(
                    episode_id=episode_id,
                    start_time=start_time,
                    end_time=end_time,
                    duration=clip_structure.get("total_duration", end_time - start_time),
                    transcript=transcript,
                    viral_score=seg_data.get("viral_score", 50),
                    confidence_score=seg_data.get("viral_score", 50) / 100,
                    categories=[hook.get("hook_type", "insight")],
                    suggested_hook=seg_data.get("suggested_hook", ""),
                    suggested_caption=seg_data.get("suggested_caption", ""),
                    suggested_hashtags=seg_data.get("suggested_hashtags", []),
                    status="pending",
                )
                segment.ai_reasoning = json.dumps({
                    "reasoning": seg_data.get("ai_reasoning", ""),
                    "hook_segment": hook,
                    "context_segments": context,
                    "clip_structure": clip_structure,
                })
            else:
                segment = Segment(
                    episode_id=episode_id,
                    start_time=seg_data.get("start_time", 0),
                    end_time=seg_data.get("end_time", 0),
                    duration=seg_data.get("end_time", 0) - seg_data.get("start_time", 0),
                    transcript=seg_data.get("transcript_excerpt", ""),
                    viral_score=seg_data.get("viral_score", 50),
                    confidence_score=seg_data.get("viral_score", 50) / 100,
                    categories=[seg_data.get("viral_type", "unknown")],
                    ai_reasoning=seg_data.get("ai_reasoning", ""),
                    suggested_hook=seg_data.get("suggested_hook", ""),
                    suggested_caption=seg_data.get("suggested_caption", ""),
                    suggested_hashtags=seg_data.get("suggested_hashtags", []),
                    status="pending",
                )
            db.add(segment)

        episode.actual_reel_count = len(all_segments)
        episode.status = "ready"
        episode.processed_at = datetime.utcnow()
        db.commit()

    except Exception as e:
        if episode is not None:
            episode.status = "error"
            episode.error_message = str(e)[:1000]
            db.commit()
    finally:
        db.close()


def import_manual_ai_response(episode_id: int, response_json: dict) -> dict:
    """Import segments from a manually pasted AI response (copy-paste workflow)."""
    db = get_db_session()
    try:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return {"error": "Episode not found"}

        segments = response_json.get("segments", [])
        for seg_data in segments:
            segment = Segment(
                episode_id=episode_id,
                start_time=seg_data.get("start_time", 0),
                end_time=seg_data.get("end_time", 0),
                duration=seg_data.get("end_time", 0) - seg_data.get("start_time", 0),
                transcript=seg_data.get("transcript_excerpt", ""),
                viral_score=seg_data.get("viral_score", 50),
                confidence_score=seg_data.get("viral_score", 50) / 100,
                categories=[seg_data.get("viral_type", "unknown")],
                ai_reasoning=seg_data.get("ai_reasoning", ""),
                suggested_hook=seg_data.get("suggested_hook", ""),
                suggested_caption=seg_data.get("suggested_caption", ""),
                suggested_hashtags=seg_data.get("suggested_hashtags", []),
                status="pending",
            )
            db.add(segment)

        episode.actual_reel_count = (episode.actual_reel_count or 0) + len(segments)
        episode.status = "ready"
        episode.processed_at = datetime.utcnow()
        db.commit()
        return {"message": f"Imported {len(segments)} segments"}
    finally:
        db.close()
