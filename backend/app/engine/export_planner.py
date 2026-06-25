import uuid
from pathlib import Path
from typing import List
from app.config.settings import settings
from app.storage.manager import StorageManager
from app.schemas.export import ExportRequest, ExportPlan, ExportSegment, ExportOverlay, ExportAudioGain
from app.schemas.timeline import TimelineClip, TimelineTracks, CropRegion
from app.schemas.project import ProjectSchema, AnalysisResults, VideoMetadata
import json

class ExportPlanner:
    @staticmethod
    async def create_export_plan(project_id: str, export_request: ExportRequest) -> ExportPlan:
        # Load project data
        project_data = StorageManager.load_project_data(project_id)
        if not project_data:
            raise ValueError(f"Project {project_id} not found")
        project = ProjectSchema(**project_data)

        # Determine output settings
        preset = export_request.preset
        bitrate_kbps = export_request.bitrate_kbps
        fps = export_request.fps
        width = export_request.width
        height = export_request.height

        output_width = width
        output_height = height

        # Build segments from timeline media track
        segments: List[ExportSegment] = []
        tracks: TimelineTracks = project.timeline.tracks
        for clip in tracks.media:
            # Convert crop region to dict
            crop_dict = {
                "x_offset": clip.crop.x_offset,
                "y_offset": clip.crop.y_offset,
                "width": clip.crop.width,
                "height": clip.crop.height,
            }
            segment = ExportSegment(
                id=clip.id,
                source_file=project.video.filename,
                trim_start=clip.source_start,
                trim_end=clip.source_end,
                crop=crop_dict,
                overlays=[],  # TODO: implement overlays from captions track
                audio_gains=[],  # TODO: implement audio gains
                transition=None,
            )
            segments.append(segment)

        # If no segments, maybe use whole video?
        if not segments:
            # fallback: whole video
            segment = ExportSegment(
                id="full_video",
                source_file=project.video.filename,
                trim_start=0.0,
                trim_end=project.video.duration,
                crop={"x_offset": 0, "y_offset": 0, "width": 0, "height": 0},
                overlays=[],
                audio_gains=[],
                transition=None,
            )
            segments.append(segment)

        # Generate export ID
        export_id = str(uuid.uuid4())

        # Create export plan
        plan = ExportPlan(
            export_id=export_id,
            project_id=project_id,
            preset=preset,
            output_width=output_width,
            output_height=output_height,
            fps=fps,
            bitrate_kbps=bitrate_kbps,
            segments=segments,
            concat=True,
        )

        # Optionally persist plan and initial status
        await ExportPlanner._save_plan(plan)
        await ExportPlanner._set_status_queued(plan)

        return plan

    @staticmethod
    async def _save_plan(plan: ExportPlan):
        project_dir = StorageManager.get_project_dir(plan.project_id)
        export_dir = project_dir / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        plan_path = export_dir / f"{plan.export_id}.json"
        plan_path.write_text(plan.json(indent=2), encoding="utf-8")

    @staticmethod
    async def _set_status_queued(plan: ExportPlan):
        project_dir = StorageManager.get_project_dir(plan.project_id)
        status_dir = project_dir / "export_status"
        status_dir.mkdir(parents=True, exist_ok=True)
        status_path = status_dir / f"{plan.export_id}.json"
        from app.schemas.export import ExportStatus
        status = ExportStatus(
            export_id=plan.export_id,
            project_id=plan.project_id,
            status="queued",
            progress=0.0,
            message="Queued for export",
        )
        status_path.write_text(status.json(indent=2), encoding="utf-8")
