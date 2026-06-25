from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
from pathlib import Path

from ..schemas.timeline_schema import Timeline
from ..services.timeline_asset_registry import TimelineAssetRegistry
from ..services.timeline_serializer import TimelineSerializer

router = APIRouter()

def _get_project_root(project_id: str) -> Path:
    """Resolve the absolute path to a project's root directory.
    Expected layout: ``projects/<project_id>/`` containing ``project.json``.
    Raises ``HTTPException`` with 404 if not found.
    """
    base_dir = Path(__file__).resolve().parents[3] / "projects" / project_id
    if not (base_dir / "project.json").is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return base_dir

@router.get("/projects/{project_id}/timeline", response_model=Timeline)
async def get_timeline(project_id: str):
    """Return the editable timeline for a given project.
    If ``timeline.json`` is missing or corrupted, the generated baseline is returned.
    """
    project_root = _get_project_root(project_id)
    registry = TimelineAssetRegistry(str(project_root))
    serializer = TimelineSerializer(str(project_root), registry)
    try:
        timeline = serializer.load_timeline()
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timeline not found")
    return timeline

@router.put("/projects/{project_id}/timeline", response_model=Timeline)
async def put_timeline(project_id: str, timeline: Timeline):
    """Replace the editable timeline after validation.
    Returns the saved timeline on success. If validation fails, a 422 response
    containing the detailed ``ValidationResult`` is returned.
    """
    project_root = _get_project_root(project_id)
    registry = TimelineAssetRegistry(str(project_root))
    serializer = TimelineSerializer(str(project_root), registry)
    validation_result = serializer.save_timeline(timeline)
    if not validation_result.valid:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "valid": validation_result.valid,
                "errors": [e.dict() for e in validation_result.errors],
                "warnings": [w.dict() for w in validation_result.warnings],
            },
        )
    saved = serializer.load_timeline()
    return saved
