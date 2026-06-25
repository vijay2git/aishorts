from pydantic import BaseModel
from datetime import datetime
from typing import Dict, List, Optional

class AnalysisManifest(BaseModel):
    """Metadata file stored in each analysis version directory.

    It records the configuration and progress for reproducibility.
    """

    version: str = "v1"
    created_at: datetime = datetime.utcnow()
    ffmpeg_version: str = ""
    whisper_model: str = ""
    compute_type: str = ""
    application_version: str = ""
    git_commit: str = ""
    preprocessing_settings: dict = {}
    completed_stages: List[str] = []
    transcript_sha256: Optional[str] = None
    waveform_sha256: Optional[str] = None
    timings: Optional[Dict[str, int]] = None
