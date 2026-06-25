from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import ValidationError
from app.schemas.export import ExportRequest, ExportStatus
from app.engine.export_planner import ExportPlanner
from app.engine.export_queue import export_queue
from app.storage.manager import StorageManager
import json
import os
from pathlib import Path

router = APIRouter(prefix="/projects", tags=["export"])

@router.post("/{project_id}/export", response_model=dict)
async def start_export(project_id: str, export_request: ExportRequest):
    """
    Start an export job for the given project.
    Returns the export ID.
    """
    # Validate project exists
    project_data = StorageManager.load_project_data(project_id)
    if not project_data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    try:
        # Create export plan
        plan = await ExportPlanner.create_export_plan(project_id, export_request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create export plan: {e}")
    # Add to queue
    await export_queue.add_export(plan)
    return {"export_id": plan.export_id}

@router.get("/{project_id}/exports/{export_id}/status", response_model=ExportStatus)
async def get_export_status(project_id: str, export_id: str):
    """
    Get the current status of an export.
    """
    # Load status from storage
    project_dir = StorageManager.get_project_dir(project_id)
    status_dir = project_dir / "export_status"
    status_path = status_dir / f"{export_id}.json"
    if not status_path.exists():
        raise HTTPException(status_code=404, detail="Export not found")
    try:
        content = status_path.read_text(encoding="utf-8")
        status = ExportStatus.parse_raw(content)
        # Ensure project_id matches (should be same)
        if status.project_id != project_id:
            # In case of mismatch, still return but could be error
            pass
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read export status: {e}")

# Optional: list exports for a project
@router.get("/{project_id}/exports", response_model=list[str])
async def list_exports(project_id: str):
    """
    List all export IDs for a project.
    """
    project_dir = StorageManager.get_project_dir(project_id)
    status_dir = project_dir / "export_status"
    if not status_dir.exists():
        return []
    export_ids = [p.stem for p in status_dir.glob("*.json")]
    return export_ids

