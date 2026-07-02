"""
Clip batch generation for the podcast workflow.

Captions/thumbnail/video-info helpers are ported near-verbatim from the
ReelMaker prototype's clip_generator.py. The actual crop is NOT ported --
every clip (linear or hook+context) is rendered through
shorts_generator/local/clipper.py's face-tracking crop_clip_local() instead
of ReelMaker's static center-crop filter, and non-linear hook+context
assembly goes through editorial.build_edit_parts_from_structure() instead of
a second concat-demuxer implementation.
"""
import json
import os
import subprocess
from datetime import datetime
from typing import List, Optional

from ..editorial import build_edit_parts_from_structure
from ..local.clipper import crop_clip_local
from .media_tools import get_ffmpeg_command, get_ffprobe_command
from .models import DATA_DIR, Clip, Episode, Segment, get_db_session


def add_captions_to_clip(
    clip_path: str,
    output_path: str,
    caption_text: str,
    style: str = "bold",
) -> bool:
    """Burn in a caption line. Distinct from the per-template caption system in
    shorts_generator/local/templates.py -- this is a standalone, reusable overlay
    used by the manual/ad-hoc clip review flow."""
    caption_text = caption_text.replace("'", "\\'").replace(":", "\\:")

    styles = {
        "minimal": "fontsize=24:fontcolor=white:borderw=1:bordercolor=black",
        "bold": "fontsize=32:fontcolor=white:borderw=3:bordercolor=black:font=Arial Bold",
        "animated": "fontsize=28:fontcolor=yellow:borderw=2:bordercolor=black",
    }
    style_config = styles.get(style, styles["bold"])

    cmd = [
        get_ffmpeg_command(),
        "-y",
        "-i", clip_path,
        "-vf", f"drawtext=text='{caption_text}':{style_config}:x=(w-text_w)/2:y=h-100",
        "-c:a", "copy",
        output_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return result.returncode == 0
    except Exception:
        return False


def generate_thumbnail(video_path: str, output_path: str, time_offset: float = 0) -> bool:
    """Grab a single frame as a thumbnail."""
    cmd = [
        get_ffmpeg_command(),
        "-y",
        "-ss", str(time_offset),
        "-i", video_path,
        "-vframes", "1",
        "-q:v", "2",
        output_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception:
        return False


def get_video_info(video_path: str) -> dict:
    """ffprobe wrapper returning width/height/duration."""
    cmd = [
        get_ffprobe_command(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "json",
        video_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            stream = data.get("streams", [{}])[0]
            format_info = data.get("format", {})
            return {
                "width": stream.get("width", 0),
                "height": stream.get("height", 0),
                "duration": float(format_info.get("duration", 0)),
            }
    except Exception:
        pass
    return {}


def _edit_parts_for_segment(segment: Segment) -> Optional[List[dict]]:
    """Translate a segment's AI-provided hook/context structure (if any) into
    edit_parts via editorial.build_edit_parts_from_structure(). Returns None for
    plain linear segments so the caller falls back to a straight start/end cut."""
    if not segment.ai_reasoning:
        return None
    try:
        ai_data = json.loads(segment.ai_reasoning)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(ai_data, dict) or "hook_segment" not in ai_data:
        return None

    clip_structure = ai_data.get("clip_structure") or {}
    context_segments = ai_data.get("context_segments") or []
    context_order = clip_structure.get("context_order", list(range(len(context_segments))))
    return build_edit_parts_from_structure(
        hook_segment=ai_data["hook_segment"],
        context_segments=context_segments,
        context_order=context_order,
        return_to_hook=bool(clip_structure.get("return_to_hook", False)),
    )


def _clips_storage_dir() -> str:
    path = os.path.join(str(DATA_DIR), "podcast_clips")
    os.makedirs(path, exist_ok=True)
    return path


def generate_clip_batch(clip_ids: List[int]) -> None:
    """Background job entry point: render every Clip in clip_ids from its
    Segment's timing, always through the face-tracking crop pipeline."""
    db = get_db_session()
    try:
        for clip_id in clip_ids:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip:
                continue

            segment = db.query(Segment).filter(Segment.id == clip.segment_id).first()
            if not segment:
                clip.status = "error"
                clip.error_message = "segment not found"
                db.commit()
                continue

            episode = db.query(Episode).filter(Episode.id == clip.episode_id).first()
            if not episode or not episode.video_file:
                clip.status = "error"
                clip.error_message = "episode has no video file"
                db.commit()
                continue

            start_time = segment.start_time_adjusted or segment.start_time
            end_time = segment.end_time_adjusted or segment.end_time

            episode_clips_dir = os.path.join(_clips_storage_dir(), str(episode.id))
            os.makedirs(episode_clips_dir, exist_ok=True)
            clip_path = os.path.join(episode_clips_dir, f"clip_{clip.id}.mp4")
            thumb_path = os.path.join(episode_clips_dir, f"clip_{clip.id}_thumb.jpg")

            try:
                edit_parts = _edit_parts_for_segment(segment)
                crop_clip_local(
                    episode.video_file,
                    start_time,
                    end_time,
                    episode.aspect_ratio or "9:16",
                    clip_path,
                    edit_parts=edit_parts,
                )
                generate_thumbnail(clip_path, thumb_path, time_offset=1)

                clip.file_path = clip_path
                clip.thumbnail_path = thumb_path
                clip.file_size = os.path.getsize(clip_path) if os.path.exists(clip_path) else 0
                clip.duration = end_time - start_time
                clip.status = "ready"
                clip.generated_at = datetime.utcnow()
            except Exception as exc:
                clip.status = "error"
                clip.error_message = str(exc)[:500]

            db.commit()
    finally:
        db.close()
