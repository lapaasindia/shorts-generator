"""
AI Provider Service - Abstraction for multiple AI backends.
Supports: Google CLI (Gemini), Codex CLI, OpenAI API, Manual Input
"""
import os
import json
import subprocess
import hashlib
from typing import List, Optional
from datetime import datetime
from services.preference_service import get_preference_instructions
from services.scene_detector import detect_scenes
from services.style_catalog import get_edit_template, get_quick_preset

# Paths
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")
CACHE_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "storage", "cache")


def load_ai_config() -> dict:
    """Load AI provider configuration."""
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r') as f:
            config = json.load(f)
            return config.get("ai_provider", {})
    return {"active": "manual"}


def get_cache_key(prompt: str) -> str:
    """Generate cache key for a prompt."""
    return hashlib.md5(prompt.encode()).hexdigest()


def get_cached_response(prompt: str) -> Optional[dict]:
    """Check if response is cached."""
    cache_key = get_cache_key(prompt)
    cache_file = os.path.join(CACHE_PATH, f"{cache_key}.json")

    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            return json.load(f)
    return None


def cache_response(prompt: str, response: dict):
    """Cache AI response."""
    os.makedirs(CACHE_PATH, exist_ok=True)
    cache_key = get_cache_key(prompt)
    cache_file = os.path.join(CACHE_PATH, f"{cache_key}.json")

    with open(cache_file, 'w') as f:
        json.dump(response, f)


def call_google_cli(prompt: str, config: dict) -> dict:
    """Call Google Gemini via CLI."""
    command = config.get("command", "gemini")
    model = config.get("model", "gemini-1.5-pro")

    try:
        # Write prompt to temp file
        prompt_file = "/tmp/reelmaker_prompt.txt"
        with open(prompt_file, 'w') as f:
            f.write(prompt)

        cmd = [command, "-m", model, "-f", prompt_file]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"error": result.stderr}

        # Parse JSON from response
        response_text = result.stdout.strip()

        # Try to extract JSON from response
        json_match = extract_json_from_text(response_text)
        if json_match:
            return json_match

        return {"error": "Could not parse JSON from response", "raw": response_text}

    except FileNotFoundError:
        return {"error": f"Command '{command}' not found. Please install Google CLI."}
    except subprocess.TimeoutExpired:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}


def call_codex_cli(prompt: str, config: dict) -> dict:
    """Call OpenAI Codex via CLI."""
    command = config.get("command", "codex")
    model = config.get("model", "gpt-4o")

    try:
        cmd = [command, "-m", model, "-p", prompt]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"error": result.stderr}

        response_text = result.stdout.strip()
        json_match = extract_json_from_text(response_text)
        if json_match:
            return json_match

        return {"error": "Could not parse JSON from response", "raw": response_text}

    except FileNotFoundError:
        return {"error": f"Command '{command}' not found. Please install Codex CLI."}
    except subprocess.TimeoutExpired:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}


def call_openai_api(prompt: str, config: dict) -> dict:
    """Call OpenAI API directly."""
    api_key = os.environ.get("OPENAI_API_KEY") or config.get("api_key", "")
    model = config.get("model", "gpt-4o")

    if not api_key:
        return {"error": "No OpenAI API key configured"}

    try:
        import openai
        client = openai.OpenAI(api_key=api_key)

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are an expert at analyzing Hindi podcast content for viral potential. Always respond with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=4000
        )

        response_text = response.choices[0].message.content
        json_match = extract_json_from_text(response_text)
        if json_match:
            return json_match

        return {"error": "Could not parse JSON from response", "raw": response_text}

    except Exception as e:
        return {"error": str(e)}


def extract_json_from_text(text: str) -> Optional[dict]:
    """Extract JSON object or array from text response."""
    # Try direct parsing
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON in markdown code blocks
    import re
    json_pattern = r'```(?:json)?\s*([\s\S]*?)```'
    matches = re.findall(json_pattern, text)

    for match in matches:
        try:
            return json.loads(match.strip())
        except json.JSONDecodeError:
            continue

    # Try to find raw JSON object/array
    for start_char, end_char in [('{', '}'), ('[', ']')]:
        start_idx = text.find(start_char)
        if start_idx != -1:
            # Find matching end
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
    """Generate the prompt for viral moment detection with non-linear timeline strategy."""
    template_name = edit_template.get("name", "Storyteller") if edit_template else "Storyteller"
    template_guidance = edit_template.get("prompt_guidance", "") if edit_template else ""
    hook_strategy = edit_template.get("hook_strategy", "") if edit_template else ""
    preset_name = quick_preset.get("name", "Sudo") if quick_preset else "Sudo"
    preset_guidance = quick_preset.get("prompt_guidance", "") if quick_preset else ""
    caption_style = quick_preset.get("caption_style", "") if quick_preset else ""

    return f"""You are an expert Hindi podcast clip curator specializing in viral short-form content for Instagram Reels, YouTube Shorts, and TikTok.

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

5. suggested_hook: Catchy text overlay for the opening (Hindi)
6. suggested_caption: Instagram/YouTube caption (Hindi + English mix, max 150 chars)
7. suggested_hashtags: Array of 5 relevant hashtags
8. ai_reasoning: Why this will go viral + why this structure works (2-3 sentences)

=== CLIP STRUCTURE EXAMPLES ===

Example 1 - "Shocking Statement First":
- Hook (10:12): "मैंने अपनी पूरी जिंदगी गलत decisions लिए थे..."
- Context 1 (3:22): Background about their career
- Context 2 (5:45): The turning point moment
- Return briefly to hook for impact

Example 2 - "Valuable Insight First":
- Hook (15:30): "अगर आप यह एक चीज़ कर लो, success guaranteed है"
- Context (12:15): The problem most people face
- Payoff (15:45): The complete insight with examples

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
        "text": "मैंने अपनी पूरी जिंदगी गलत decisions लिए थे...",
        "hook_type": "shocking_statement"
      }},
      "context_segments": [
        {{
          "start_time": 202.0,
          "end_time": 220.5,
          "text": "...",
          "purpose": "Background context"
        }},
        {{
          "start_time": 345.0,
          "end_time": 360.0,
          "text": "...",
          "purpose": "The key turning point"
        }}
      ],
      "viral_score": 87,
      "clip_structure": {{
        "opening_hook_duration": 12,
        "context_order": [0, 1],
        "return_to_hook": true,
        "total_duration": 45
      }},
      "suggested_hook": "सुनो ये carefully... 🔥",
      "suggested_caption": "यही truth है जो कोई नहीं बताता 💯 #motivation",
      "suggested_hashtags": ["#hindi", "#podcast", "#viral", "#trending", "#reels"],
      "ai_reasoning": "Opens with shocking personal admission that creates curiosity. Context segments build the story arc. Return to hook creates satisfying closure."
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
    """
    Auto-generate segments from subtitle entries without AI.
    Uses heuristics to find potentially interesting segments.
    """
    import random

    # Filter entries within time range (entries are SubtitleEntry objects with .start_time, .end_time, .text)
    chunk_entries = [e for e in entries if start <= e.start_time <= end]

    if not chunk_entries:
        return []

    segments = []
    segment_duration = min(max(30, min_duration), max_duration)

    # Group entries into potential clips
    current_segment_start = None
    current_text = []

    for entry in chunk_entries:
        if current_segment_start is None:
            current_segment_start = entry.start_time
            current_text = [entry.text]
        elif entry.start_time - current_segment_start < segment_duration:
            current_text.append(entry.text)
        else:
            # Save segment if it has enough content
            if len(current_text) >= 3:
                segment_end = min(entry.start_time, current_segment_start + segment_duration)
                transcript = " ".join(current_text)[:200]

                segments.append({
                    "start_time": current_segment_start,
                    "end_time": segment_end,
                    "transcript_excerpt": transcript,
                    "viral_score": random.randint(40, 85),
                    "viral_type": random.choice(["insight", "hook", "quotable", "emotional"]),
                    "suggested_hook": f"🎙️ {transcript[:50]}..." if len(transcript) > 50 else transcript,
                    "suggested_caption": f"{transcript[:100]}... #podcast #viral",
                    "suggested_hashtags": ["#podcast", "#clips", "#viral", "#reels", "#shorts"],
                    "ai_reasoning": "Auto-generated segment from subtitle timing (Manual Mode)"
                })

            current_segment_start = entry.start_time
            current_text = [entry.text]

    # Add final segment
    if current_segment_start and len(current_text) >= 3:
        transcript = " ".join(current_text)[:200]
        segments.append({
            "start_time": current_segment_start,
            "end_time": min(end, current_segment_start + segment_duration),
            "transcript_excerpt": transcript,
            "viral_score": random.randint(40, 85),
            "viral_type": "insight",
            "suggested_hook": f"🎙️ {transcript[:50]}..." if len(transcript) > 50 else transcript,
            "suggested_caption": f"{transcript[:100]}... #podcast #viral",
            "suggested_hashtags": ["#podcast", "#clips", "#viral", "#reels", "#shorts"],
            "ai_reasoning": "Auto-generated segment from subtitle timing (Manual Mode)"
        })

    # Limit to target count
    if len(segments) > target_count:
        segments = sorted(segments, key=lambda x: x["viral_score"], reverse=True)[:target_count]

    return segments


def analyze_with_ai(prompt: str, use_cache: bool = True) -> dict:
    """
    Analyze content using the configured AI provider.

    Returns:
        dict with 'segments' key on success, or 'error' key on failure
    """
    # Check cache first
    if use_cache:
        cached = get_cached_response(prompt)
        if cached:
            print("📦 Using cached AI response")
            return cached

    config = load_ai_config()
    active_provider = config.get("active", "manual")

    print(f"🤖 Using AI provider: {active_provider}")

    result = None

    if active_provider == "google_cli":
        google_config = config.get("google_cli", {})
        if google_config.get("enabled", False):
            result = call_google_cli(prompt, google_config)

    elif active_provider == "codex_cli":
        codex_config = config.get("codex_cli", {})
        if codex_config.get("enabled", False):
            result = call_codex_cli(prompt, codex_config)

    elif active_provider == "openai_api":
        openai_config = config.get("openai_api", {})
        if openai_config.get("enabled", False):
            result = call_openai_api(prompt, openai_config)

    elif active_provider == "manual":
        # In manual mode, we generate sample segments automatically
        # based on subtitle timing rather than waiting for external AI
        return {
            "manual_mode": True,
            "auto_generate": True,
            "message": "Manual mode - auto-generating segments from subtitle timing"
        }

    if result and "error" not in result:
        cache_response(prompt, result)
        return result

    return result or {"error": f"Provider '{active_provider}' not configured or failed"}


def analyze_transcript_for_viral_moments(
    episode_id: int,
    subtitle_path: str,
    target_count: int = 100
):
    """
    Background task to analyze transcript and create segments.
    """
    from database import SessionLocal, Episode, Segment
    from services.subtitle_parser import parse_subtitle_file, get_transcript_chunks

    db = SessionLocal()

    try:
        # Load user preferences
        user_prefs_text = get_preference_instructions(db)

        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return

        quick_preset = get_quick_preset(getattr(episode, "preset_id", None))
        edit_template = get_edit_template(getattr(episode, "edit_template_id", None))
        min_duration = episode.min_clip_duration or quick_preset.get("min_clip_duration", 15)
        max_duration = episode.max_clip_duration or quick_preset.get("max_clip_duration", 60)
        aspect_ratio = episode.aspect_ratio or quick_preset.get("aspect_ratio", "9:16")

        # Detect scenes (Module 1.3)
        print(f"🎬 Detecting scenes in: {episode.video_file}")
        scenes = detect_scenes(episode.video_file) if episode.video_file else []
        print(f"📍 Found {len(scenes)} scene points")

        # Prepare scene text for prompt
        scenes_text = ""
        if scenes:
            scenes_text = "\nVIDEO SCENE CUTS (use these to snap clip start/end times):\n"
            # Just show a sample if too many
            display_scenes = scenes[:100]
            scenes_text += ", ".join([f"{s:.2f}" for s in display_scenes])
            if len(scenes) > 100:
                scenes_text += "... [truncated]"

        print(f"📝 Parsing subtitles: {subtitle_path}")

        # Parse subtitles
        entries = parse_subtitle_file(subtitle_path)
        if not entries:
            episode.status = "error"
            episode.error_message = "No subtitles found in file"
            db.commit()
            return

        print(f"📊 Found {len(entries)} subtitle entries")

        # Get transcript chunks
        chunks = get_transcript_chunks(entries, chunk_duration=600)  # 10 min chunks

        # Calculate target per chunk
        target_per_chunk = max(10, target_count // len(chunks))

        all_segments = []

        for i, (start, end, transcript) in enumerate(chunks):
            print(f"🔍 Analyzing chunk {i+1}/{len(chunks)} ({start:.0f}s - {end:.0f}s)")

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

            result = analyze_with_ai(prompt)

            if result.get("manual_mode") and result.get("auto_generate"):
                # Auto-generate segments from subtitle timing
                print(f"🔧 Manual mode: Auto-generating segments from subtitles")
                auto_segments = auto_generate_segments_from_entries(
                    entries,
                    start,
                    end,
                    target_per_chunk,
                    min_duration=min_duration,
                    max_duration=max_duration,
                )
                all_segments.extend(auto_segments)
                continue

            if result.get("manual_mode"):
                # Old behavior - wait for manual input
                episode.status = "awaiting_manual_ai"
                episode.error_message = json.dumps({
                    "message": "Manual AI input required",
                    "chunks_remaining": len(chunks) - i,
                    "prompt": prompt
                })
                db.commit()
                return

            if "error" in result:
                print(f"⚠️ AI error: {result['error']}")
                continue

            segments = result.get("segments", [])
            all_segments.extend(segments)

        print(f"✨ Found {len(all_segments)} potential viral moments")

        # Create segment records
        for seg_data in all_segments:
            # Handle new hook + context structure or legacy format
            if "hook_segment" in seg_data:
                # New non-linear format
                hook = seg_data.get("hook_segment", {})
                context = seg_data.get("context_segments", [])
                clip_structure = seg_data.get("clip_structure", {})

                # Calculate total time span
                all_times = [hook.get("start_time", 0), hook.get("end_time", 0)]
                for ctx in context:
                    all_times.extend([ctx.get("start_time", 0), ctx.get("end_time", 0)])

                start_time = min(all_times) if all_times else 0
                end_time = max(all_times) if all_times else 0

                # Build full transcript
                transcript_parts = [hook.get("text", "")]
                for ctx in context:
                    transcript_parts.append(ctx.get("text", ""))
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
                    ai_reasoning=seg_data.get("ai_reasoning", ""),
                    suggested_hook=seg_data.get("suggested_hook", ""),
                    suggested_caption=seg_data.get("suggested_caption", ""),
                    suggested_hashtags=seg_data.get("suggested_hashtags", []),
                    # Store full structure as JSON in ai_reasoning for clip generation
                    status="pending"
                )
                # Store the full clip structure in a way it can be retrieved
                segment.ai_reasoning = json.dumps({
                    "reasoning": seg_data.get("ai_reasoning", ""),
                    "hook_segment": hook,
                    "context_segments": context,
                    "clip_structure": clip_structure
                })
            else:
                # Legacy/simple format or auto-generated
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
                    status="pending"
                )
            db.add(segment)

        episode.actual_reel_count = len(all_segments)
        episode.status = "ready"
        episode.processed_at = datetime.utcnow()
        db.commit()

        print(f"✅ Episode processing complete: {len(all_segments)} segments created")

    except Exception as e:
        episode.status = "error"
        episode.error_message = str(e)
        db.commit()
        print(f"❌ Error: {e}")
    finally:
        db.close()


def import_manual_ai_response(episode_id: int, response_json: dict):
    """
    Import AI response from manual mode.

    Args:
        episode_id: Episode to import segments for
        response_json: JSON response from AI with 'segments' array
    """
    from database import SessionLocal, Episode, Segment

    db = SessionLocal()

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
                status="pending"
            )
            db.add(segment)

        episode.actual_reel_count = (episode.actual_reel_count or 0) + len(segments)
        episode.status = "ready"
        episode.processed_at = datetime.utcnow()
        db.commit()

        return {"message": f"Imported {len(segments)} segments"}

    finally:
        db.close()
