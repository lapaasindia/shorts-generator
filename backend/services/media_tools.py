"""
Helpers for resolving local media command binaries.
"""
import os
import shutil
import sys


def get_ffmpeg_command() -> str:
    """Return an ffmpeg executable path, preferring explicit env and system PATH."""
    env_path = os.environ.get("FFMPEG_BINARY")
    if env_path:
        return env_path

    system_path = shutil.which("ffmpeg")
    if system_path:
        return system_path

    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def get_ffprobe_command() -> str:
    """Return an ffprobe executable path when available."""
    env_path = os.environ.get("FFPROBE_BINARY")
    if env_path:
        return env_path

    return shutil.which("ffprobe") or "ffprobe"


def get_yt_dlp_command() -> str:
    """Return a yt-dlp executable path, including the active virtualenv bin dir."""
    env_path = os.environ.get("YT_DLP_BINARY")
    if env_path:
        return env_path

    system_path = shutil.which("yt-dlp")
    if system_path:
        return system_path

    venv_path = os.path.join(sys.prefix, "bin", "yt-dlp")
    if os.path.exists(venv_path):
        return venv_path

    return "yt-dlp"
