"""
Whisper Transcription Service - Generate subtitles from video audio using OpenAI Whisper API.
"""
import os
import json
import subprocess
from pathlib import Path
from typing import Optional, List, Dict
from dataclasses import dataclass
from services.media_tools import get_ffmpeg_command, get_ffprobe_command

# Config path
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config", "settings.json")
STORAGE_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "storage")


# Supported languages for Whisper
SUPPORTED_LANGUAGES = {
    "auto": "Auto Detect",
    "hi": "Hindi",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "pl": "Polish",
    "ru": "Russian",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
    "ar": "Arabic",
    "tr": "Turkish",
    "vi": "Vietnamese",
    "th": "Thai",
    "id": "Indonesian",
    "ms": "Malay",
    "ta": "Tamil",
    "te": "Telugu",
    "bn": "Bengali",
    "mr": "Marathi",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "ur": "Urdu",
}


@dataclass
class TranscriptSegment:
    """A single transcribed segment with timing."""
    id: int
    start_time: float
    end_time: float
    text: str


def get_openai_api_key() -> Optional[str]:
    """Get OpenAI API key from the environment or local settings."""
    env_key = os.environ.get("OPENAI_API_KEY")
    if env_key:
        return env_key

    try:
        with open(CONFIG_PATH, 'r') as f:
            config = json.load(f)
        api_key = config.get("ai_provider", {}).get("openai_api", {}).get("api_key")
        return api_key or None
    except Exception:
        return None


def extract_audio_from_video(video_path: str, output_path: str) -> bool:
    """
    Extract audio from video for transcription.
    Converts to MP3 format which is efficient for Whisper.
    """
    cmd = [
        get_ffmpeg_command(), "-y",
        "-i", video_path,
        "-vn",  # No video
        "-acodec", "libmp3lame",
        "-ar", "16000",  # 16kHz sample rate (optimal for Whisper)
        "-ac", "1",  # Mono
        "-b:a", "64k",  # Lower bitrate to reduce file size
        output_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.returncode == 0
    except Exception as e:
        print(f"Audio extraction error: {e}")
        return False


def split_audio_for_whisper(audio_path: str, output_dir: str, chunk_duration: int = 600) -> List[str]:
    """
    Split audio into chunks for Whisper API (25MB limit).
    Returns list of chunk file paths with their start times.
    """
    # Get audio duration
    duration_cmd = [
        get_ffprobe_command(), "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json", audio_path
    ]

    try:
        result = subprocess.run(duration_cmd, capture_output=True, text=True)
        duration_info = json.loads(result.stdout)
        total_duration = float(duration_info.get("format", {}).get("duration", 0))
    except Exception:
        total_duration = 3600  # Default to 1 hour

    chunks = []
    start_time = 0
    chunk_index = 0

    while start_time < total_duration:
        chunk_path = os.path.join(output_dir, f"chunk_{chunk_index}.mp3")

        # Extract chunk
        cmd = [
            get_ffmpeg_command(), "-y",
            "-ss", str(start_time),
            "-i", audio_path,
            "-t", str(chunk_duration),
            "-acodec", "libmp3lame",
            "-ar", "16000",
            "-ac", "1",
            "-b:a", "64k",
            chunk_path
        ]

        subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if os.path.exists(chunk_path) and os.path.getsize(chunk_path) > 0:
            chunks.append({
                "path": chunk_path,
                "start_offset": start_time
            })

        start_time += chunk_duration
        chunk_index += 1

    return chunks


def transcribe_with_whisper(
    audio_path: str,
    language: str = "auto",
    api_key: Optional[str] = None
) -> Dict:
    """
    Transcribe audio using OpenAI Whisper API.

    Args:
        audio_path: Path to audio file
        language: ISO language code or "auto" for auto-detect
        api_key: OpenAI API key (uses config if not provided)

    Returns:
        Dict with segments, full text, and detected language
    """
    import requests

    if not api_key:
        api_key = get_openai_api_key()

    if not api_key:
        return {"error": "OpenAI API key not configured"}

    url = "https://api.openai.com/v1/audio/transcriptions"

    headers = {
        "Authorization": f"Bearer {api_key}"
    }

    # Prepare request data
    data = {
        "model": "whisper-1",
        "response_format": "verbose_json",
        "timestamp_granularities[]": "segment"
    }

    # Add language if not auto-detect
    if language and language != "auto":
        data["language"] = language

    try:
        with open(audio_path, "rb") as audio_file:
            files = {"file": audio_file}
            response = requests.post(url, headers=headers, data=data, files=files, timeout=300)

        if response.status_code == 200:
            result = response.json()
            return {
                "text": result.get("text", ""),
                "language": result.get("language", "unknown"),
                "segments": result.get("segments", []),
                "duration": result.get("duration", 0)
            }
        else:
            return {"error": f"Whisper API error: {response.status_code} - {response.text}"}

    except Exception as e:
        return {"error": f"Whisper transcription failed: {str(e)}"}


def transcribe_video(
    video_path: str,
    language: str = "auto",
    output_srt_path: Optional[str] = None
) -> Dict:
    """
    Full transcription pipeline for a video file.

    Args:
        video_path: Path to video file
        language: Language code or "auto"
        output_srt_path: Optional path to save SRT subtitle file

    Returns:
        Dict with transcription results
    """
    import tempfile
    import shutil

    temp_dir = tempfile.mkdtemp()
    audio_path = os.path.join(temp_dir, "audio.mp3")

    try:
        print(f"🎙️ Extracting audio from video...")

        # Extract audio
        if not extract_audio_from_video(video_path, audio_path):
            return {"error": "Failed to extract audio from video"}

        audio_size = os.path.getsize(audio_path)
        print(f"📁 Audio extracted: {audio_size / 1024 / 1024:.1f} MB")

        # Check if we need to split (Whisper limit is 25MB)
        if audio_size > 24 * 1024 * 1024:
            print(f"🔀 Audio too large, splitting into chunks...")
            chunks = split_audio_for_whisper(audio_path, temp_dir)

            all_segments = []
            full_text = []
            detected_language = None

            for i, chunk in enumerate(chunks):
                print(f"🔄 Transcribing chunk {i+1}/{len(chunks)}...")
                result = transcribe_with_whisper(chunk["path"], language)

                if "error" in result:
                    return result

                # Adjust timestamps by offset
                offset = chunk["start_offset"]
                for seg in result.get("segments", []):
                    seg["start"] += offset
                    seg["end"] += offset
                    all_segments.append(seg)

                full_text.append(result.get("text", ""))
                if not detected_language:
                    detected_language = result.get("language")

            transcription = {
                "text": " ".join(full_text),
                "language": detected_language,
                "segments": all_segments,
                "duration": all_segments[-1]["end"] if all_segments else 0
            }
        else:
            print(f"🔄 Transcribing audio with Whisper...")
            transcription = transcribe_with_whisper(audio_path, language)

        if "error" in transcription:
            return transcription

        # Generate SRT if requested
        if output_srt_path:
            print(f"📝 Generating SRT subtitle file...")
            generate_srt_from_segments(transcription["segments"], output_srt_path)

        print(f"✅ Transcription complete: {len(transcription.get('segments', []))} segments")
        return transcription

    finally:
        # Cleanup
        try:
            shutil.rmtree(temp_dir)
        except:
            pass


def generate_srt_from_segments(segments: List[Dict], output_path: str) -> bool:
    """Generate SRT subtitle file from Whisper segments."""
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, seg in enumerate(segments, 1):
                start = format_srt_time(seg.get("start", 0))
                end = format_srt_time(seg.get("end", 0))
                text = seg.get("text", "").strip()

                f.write(f"{i}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")

        return True
    except Exception as e:
        print(f"SRT generation error: {e}")
        return False


def format_srt_time(seconds: float) -> str:
    """Convert seconds to SRT time format (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def get_supported_languages() -> Dict[str, str]:
    """Return dict of supported language codes and names."""
    return SUPPORTED_LANGUAGES
