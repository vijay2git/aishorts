from pydantic import BaseModel, Field
from typing import Literal, Optional


class ExportRequest(BaseModel):
    preset: Literal["TikTok", "YouTube", "Instagram", "Custom"] = "TikTok"
    bitrate_kbps: int = 8000
    fps: int = 30
    width: int = 1080
    height: int = 1920


class ExportOverlay(BaseModel):
    type: str
    params: dict = Field(default_factory=dict)


class ExportAudioGain(BaseModel):
    source: str
    gain: float = 1.0


class ExportSegment(BaseModel):
    id: str
    source_file: str
    trim_start: float = 0.0
    trim_end: float = 0.0
    crop: dict = Field(default_factory=dict)
    overlays: list[ExportOverlay] = []
    audio_gains: list[ExportAudioGain] = []
    transition: Optional[dict] = None


class ExportPlan(BaseModel):
    export_id: str
    project_id: str
    preset: str = "TikTok"
    output_width: int = 1080
    output_height: int = 1920
    fps: int = 30
    bitrate_kbps: int = 8000
    segments: list[ExportSegment] = []
    concat: bool = True


class ExportStatus(BaseModel):
    export_id: str
    project_id: str
    status: Literal["queued", "planning", "rendering", "completed", "failed", "cancelled"] = "queued"
    progress: float = 0.0
    message: str = ""
    output_filename: str = ""
    error: str = ""