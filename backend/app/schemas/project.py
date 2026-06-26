from pydantic import BaseModel, Field
from typing import Optional
from app.schemas.analysis import (
    TranscriptSegment, CaptionWord, SceneBoundary,
    SilenceRegion, FaceDetection, HookSuggestion,
    ChapterSuggestion, TitleSuggestion, KeywordSuggestion,
    DescriptionSuggestion,
)
from app.schemas.timeline import Timeline


class WaveformData(BaseModel):
    peaks: list[float] = []
    sample_rate: int = 16000
    duration: float = 0.0
    peaks_per_second: int = 20


class Thumbnail(BaseModel):
    time: float
    file: str


class VideoMetadata(BaseModel):
    filename: str = ""
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    bitrate: int = 0
    has_audio: bool = True
    use_proxy: bool = False
    proxy_filename: str = ""
    video_codec: str = ""
    audio_codec: str = ""
    rotation: int = 0
    file_size: int = 0
    thumbnails: list[Thumbnail] = []
    audio_path: str = ""


class PipelineInfo(BaseModel):
    current_stage: str = ""
    status: str = ""
    error: str = ""
    clips: list[dict] = []
    completed: list[str] = []

class AnalysisResults(BaseModel):
    # Active version folder for analysis artifacts
    active_version: str = ""
    # References to large external files — include version subfolder in path
    transcript_file: str = ""
    waveform_file: str = ""
    # Future analysis results (populated by later milestones)
    scenes: list[SceneBoundary] = []
    silence: list[SilenceRegion] = []
    faces: list[FaceDetection] = []
    hooks: list[HookSuggestion] = []
    chapters: list[ChapterSuggestion] = []
    titles: list[TitleSuggestion] = []
    keywords: list[KeywordSuggestion] = []
    descriptions: list[DescriptionSuggestion] = []


class ExportConfig(BaseModel):
    preset: str = "TikTok"
    bitrate_kbps: int = 8000
    fps: int = 30


class ProjectSchema(BaseModel):
    id: str = ""
    name: str = ""
    created_at: str = ""
    updated_at: str = ""
    video: VideoMetadata = Field(default_factory=VideoMetadata)
    analysis: AnalysisResults = Field(default_factory=AnalysisResults)
    timeline: Timeline = Field(default_factory=Timeline)
    export: ExportConfig = Field(default_factory=ExportConfig)
    pipeline: PipelineInfo = Field(default_factory=PipelineInfo)