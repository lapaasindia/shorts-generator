"""
Clip Generator Service - Generate video clips using FFmpeg.
"""
import os
import subprocess
from datetime import datetime
from typing import List, Optional
from services.media_tools import get_ffmpeg_command, get_ffprobe_command

# Paths
STORAGE_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "storage")
CLIPS_PATH = os.path.join(STORAGE_BASE, "clips")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")


def load_video_settings() -> dict:
    """Load video settings from config file."""
    import json
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r') as f:
                config = json.load(f)
                return config.get("video", config.get("video_settings", {}))
        except Exception:
            pass
    return {
        "aspect_ratio": "9:16",
        "quality_preset": "medium"
    }


def resolve_resolution(aspect_ratio: str, quality_preset: str) -> str:
    """Resolve a sensible output resolution for a selected aspect/quality pair."""
    if aspect_ratio == "9:16":
        return "720x1280" if quality_preset == "low" else "1080x1920"
    if aspect_ratio == "1:1":
        return "720x720" if quality_preset == "low" else "1080x1080"
    return "1280x720" if quality_preset == "low" else "1920x1080"


def generate_clip(
    video_path: str,
    output_path: str,
    start_time: float,
    end_time: float,
    aspect_ratio: str = "9:16",
    resolution: Optional[str] = None,
    quality_preset: Optional[str] = None,
) -> bool:
    """
    Generate a single clip using FFmpeg.

    Args:
        video_path: Source video file
        output_path: Output clip path
        start_time: Start time in seconds
        end_time: End time in seconds
        aspect_ratio: Target aspect ratio (9:16 for reels)
        resolution: Output resolution
        quality_preset: Encoding quality preset

    Returns:
        True if successful
    """
    duration = end_time - start_time

    # Load settings
    settings = load_video_settings()
    target_aspect = aspect_ratio or settings.get("aspect_ratio", "9:16")
    quality = quality_preset or settings.get("quality_preset", "medium")

    # Quality Map
    crf_map = {"low": "28", "medium": "23", "high": "18"}
    preset_map = {"low": "ultrafast", "medium": "medium", "high": "slow"}

    # Parse/Determine resolution
    if not resolution:
        resolution = resolve_resolution(target_aspect, quality)

    width, height = map(int, resolution.split('x'))

    # Filter selection (Module 4.2 - Smart Cropping)
    if target_aspect == "9:16":
        # Heuristic: Detect focus of interest.
        # In a typical podcast, the speaker is often centered but sometimes off-center.
        # We'll use a high-quality scaling method and a "Centered Focus" crop.
        # Future enhancement: Real-time face tracking via OpenCV/Mediapipe
        filter_complex = (
            f"scale=-1:{height*2}," # Upscale first for better crop precision
            f"smartblur," # Subtle polish
            f"crop={width}:{height}:(iw-{width})/2:0," # Center crop for now
            f"scale={width}:{height},setsar=1"
        )
    elif target_aspect == "1:1":
        filter_complex = f"scale='if(gt(iw,ih),-1,{width})':'if(gt(iw,ih),{height},-1)',crop={width}:{height},setsar=1"
    else:
        filter_complex = f"scale={width}:-1,crop={width}:{height},setsar=1"

    cmd = [
        get_ffmpeg_command(),
        "-y",
        "-ss", str(start_time),
        "-i", video_path,
        "-t", str(duration),
        "-vf", filter_complex,
        "-c:v", "libx264",
        "-preset", preset_map.get(quality, "medium"),
        "-crf", crf_map.get(quality, "23"),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-af", "loudnorm=I=-14:LRA=11:TP=-1.5", # High-quality production normalization
        "-movflags", "+faststart",
        output_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.returncode == 0
    except Exception as e:
        print(f"FFmpeg error: {e}")
        return False


def generate_nonlinear_clip(
    video_path: str,
    output_path: str,
    hook_segment: dict,
    context_segments: list,
    clip_structure: dict,
    aspect_ratio: str = "9:16",
    resolution: Optional[str] = None,
    quality_preset: Optional[str] = None,
) -> bool:
    """
    Generate a non-linear clip by assembling hook and context segments.

    Structure: Hook (opening) -> Context segments -> Optional return to hook

    Args:
        video_path: Source video file
        output_path: Output clip path
        hook_segment: dict with start_time, end_time
        context_segments: list of dicts with start_time, end_time
        clip_structure: dict with context_order, return_to_hook
        aspect_ratio: Target aspect ratio
        resolution: Output resolution
    """
    import tempfile
    import json

    settings = load_video_settings()
    quality = quality_preset or settings.get("quality_preset", "medium")
    if not resolution:
        resolution = resolve_resolution(aspect_ratio, quality)

    crf_map = {"low": "28", "medium": "23", "high": "18"}
    preset_map = {"low": "ultrafast", "medium": "medium", "high": "slow"}

    # Parse resolution
    width, height = map(int, resolution.split('x'))

    # Build segment list in playback order
    segments_order = []

    # 1. Opening hook
    hook_duration = clip_structure.get("opening_hook_duration",
                                        hook_segment.get("end_time", 0) - hook_segment.get("start_time", 0))
    segments_order.append({
        "start": hook_segment.get("start_time", 0),
        "duration": min(hook_duration, hook_segment.get("end_time", 0) - hook_segment.get("start_time", 0))
    })

    # 2. Context segments in specified order
    context_order = clip_structure.get("context_order", list(range(len(context_segments))))
    for idx in context_order:
        if idx < len(context_segments):
            ctx = context_segments[idx]
            segments_order.append({
                "start": ctx.get("start_time", 0),
                "duration": ctx.get("end_time", 0) - ctx.get("start_time", 0)
            })

    # 3. Optional return to hook
    if clip_structure.get("return_to_hook", False):
        segments_order.append({
            "start": hook_segment.get("start_time", 0),
            "duration": min(5, hook_segment.get("end_time", 0) - hook_segment.get("start_time", 0))  # Brief return
        })

    # Create temp files for each segment
    temp_dir = tempfile.mkdtemp()
    temp_files = []
    concat_list = os.path.join(temp_dir, "concat.txt")

    try:
        # Extract each segment as a temp file
        for i, seg in enumerate(segments_order):
            temp_file = os.path.join(temp_dir, f"seg_{i}.mp4")
            temp_files.append(temp_file)

            # FFmpeg filter for 9:16
            if aspect_ratio == "9:16":
                filter_complex = f"scale=-1:{height},crop={width}:{height},setsar=1"
            else:
                filter_complex = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"

            cmd = [
                get_ffmpeg_command(), "-y",
                "-ss", str(seg["start"]),
                "-i", video_path,
                "-t", str(seg["duration"]),
                "-vf", filter_complex,
                "-c:v", "libx264", "-preset", preset_map.get(quality, "medium"), "-crf", crf_map.get(quality, "23"),
                "-c:a", "aac", "-b:a", "128k",
                temp_file
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                print(f"Failed to extract segment {i}: {result.stderr}")
                return False

        # Create concat file
        with open(concat_list, 'w') as f:
            for temp_file in temp_files:
                f.write(f"file '{temp_file}'\n")

        # Concatenate all segments
        concat_cmd = [
            get_ffmpeg_command(), "-y",
            "-f", "concat", "-safe", "0",
            "-i", concat_list,
            "-c", "copy",
            "-movflags", "+faststart",
            output_path
        ]

        result = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120)
        return result.returncode == 0

    except Exception as e:
        print(f"Non-linear clip error: {e}")
        return False
    finally:
        # Cleanup temp files
        import shutil
        try:
            shutil.rmtree(temp_dir)
        except:
            pass


def generate_thumbnail(video_path: str, output_path: str, time_offset: float = 0) -> bool:
    """Generate a thumbnail from a video."""
    cmd = [
        get_ffmpeg_command(),
        "-y",
        "-ss", str(time_offset),
        "-i", video_path,
        "-vframes", "1",
        "-q:v", "2",
        output_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception:
        return False


def get_video_info(video_path: str) -> dict:
    """Get video metadata using ffprobe."""
    cmd = [
        get_ffprobe_command(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "json",
        video_path
    ]

    try:
        import json
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            stream = data.get("streams", [{}])[0]
            format_info = data.get("format", {})
            return {
                "width": stream.get("width", 0),
                "height": stream.get("height", 0),
                "duration": float(format_info.get("duration", 0))
            }
    except Exception:
        pass
    return {}


def generate_clip_batch(clip_ids: List[int]):
    """
    Background task to generate multiple clips.
    """
    from database import SessionLocal, Clip, Segment, Episode

    db = SessionLocal()

    try:
        for clip_id in clip_ids:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip:
                continue

            segment = db.query(Segment).filter(Segment.id == clip.segment_id).first()
            if not segment:
                clip.status = "error"
                db.commit()
                continue

            episode = db.query(Episode).filter(Episode.id == clip.episode_id).first()
            if not episode or not episode.video_file:
                clip.status = "error"
                db.commit()
                continue

            # Get timing (use adjusted if modified)
            start_time = segment.start_time_adjusted or segment.start_time
            end_time = segment.end_time_adjusted or segment.end_time

            # Create output directory
            episode_clips_dir = os.path.join(CLIPS_PATH, str(episode.id))
            os.makedirs(episode_clips_dir, exist_ok=True)

            # Output paths
            clip_filename = f"clip_{clip.id}.mp4"
            thumb_filename = f"clip_{clip.id}_thumb.jpg"
            clip_path = os.path.join(episode_clips_dir, clip_filename)
            thumb_path = os.path.join(episode_clips_dir, thumb_filename)

            print(f"🎬 Generating clip {clip.id}: {start_time:.1f}s - {end_time:.1f}s")

            # Check if segment has non-linear structure in ai_reasoning
            clip_structure_data = None
            try:
                import json
                ai_data = json.loads(segment.ai_reasoning) if segment.ai_reasoning else {}
                if isinstance(ai_data, dict) and "hook_segment" in ai_data:
                    clip_structure_data = ai_data
            except (json.JSONDecodeError, TypeError):
                pass

            # Generate clip using appropriate method
            aspect_ratio = episode.aspect_ratio or load_video_settings().get("aspect_ratio", "9:16")
            quality_preset = episode.quality_preset or load_video_settings().get("quality_preset", "medium")

            if clip_structure_data:
                # Use non-linear assembly
                print(f"🔀 Using non-linear timeline assembly for clip {clip.id}")
                success = generate_nonlinear_clip(
                    video_path=episode.video_file,
                    output_path=clip_path,
                    hook_segment=clip_structure_data.get("hook_segment", {}),
                    context_segments=clip_structure_data.get("context_segments", []),
                    clip_structure=clip_structure_data.get("clip_structure", {}),
                    aspect_ratio=aspect_ratio,
                    quality_preset=quality_preset,
                )
            else:
                # Use standard linear clip
                success = generate_clip(
                    video_path=episode.video_file,
                    output_path=clip_path,
                    start_time=start_time,
                    end_time=end_time,
                    aspect_ratio=aspect_ratio,
                    quality_preset=quality_preset,
                )

            if success:
                # Generate thumbnail
                generate_thumbnail(clip_path, thumb_path, time_offset=1)

                # Update clip record
                clip.file_path = clip_path
                clip.thumbnail_path = thumb_path
                clip.file_size = os.path.getsize(clip_path) if os.path.exists(clip_path) else 0
                clip.duration = end_time - start_time
                clip.status = "ready"
                clip.generated_at = datetime.utcnow()

                print(f"✅ Clip {clip.id} generated successfully")
            else:
                clip.status = "error"
                print(f"❌ Clip {clip.id} generation failed")

            db.commit()

        print(f"✨ Batch complete: {len(clip_ids)} clips processed")

    except Exception as e:
        print(f"❌ Batch error: {e}")
    finally:
        db.close()


def add_captions_to_clip(
    clip_path: str,
    output_path: str,
    caption_text: str,
    style: str = "bold"
) -> bool:
    """
    Add burned-in captions to a clip.

    Args:
        clip_path: Input clip
        output_path: Output with captions
        caption_text: Text to overlay
        style: Caption style (minimal, bold, animated)
    """
    # Escape special characters for FFmpeg
    caption_text = caption_text.replace("'", "\\'").replace(":", "\\:")

    # Style configurations
    styles = {
        "minimal": "fontsize=24:fontcolor=white:borderw=1:bordercolor=black",
        "bold": "fontsize=32:fontcolor=white:borderw=3:bordercolor=black:font=Arial Bold",
        "animated": "fontsize=28:fontcolor=yellow:borderw=2:bordercolor=black"
    }

    style_config = styles.get(style, styles["bold"])

    cmd = [
        get_ffmpeg_command(),
        "-y",
        "-i", clip_path,
        "-vf", f"drawtext=text='{caption_text}':{style_config}:x=(w-text_w)/2:y=h-100",
        "-c:a", "copy",
        output_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return result.returncode == 0
    except Exception:
        return False
