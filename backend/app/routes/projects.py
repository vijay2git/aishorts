from fastapi import APIRouter, HTTPException, UploadFile, File, Form, status
from app.managers.project_manager import ProjectManager
from app.managers.media_asset_manager import MediaAssetManager
from app.schemas.project import ProjectSchema

router = APIRouter(prefix="/projects", tags=["projects"])

@router.post("", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_new_project(name: str = Form(...)):
    """Creates a new empty project."""
    project = ProjectManager.create_project(name)
    MediaAssetManager.create_media_directories(project.id)
    return project

@router.post("/{project_id}/upload", response_model=ProjectSchema)
async def upload_video(project_id: str, file: UploadFile = File(...)):
    """Uploads a video to the project."""
    project = ProjectManager.load_project(project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
        
    try:
        # store original video
        filepath = await MediaAssetManager.store_original_video(project_id, file)
        
        # update project json
        project.video.filename = file.filename
        
        saved = ProjectManager.save_project(project_id, project)
        if not saved:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to save project data")
            
        # Run preprocessing pipeline in the background or await it
        # For Milestone 2B, we should await it to verify the flow
        from app.analysis.preprocessing_pipeline import PreprocessingPipeline
        await PreprocessingPipeline.run(project_id)
        
        # reload project to return updated state
        project = ProjectManager.load_project(project_id)
        return project
    except ValueError as e:
        error_msg = str(e)
        if "size" in error_msg.lower():
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=error_msg)
        elif "unsupported" in error_msg.lower():
            raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=error_msg)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error_msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
