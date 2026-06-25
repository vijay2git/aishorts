from app.analysis.base import AnalysisModule
from app.analysis.ingestion import IngestionModule
from app.analysis.whisper import WhisperModule
from app.analysis.scene import SceneDetectModule
from app.analysis.silence import SilenceDetectModule
from app.analysis.face import FaceDetectModule
from app.analysis.hooks import HookGeneratorModule
from app.analysis.chapters import ChapterGeneratorModule
from app.analysis.title import TitleGeneratorModule
from app.analysis.keywords import KeywordGeneratorModule
from app.analysis.description import DescriptionGeneratorModule

__all__ = [
    "AnalysisModule",
    "IngestionModule",
    "WhisperModule",
    "SceneDetectModule",
    "SilenceDetectModule",
    "FaceDetectModule",
    "HookGeneratorModule",
    "ChapterGeneratorModule",
    "TitleGeneratorModule",
    "KeywordGeneratorModule",
    "DescriptionGeneratorModule",
]