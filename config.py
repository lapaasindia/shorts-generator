import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _settings_file() -> Path:
    configured = os.getenv("APP_SETTINGS_FILE", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path(os.getenv("DATA_DIR", BASE_DIR)).expanduser() / "app_settings.json"


def _load_app_settings() -> dict:
    try:
        return json.loads(_settings_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


_APP_SETTINGS = _load_app_settings()


def _setting(name: str, default: str = "") -> str:
    saved = str(_APP_SETTINGS.get(name, "") or "").strip()
    if saved:
        return saved
    return os.getenv(name, default).strip()


def reload_app_settings() -> None:
    """Refresh dynamic settings saved from the web status page."""
    global _APP_SETTINGS
    global MUAPI_API_KEY, TRANSCRIBER_PROVIDER, OPENAI_API_KEY, GEMINI_API_KEY
    global LLM_PROVIDER, SARVAM_API_KEY, WEB_PIPELINE_MODE, PODCAST_AI_PROVIDER
    global META_APP_ID, META_APP_SECRET, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
    global PUBLIC_BASE_URL, META_GRAPH_VERSION

    _APP_SETTINGS = _load_app_settings()
    MUAPI_API_KEY = _setting("MUAPI_API_KEY")
    TRANSCRIBER_PROVIDER = _setting("TRANSCRIBER_PROVIDER", "whisper").lower()
    OPENAI_API_KEY = _setting("OPENAI_API_KEY")
    GEMINI_API_KEY = _setting("GEMINI_API_KEY")
    LLM_PROVIDER = _setting("LLM_PROVIDER", "openai").lower()
    SARVAM_API_KEY = _setting("SARVAM_API_KEY")
    WEB_PIPELINE_MODE = _setting("WEB_PIPELINE_MODE", "local").lower()
    PODCAST_AI_PROVIDER = _setting("PODCAST_AI_PROVIDER", "openai").lower()
    META_APP_ID = _setting("META_APP_ID")
    META_APP_SECRET = _setting("META_APP_SECRET")
    GOOGLE_CLIENT_ID = _setting("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = _setting("GOOGLE_CLIENT_SECRET")
    PUBLIC_BASE_URL = _setting("PUBLIC_BASE_URL")
    META_GRAPH_VERSION = _setting("META_GRAPH_VERSION", "v21.0")
    for name in (
        "META_APP_ID", "META_APP_SECRET", "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET", "PUBLIC_BASE_URL", "META_GRAPH_VERSION",
    ):
        value = globals()[name]
        if value:
            os.environ[name] = value


MUAPI_BASE_URL = os.getenv("MUAPI_BASE_URL", "https://api.muapi.ai/api/v1").rstrip("/")

POLL_INTERVAL_SECONDS = float(os.getenv("MUAPI_POLL_INTERVAL", "5"))
POLL_TIMEOUT_SECONDS = float(os.getenv("MUAPI_POLL_TIMEOUT", "600"))

# Local-mode (--mode local) settings — only consulted when running offline.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
SARVAM_BASE_URL = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")
SARVAM_STT_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v3")
SARVAM_STT_MODE = os.getenv("SARVAM_STT_MODE", "transcribe")
SARVAM_LANGUAGE_CODE = os.getenv("SARVAM_LANGUAGE_CODE", "unknown")
SARVAM_CHUNK_SECONDS = float(os.getenv("SARVAM_CHUNK_SECONDS", "25"))
LOCAL_WHISPER_MODEL = os.getenv("LOCAL_WHISPER_MODEL", "base")
LOCAL_WHISPER_DEVICE = os.getenv("LOCAL_WHISPER_DEVICE", "auto")  # auto / cpu / cuda
LOCAL_OUTPUT_DIR = os.getenv("LOCAL_OUTPUT_DIR", "output")

# Web app jobs default to local rendering so templates/upscaling keep working.
# Set WEB_PIPELINE_MODE=api to route YouTube links through MuAPI instead of
# yt-dlp when hosted IPs hit YouTube bot checks.
reload_app_settings()

# VAD (Voice Activity Detection) settings for faster-whisper
# Default threshold is 0.5; lower = more sensitive, higher = less sensitive
# Default min_speech_duration_ms is 250ms; increase to avoid tiny false positives
# Default min_silence_duration_ms is 2000ms; increase to avoid splitting mid-sentence
# DISABLED by default because VAD is too aggressive on mixed speech/music content
LOCAL_WHISPER_VAD_FILTER = os.getenv("LOCAL_WHISPER_VAD_FILTER", "false").strip().lower() == "true"
_vad_params_env = os.getenv("LOCAL_WHISPER_VAD_PARAMETERS", "")
if _vad_params_env:
    import json
    LOCAL_WHISPER_VAD_PARAMETERS = json.loads(_vad_params_env)
else:
    # Match faster-whisper defaults when VAD is enabled
    LOCAL_WHISPER_VAD_PARAMETERS = {
        "threshold": 0.5,
        "min_speech_duration_ms": 250,
        "max_speech_duration_s": float("inf"),
        "min_silence_duration_ms": 2000,
        "speech_pad_ms": 400,
    }


def require_api_key() -> str:
    if not MUAPI_API_KEY:
        raise RuntimeError(
            "MUAPI_API_KEY is not set. Add it to your .env file or export it as an env var."
        )
    return MUAPI_API_KEY


def require_openai_key() -> str:
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Local mode needs an OpenAI key for highlight ranking. "
            "Add it to your .env or export it, or switch back to --mode api."
        )
    return OPENAI_API_KEY


def require_gemini_key() -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Local mode needs a Gemini key when LLM_PROVIDER=gemini. "
            "Add it to your .env or export it, or switch LLM_PROVIDER back to openai."
        )
    return GEMINI_API_KEY


def require_sarvam_key() -> str:
    if not SARVAM_API_KEY:
        raise RuntimeError(
            "SARVAM_API_KEY is not set. Add it to your .env file or export it as an env var."
        )
    return SARVAM_API_KEY


# Podcast -> reel batch workflow settings (episodes/segments/clips review, see
# shorts_generator/podcast/). PODCAST_AI_PROVIDER is hot-reloadable from the
# web Status page like LLM_PROVIDER; the CLI command/model vars are env-only,
# matching how YTDLP_PLAYER_CLIENTS etc. are handled.
PODCAST_GEMINI_CLI_COMMAND = os.getenv("PODCAST_GEMINI_CLI_COMMAND", "gemini")
PODCAST_GEMINI_CLI_MODEL = os.getenv("PODCAST_GEMINI_CLI_MODEL", "gemini-1.5-pro")
PODCAST_CODEX_CLI_COMMAND = os.getenv("PODCAST_CODEX_CLI_COMMAND", "codex")
PODCAST_CODEX_CLI_MODEL = os.getenv("PODCAST_CODEX_CLI_MODEL", "gpt-4o")
PODCAST_DEFAULT_TARGET_REEL_COUNT = int(os.getenv("PODCAST_DEFAULT_TARGET_REEL_COUNT", "100"))
PODCAST_PREFERENCE_LEARNING_ENABLED = (
    os.getenv("PODCAST_PREFERENCE_LEARNING_ENABLED", "true").strip().lower() == "true"
)
