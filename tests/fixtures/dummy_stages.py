'''Dummy stage fixtures for pipeline tests.'''

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.pipeline.base_stage import BaseStage, StageResult
from backend.app.pipeline.stage_definition import StageDefinition

# Helper to create a simple StageDefinition
def _def(name: str) -> StageDefinition:
    return StageDefinition(name=name, version="0.1.0", consumes=set(), produces=set())

class DownloadStage(BaseStage):
    definition = _def("Download")

    async def execute(self, context: Any) -> StageResult:
        # Simulate download by returning a placeholder artifact identifier
        return StageResult(success=True, data={"downloaded": "video.mp4"})

class MetadataStage(BaseStage):
    definition = _def("Metadata")

    async def execute(self, context: Any) -> StageResult:
        # Simulate metadata extraction
        return StageResult(success=True, data={"metadata": {"duration": 120}})

class TranscriptStage(BaseStage):
    definition = _def("Transcript")

    async def execute(self, context: Any) -> StageResult:
        # Simulate transcript generation
        return StageResult(success=True, data={"transcript": "Hello world"})
