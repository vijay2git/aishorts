from pydantic import BaseModel, Field
from typing import Literal, Optional


class CropRegion(BaseModel):
    x_offset: float = 0.0
    y_offset: float = 0.0
    width: float = 0.0
    height: float = 0.0


class TimelineClip(BaseModel):
    id: str
    source_start: float = 0.0
    source_end: float = 0.0
    timeline_start: float = 0.0
    timeline_end: float = 0.0
    crop: CropRegion = Field(default_factory=CropRegion)


class TimelineCommand(BaseModel):
    type: Literal[
        "split", "trim", "ripple_delete", "move",
        "duplicate", "delete", "group", "ungroup"
    ]
    id: str
    track: str
    target_ids: list[str]
    params: dict = Field(default_factory=dict)


class TimelineMutation(BaseModel):
    commands: list[TimelineCommand]
    batch_id: str


class CommandBatch(BaseModel):
    batch_id: str
    timestamp: str = ""
    label: str = ""
    commands: list[TimelineCommand] = []
    forward_snapshot: dict = Field(default_factory=dict)
    inverse_snapshot: dict = Field(default_factory=dict)


class TimelineStyles(BaseModel):
    preset: str = "TikTok"
    font_name: str = "Arial"
    font_size: int = 40
    primary_color: str = "#FFFFFF"
    outline_color: str = "#000000"
    active_word_color: str = "#FFFF00"
    uppercase: bool = True
    animations_enabled: bool = True


class TimelineTracks(BaseModel):
    media: list[TimelineClip] = []
    captions: list = []
    transcript: list = []
    ai_suggestions: list = []
    effects: list = []
    audio: list = []
    markers: list = []


class Timeline(BaseModel):
    id: str = "timeline_default"
    aspect_ratio: str = "16:9"
    tracks: TimelineTracks = Field(default_factory=TimelineTracks)
    styles: TimelineStyles = Field(default_factory=TimelineStyles)