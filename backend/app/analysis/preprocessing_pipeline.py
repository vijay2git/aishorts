import logging
import time
from datetime import datetime
from pathlib import Path

from app.managers.project_manager import ProjectManager
from app.managers.media_asset_manager import MediaAssetManager
from app.analysis.metadata import MetadataExtractor
from app.analysis.media_processing import ThumbnailGenerator, AudioExtractor
from app.analysis.stages import WaveformStage, TranscriptStage
from app.analysis.pipeline_context import PipelineContext
from app.analysis.analysis_artifact_manager import AnalysisArtifactManager
from app.schemas.manifest import AnalysisManifest
from app.analysis.ffmpeg_info import FFmpegInfo
from app.analysis.transcription import WhisperTranscriber
from app.services.timeline_asset_registry import TimelineAssetRegistry
from app.services.timeline_builder import TimelineBuilder
from app.services.timeline_serializer import TimelineSerializer

logger = logging.getLogger(__name__)

class PreprocessingPipeline:
    @staticmethod
    async def run(project_id: str):
        """Orchestrates the media preprocessing pipeline for a given project.

        Executes stages in order: Metadata → Thumbnails → Audio → Waveform → Transcript.
        Updates pipeline state and manifest after each stage.
        """
        # Initialise context and project reference
        ctx = PipelineContext(project_id)
        project = ctx.project
        project_dir = ProjectManager.get_project_dir(project_id)

        # Prepare manifest instance
        manifest = AnalysisManifest(
            version=f"v{ctx.version}",
            created_at=datetime.utcnow(),
            ffmpeg_version=FFmpegInfo.get_version(),
            whisper_model=getattr(WhisperTranscriber, "DEFAULT_MODEL", "base"),
            compute_type=getattr(WhisperTranscriber, "COMPUTE_TYPE", ""),
            application_version="1.0.0",
            git_commit="",
        )
        manifest.completed_stages = []
        manifest.timings = {}

        def _record_stage(name: str, start_ts: float):
            elapsed = int((time.time() - start_ts) * 1000)
            manifest.timings[f"{name}_ms"] = elapsed
            manifest.completed_stages.append(name)
            ctx.write_manifest(manifest)

        try:
            # -----------------------------------------------------------------
            # 1. Metadata Extraction
            # -----------------------------------------------------------------
            ctx.set_in_progress("metadata")
            start = time.time()
            video_path = MediaAssetManager.get_original_video(project_id)
            if not video_path or not video_path.exists():
                raise ValueError(f"Original video not found for project {project_id}")

            original_filename = project.video.filename
            metadata = await MetadataExtractor.extract_metadata(video_path)
            metadata.filename = original_filename
            project.video = metadata
            ctx.advance_stage("metadata", ["metadata"])
            _record_stage("metadata", start)

            # -----------------------------------------------------------------
            # 2. Thumbnail Generation
            # -----------------------------------------------------------------
            ctx.set_in_progress("thumbnails")
            start = time.time()
            thumbnails_dir = project_dir / "thumbnails"
            thumbnails = await ThumbnailGenerator.generate_thumbnails(
                video_path=video_path,
                output_dir=thumbnails_dir,
                duration=metadata.duration,
                interval=5,
            )
            project.video.thumbnails = thumbnails
            ctx.advance_stage("thumbnails", ["metadata", "thumbnails"])
            _record_stage("thumbnails", start)

            # -----------------------------------------------------------------
            # 3. Audio Extraction
            # -----------------------------------------------------------------
            ctx.set_in_progress("audio")
            start = time.time()
            if metadata.has_audio:
                media_dir = project_dir / "media"
                audio_path = media_dir / "audio.wav"
                extracted = await AudioExtractor.extract_audio(
                    video_path=video_path, output_path=audio_path
                )
                
                # Store absolute path for downstream stages
                if extracted:
                    project.video.audio_path = str(audio_path)
                else:
                    project.video.has_audio = False
            
            # -----------------------------------------------------------------
            # 4. Waveform Generation
            # -----------------------------------------------------------------
            ctx.set_in_progress("waveform")
            start = time.time()
            waveform_stage = WaveformStage()
            await waveform_stage.run(ctx)
            # Compute SHA‑256 for waveform artifact
            manager = AnalysisArtifactManager(ctx._version_dir())
            wf_path = manager.version_dir / "waveform.json"
            manifest.waveform_sha256 = manager._calc_sha256(wf_path)
            ctx.advance_stage("waveform", ["metadata", "thumbnails", "audio", "waveform"])
            _record_stage("waveform", start)

            # -----------------------------------------------------------------
            # 5. Transcript Generation
            # -----------------------------------------------------------------
            ctx.set_in_progress("transcript")
            start = time.time()
            transcript_stage = TranscriptStage()
            await transcript_stage.run(ctx)
            tr_path = manager.version_dir / "transcript.json"
            manifest.transcript_sha256 = manager._calc_sha256(tr_path)
            ctx.advance_stage("transcript", ["metadata", "thumbnails", "audio", "waveform", "transcript"])
            _record_stage("transcript", start)

# -----------------------------------------------------------------
# 6. Timeline generation and persistence
# -----------------------------------------------------------------
# Initialise asset registry, builder, and serializer
registry = TimelineAssetRegistry(project_dir)
builder = TimelineBuilder(project_dir, str(ctx.version), registry)
generated_timeline = builder.build()
# Persist generated timeline and editable copy
serializer = TimelineSerializer(project_dir, registry)
gen_res = serializer.save_generated(generated_timeline)
if not gen_res.valid:
    raise ValueError(f"Generated timeline validation failed: {gen_res.errors}")
# For now, the editable timeline starts as a copy of the generated one
edit_res = serializer.save_timeline(generated_timeline)
if not edit_res.valid:
    raise ValueError(f"Editable timeline validation failed: {edit_res.errors}")
# Store timeline in project schema for future reference
project.timeline = generated_timeline

            # Total timing
            total_elapsed = int((time.time() - start) * 1000)
            manifest.timings["total_ms"] = total_elapsed
            ctx.write_manifest(manifest)

            # Final project save
            ProjectManager.save_project(project_id, project)
            logger.info(f"Preprocessing pipeline completed for project {project_id}")
        except Exception as e:
            # Record failure without rolling back already saved artifacts
            failed_stage = getattr(ctx, "current_stage", "unknown")
            ctx.mark_failed(failed_stage, str(e))
            logger.exception(f"Pipeline failed at stage {failed_stage}: {e}")
            raise
