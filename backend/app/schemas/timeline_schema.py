import uuid
from datetime import datetime
from typing import List, Union, Annotated
from pydantic import BaseModel, Field, validator
from typing import Literal

# ------------------------------------------------------------
# Clip state grouping
# ------------------------------------------------------------
class ClipState(BaseModel):
    locked: bool = False
    hidden: bool = False
    selected: bool = False
    muted: bool = False

# ------------------------------------------------------------
# Base timeline item (common fields)
# ------------------------------------------------------------
class BaseTimelineItem(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    type: str = Field(..., description="Discriminator field: video, audio, caption, marker")
    start: float  # seconds
    end: float    # seconds
    z_index: int = 0
    state: ClipState = Field(default_factory=ClipState)

    @validator('end')
    def end_must_be_greater_than_start(cls, v, values):
        if 'start' in values and v <= values['start']:
            raise ValueError('end must be greater than start')
        return v

# ------------------------------------------------------------
# Specific clip types
# ------------------------------------------------------------


class VideoClip(BaseTimelineItem):
    type: Literal["video"] = Field(default="video")
    asset_id: str  # reference to MediaAsset.id

class AudioClip(BaseTimelineItem):
    type: Literal["audio"] = Field(default="audio")
    asset_id: str  # reference to MediaAsset.id

class CaptionClip(BaseTimelineItem):
    type: Literal["caption"] = Field(default="caption")
    segment_id: str  # reference to a TranscriptSegment.id (string or UUID)
    word_start: int | None = None  # inclusive index within the segment
    word_end: int | None = None    # inclusive index within the segment
    text: str | None = None  # optional convenience field for UI

class Marker(BaseTimelineItem):
    type: Literal["marker"] = Field(default="marker")
    label: str
    color: str | None = None

# Discriminated union for (de)serialization
TimelineObject = Annotated[
    Union[VideoClip, AudioClip, CaptionClip, Marker],
    Field(discriminator="type"),
]

# ------------------------------------------------------------
# Track definition
# ------------------------------------------------------------
class Track(BaseModel):
    name: str = Field(..., description="One of: video, audio, captions, markers")
    items: List[TimelineObject]

    @validator('name')
    def name_must_be_allowed(cls, v):
        allowed = {"video", "audio", "captions", "markers"}
        if v not in allowed:
            raise ValueError(f"track name '{v}' is not allowed; must be one of {allowed}")
        return v

# ------------------------------------------------------------
# Timeline metadata and settings
# ------------------------------------------------------------
class TimelineMetadata(BaseModel):
    fps: float | None = None
    duration: float
    sample_rate: int | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    schema_version: str = "1"
    min_supported_version: str = "1"

class TimelineSettings(BaseModel):
    snap_enabled: bool = True
    snap_interval: float = 0.1
    frame_rate_locked: bool = True
    ripple_editing: bool = False

# ------------------------------------------------------------
# Top‑level Timeline model
# ------------------------------------------------------------
class Timeline(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    version: str = "v1"
    metadata: TimelineMetadata
    settings: TimelineSettings = Field(default_factory=TimelineSettings)
    tracks: List[Track]
