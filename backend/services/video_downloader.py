"""
Video Downloader Service - Download YouTube videos using yt-dlp.
"""
import os
import subprocess
from datetime import datetime
from services.media_tools import get_ffmpeg_command, get_ffprobe_command, get_yt_dlp_command

# Paths
STORAGE_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "storage")
DOWNLOADS_PATH = os.path.join(STORAGE_BASE, "downloads")


def download_youtube_video(episode_id: int, url: str) -> dict:
    """
    Download a YouTube video using yt-dlp.

    Args:
        episode_id: Episode ID to associate with the download
        url: YouTube video URL

    Returns:
        dict with video_path and metadata
    """
    from database import SessionLocal, Episode

    db = SessionLocal()

    try:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return {"error": "Episode not found"}

        # Create episode directory
        episode_dir = os.path.join(DOWNLOADS_PATH, str(episode_id))
        os.makedirs(episode_dir, exist_ok=True)

        output_template = os.path.join(episode_dir, "video.%(ext)s")

        # yt-dlp command with improved format selection
        # Using 'bv+ba' format avoids issues with SABR streaming
        cmd = [
            get_yt_dlp_command(),
            "-f", "bv*+ba/b",  # Best video+audio, fallback to best combined
            "--merge-output-format", "mp4",  # Ensure mp4 output
            "-o", output_template,
            "--write-info-json",
            "--no-playlist",
            "--no-warnings",
            url
        ]

        print(f"📥 Downloading: {url}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            episode.status = "error"
            episode.error_message = result.stderr
            db.commit()
            return {"error": result.stderr}

        # Find the downloaded file
        video_file = None
        for f in os.listdir(episode_dir):
            if f.startswith("video.") and f.endswith((".mp4", ".mkv", ".webm")):
                video_file = os.path.join(episode_dir, f)
                break

        if not video_file:
            episode.status = "error"
            episode.error_message = "Download completed but video file not found"
            db.commit()
            return {"error": "Video file not found after download"}

        # Get video duration using ffprobe
        duration = get_video_duration(video_file)

        # Update episode
        episode.video_file = video_file
        episode.duration = duration
        episode.status = "ready"
        db.commit()

        print(f"✅ Downloaded: {video_file} ({duration}s)")

        return {
            "video_path": video_file,
            "duration": duration
        }

    except Exception as e:
        episode.status = "error"
        episode.error_message = str(e)
        db.commit()
        return {"error": str(e)}
    finally:
        db.close()


def get_video_duration(video_path: str) -> int:
    """Get video duration in seconds using ffprobe."""
    try:
        cmd = [
            get_ffprobe_command(),
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            return int(float(result.stdout.strip()))
    except Exception:
        pass
    return 0


def extract_audio(video_path: str) -> str:
    """Extract audio from video for speech analysis."""
    audio_path = video_path.rsplit(".", 1)[0] + ".wav"

    cmd = [
        get_ffmpeg_command(),
        "-i", video_path,
        "-vn",  # No video
        "-acodec", "pcm_s16le",
        "-ar", "16000",  # 16kHz for speech
        "-ac", "1",  # Mono
        "-y",  # Overwrite
        audio_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        return audio_path
    return None
