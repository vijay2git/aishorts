from pydantic import BaseModel, Field
from typing import Optional


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float
    confidence: float = 0.0


class TranscriptSegment(BaseModel):
    id: int
    start: float
    end: float
    text: str
    words: list[WordTimestamp] = []


class CaptionWord(BaseModel):
    id: str
    word: str
    start: float
    end: float
    index: int


class SceneBoundary(BaseModel):
    id: int
    start: float
    end: float
    type: str = "unknown"
    description: str = ""


class SilenceRegion(BaseModel):
    start: float
    end: float
    duration: float


class FaceBBox(BaseModel):
    x: int
    y: int
    w: int
    h: int


class FaceLandmark(BaseModel):
    x: float
    y: float
    z: float


class FaceInstance(BaseModel):
    bbox: FaceBBox
    landmarks: list[FaceLandmark] = []
    confidence: float = 0.0


class FaceDetection(BaseModel):
    timestamp: float
    count: int = 0
    faces: list[FaceInstance] = []


class HookSuggestion(BaseModel):
    text: str
    timestamp: float = 0.0
    type: str = "hook"
    score: float = 0.0


class ChapterSuggestion(BaseModel):
    title: str
    start: float
    end: float
    summary: str = ""


class TitleSuggestion(BaseModel):
    title: str
    score: float = 0.0
    style: str = "default"


class KeywordSuggestion(BaseModel):
    keyword: str
    relevance: float = 0.0


class DescriptionSuggestion(BaseModel):
    text: str
    type: str = "short"
    word_count: int = 0