import json
from pathlib import Path
from typing import List

from app.analysis.pipeline_context import PipelineContext
from app.analysis.analysis_artifact_manager import AnalysisArtifactManager
from app.analysis.waveform import WaveformGenerator
from app.analysis.transcription import WhisperTranscriber

class PipelineStage:
    """Base class for pipeline stages."""
    name: str = ""

    async def run(self, ctx: PipelineContext) -> None:
        raise NotImplementedError

class WaveformStage(PipelineStage):
    name = "waveform"

    async def run(self, ctx: PipelineContext) -> None:
        audio_path = Path(ctx.project.video.audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found at {audio_path}")
        waveform = await WaveformGenerator.generate_waveform(audio_path)
        manager = AnalysisArtifactManager(ctx._version_dir())
        wf_path = manager.save_waveform(waveform)
        ctx.project.analysis.waveform_file = str(wf_path.relative_to(ctx.project_dir))

class TranscriptStage(PipelineStage):
    name = "transcript"

    async def run(self, ctx: PipelineContext) -> None:
        audio_path = Path(ctx.project.video.audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found at {audio_path}")
        segments = await WhisperTranscriber.transcribe(audio_path)
        manager = AnalysisArtifactManager(ctx._version_dir())
        tr_path = manager.save_transcript(segments)
        ctx.project.analysis.transcript_file = str(tr_path.relative_to(ctx.project_dir))
