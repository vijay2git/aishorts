import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Base paths
    # Resolve E:\dev\aishorts dynamically from this file's position E:\dev\aishorts\backend\app\config\settings.py
    ROOT_DIR: Path = Path(__file__).resolve().parent.parent.parent.parent
    
    PROJECTS_DIR: Path = ROOT_DIR / "projects"
    EXPORTS_DIR: Path = ROOT_DIR / "exports"
    TEMP_DIR: Path = ROOT_DIR / "temp"
    LOGS_DIR: Path = ROOT_DIR / "logs"

    # API Keys
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-2.0-flash")

    # Pipeline settings
    SCENE_THRESHOLD: float = 0.3
    SILENCE_THRESHOLD: float = 0.02
    SILENCE_MIN_DURATION: float = 0.5
    FACE_SAMPLE_INTERVAL: float = 5.0
    WAVEFORM_PEAKS: int = 1000

    # API settings
    MAX_UPLOAD_SIZE_MB: int = 500
    
    # System dependencies
    FFMPEG_BINARY: str = os.getenv("FFMPEG_BINARY", "ffmpeg")
    FFPROBE_BINARY: str = os.getenv("FFPROBE_BINARY", "ffprobe")

    # Whisper transcription
    WHISPER_MODEL: str = os.getenv("WHISPER_MODEL", "base")
    WHISPER_DEVICE: str = os.getenv("WHISPER_DEVICE", "cpu")
    WHISPER_COMPUTE_TYPE: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

    # Waveform generation
    WAVEFORM_PEAKS_PER_SECOND: int = 20

    class Config:
        env_file = ".env"
        extra = "allow"

settings = Settings()

# Ensure directories exist
for directory in [settings.PROJECTS_DIR, settings.EXPORTS_DIR, settings.TEMP_DIR, settings.LOGS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)
