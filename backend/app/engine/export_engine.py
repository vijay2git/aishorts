import asyncio
import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List
from app.storage.manager import StorageManager
from app.config.settings import settings
from app.schemas.export import ExportPlan, ExportStatus
from app.engine.sse_manager import SSEManager

logger = logging.getLogger(__name__)

class ExportEngine:
    @staticmethod
    async def execute(plan: ExportPlan) -> None:
        """
        Execute the export plan: render video using ffmpeg.
        Updates status via SSE and status file.
        """
        export_id = plan.export_id
        project_id = plan.project_id

        # Helper to update status
        async def update_status(status: str, progress: float, message: str = ""):
            await ExportEngine._update_status(export_id, project_id, status, progress, message)

        try:
            await update_status("rendering", 0.0, "Starting export...")
            # Get source video path
            project_dir = StorageManager.get_project_dir(project_id)
            # Assuming the video filename is stored in project metadata; we need to load project data
            project_data = StorageManager.load_project_data(project_id)
            if not project_data:
                raise ValueError(f"Project data not found for {project_id}")
            video_filename = project_data["video"]["filename"]
            video_path = project_dir / video_filename
            if not video_path.exists():
                raise FileNotFoundError(f"Source video not found: {video_path}")

            output_width = plan.output_width
            output_height = plan.output_height
            fps = plan.fps
            bitrate_kbps = plan.bitrate_kbps

            # Create temporary directory for intermediate files
            temp_dir = Path(tempfile.mkdtemp(prefix=f"export_{export_id}_"))
            segment_files: List[Path] = []

            # Process each segment
            total_segments = len(plan.segments)
            for idx, segment in enumerate(plan.segments):
                segment_progress = (idx / total_segments) * 100
                await update_status(
                    "rendering",
                    segment_progress,
                    f"Processing segment {idx+1}/{total_segments}",
                )
                segment_file = await ExportEngine._process_segment(
                    video_path=video_path,
                    segment=segment,
                    output_width=output_width,
                    output_height=output_height,
                    fps=fps,
                    bitrate_kbps=bitrate_kbps,
                    temp_dir=temp_dir,
                    index=index,
                )
                segment_files.append(segment_file)

            # Concatenate segments if needed
            if plan.concat and len(segment_files) > 1:
                await update_status("rendering", 90.0, "Concatenating segments...")
                final_video = await ExportEngine._concatenate_segments(
                    segment_files=segment_files,
                    output_width=output_width,
                    output_height=output_height,
                    fps=fps,
                    bitrate_kbps=bitrate_kbps,
                    temp_dir=temp_dir,
                )
            elif len(segment_files) == 1:
                final_video = segment_files[0]
            else:
                # No segments? create empty video? We'll treat as error.
                raise ValueError("No segments to process")

            # Move final video to exports directory
            exports_dir = settings.EXPORTS_DIR / project_id
            exports_dir.mkdir(parents=True, exist_ok=True)
            output_filename = f"{export_id}.mp4"
            output_path = exports_dir / output_filename
            shutil.move(str(final_video), str(output_path))

            # Update status to completed
            await update_status("completed", 100.0, "Export completed")
            # Notify via SSE
            await SSEManager.export_complete(
                project_id=project_id,
                export_id=export_id,
                download_url=f"/exports/{project_id}/{output_filename}",  # relative URL
            )
        except Exception as e:
            logger.exception(f"Export {export_id} failed: {e}")
            await update_status("failed", 0.0, f"Export failed: {str(e)}")
            await SSEManager.export_failed(
                project_id=project_id,
                export_id=export_id,
                error=str(e),
            )
            raise
        finally:
            # Cleanup temporary directory
            if 'temp_dir' in locals() and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    @staticmethod
    async def _process_segment(
        video_path: Path,
        segment: dict,  # Actually ExportSegment but we avoid import for simplicity
        output_width: int,
        output_height: int,
        fps: int,
        bitrate_kbps: int,
        temp_dir: Path,
        index: int,
    ) -> Path:
        """
        Process a single segment: trim, crop, scale, and encode to a temporary file.
        Returns the path to the encoded segment.
        """
        # Extract fields from segment dict (assuming it's a dict from Pydantic model)
        start = segment.get("trim_start", 0.0)
        end = segment.get("trim_end", 0.0)
        duration = end - start if end > start else None
        source_file = segment.get("source_file", "")
        # Actually source_file should be the same as video_path; we ignore and use video_path.
        crop = segment.get("crop", {})
        x_offset = int(crop.get("x_offset", 0))
        y_offset = int(crop.get("y_offset", 0))
        width = int(crop.get("width", 0))
        height = int(crop.get("height", 0))

        # Build crop filter if needed
        crop_filter = ""
        if width > 0 and height > 0:
            crop_filter = f"crop={width}:{height}:{x_offset}:{y_offset},"

        # Scale to output dimensions
        scale_filter = f"scale={output_width}:{output_height}"

        # Combine filters
        vfilter = f"{crop_filter}{scale_filter}" if crop_filter else scale_filter

        # Output file
        segment_file = temp_dir / f"segment_{index:04d}.mp4"

        # Build ffmpeg command
        cmd = [
            "ffmpeg",
            "-y",  # overwrite output
            "-i", str(video_path),
        ]
        if duration is not None:
            cmd.extend(["-ss", str(start), "-t", str(duration)])
        else:
            # If no end time, just start offset
            cmd.extend(["-ss", str(start)])
        cmd.extend([
            "-vf", vfilter,
            "-r", str(fps),
            "-b:v", f"{bitrate_kbps}k",
            "-c:a", "copy",  # copy audio stream
            str(segment_file),
        ])

        # Run ffmpeg
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode() if stderr else "Unknown error"
            raise RuntimeError(f"FFmpeg failed for segment {index}: {err_msg}")
        return segment_file

    @staticmethod
    async def _concatenate_segments(
        segment_files: List[Path],
        output_width: int,
        output_height: int,
        fps: int,
        bitrate_kbps: int,
        temp_dir: Path,
    ) -> Path:
        """
        Concatenate segment files using ffmpeg concat demuxer.
        """
        list_file = temp_dir / "list.txt"
        with open(list_file, "w") as f:
            for seg in segment_files:
                # Escape single quotes? We'll just write file path with single quotes.
                f.write(f"file '{seg.as_posix()}'\n")
        output_file = temp_dir / "output.mp4"
        cmd = [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_file),
            "-c:v", "libx264",  # re-encode to ensure consistent output
            "-pix_fmt", "yuv420p",
            "-r", str(fps),
            "-b:v", f"{bitrate_kbps}k",
            "-c:a", "aac",
            "-b:a", "128k",
            str(output_file),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode() if stderr else "Unknown error"
            raise RuntimeError(f"FFmpeg concatenation failed: {err_msg}")
        return output_file

    @staticmethod
    async def _update_status(export_id: str, project_id: str, status: str, progress: float, message: str):
        """Write status JSON file and optionally broadcast via SSE (optional)."""
        from app.storage.manager import StorageManager
        from app.schemas.export import ExportStatus
        project_dir = StorageManager.get_project_dir(project_id)
        status_dir = project_dir / "export_status"
        status_dir.mkdir(parents=True, exist_ok=True)
        status_path = status_dir / f"{export_id}.json"
        status_obj = ExportStatus(
            export_id=export_id,
            project_id=project_id,
            status=status,
            progress=round(progress, 1),
            message=message,
        )
        try:
            status_path.write_text(status_obj.json(indent=2), encoding="utf-8")
        except Exception as e:
            logging.error(f"Failed to write status for export {export_id}: {e}")
        # Optionally broadcast via SSE (but we already call SSEManager from execute)
        # We'll leave broadcasting to the caller to avoid double notifications.
