"""
Scene Detector - Identify hard cuts and scene changes.

Ported verbatim from the ReelMaker prototype except the import source for
get_ffmpeg_command (services.media_tools -> local .media_tools).
"""
import subprocess
import re
import os
from .media_tools import get_ffmpeg_command


def detect_scenes(video_path: str, threshold: float = 0.3) -> list:
    """
    Detect scene changes (cuts) in a video using FFmpeg.

    Args:
        video_path: Path to the video file
        threshold: Sensitivity (0.0 to 1.0)

    Returns:
        List of timestamps where cuts occur
    """
    if not os.path.exists(video_path):
        return []

    # FFmpeg scene change detection filter
    cmd = [
        get_ffmpeg_command(),
        "-i", video_path,
        "-filter:v", f"scdet=threshold={threshold}",
        "-f", "null",
        "-"
    ]

    try:
        # We need to capture stderr as FFmpeg outputs logs there
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        output = result.stderr

        # Look for patterns like: [scdet @ 0x...] lavfi.scdet.pts_time: 12.345
        scene_times = []
        matches = re.findall(r"lavfi.scdet.pts_time:\s+([\d.]+)", output)

        for m in matches:
            scene_times.append(float(m))

        return sorted(list(set(scene_times)))

    except Exception as e:
        print(f"Scene detection error: {e}")
        return []


def snap_to_scene(timestamp: float, scenes: list, max_delta: float = 2.0) -> float:
    """
    Snap a timestamp to the nearest scene boundary if within max_delta.
    """
    if not scenes:
        return timestamp

    closest = min(scenes, key=lambda x: abs(x - timestamp))

    if abs(closest - timestamp) <= max_delta:
        return closest

    return timestamp
