import uuid
from datetime import datetime
from typing import List, Union, Annotated
from pydantic import BaseModel, Field

# Media Asset model with extended metadata
class MediaAsset(BaseModel):
    id: str  # e.g., "asset_original_video"
    type: str  # "video", "audio", "image", etc.
    path: str  # relative path within the project

    # Optional technical attributes (populated from preprocessing outputs)
    duration: float | None = None  # seconds
    width: int | None = None       # pixels, for video/image assets
    height: int | None = None      # pixels
    fps: float | None = None       # frames per second for video assets
    sample_rate: int | None = None # Hz for audio assets
    channels: int | None = None    # number of audio channels

    created_at: datetime = Field(default_factory=datetime.utcnow)
