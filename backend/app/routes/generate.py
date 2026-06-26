from fastapi import APIRouter, Form, HTTPException, BackgroundTasks
from pathlib import Path
import asyncio

from app.managers.project_manager import ProjectManager
from .download import run_download, wait_for_video_and_merge
from .transcribe import run_transcribe
from .virality import run_virality
from .crop import run_crop

router = APIRouter()

class SimpleContext:
    def __init__(self, project_id: str, project_dir: Path, config: dict):
        self.project_id = project_id
        self.project_dir = project_dir
        self.config = config
        self.artifacts = {}

async def process_pipeline_async(ctx: SimpleContext):
    def update_stage(stage: str):
        project = ProjectManager.load_project(ctx.project_id)
        if project:
            project.pipeline.current_stage = stage
            ProjectManager.save_project(ctx.project_id, project)
            
    def update_status(status: str, error: str = "", clips: list = None):
        project = ProjectManager.load_project(ctx.project_id)
        if project:
            project.pipeline.status = status
            project.pipeline.error = error
            if clips:
                project.pipeline.clips = clips
            ProjectManager.save_project(ctx.project_id, project)

    try:
        update_stage("downloading")
        dl_res = await run_download(ctx)
        if not dl_res.success: raise Exception(f"Download failed: {dl_res.error}")
        
        # PARALLEL: transcribe audio + finish video download at the same time
        update_stage("transcribing")
        ts_res, merge_res = await asyncio.gather(
            run_transcribe(ctx),
            wait_for_video_and_merge(ctx),
        )
        if not ts_res.success: raise Exception(f"Transcribe failed: {ts_res.error}")
        if not merge_res.success: raise Exception(f"Video merge failed: {merge_res.error}")
            
        update_stage("analyzing")
        vr_res = await run_virality(ctx)
        if not vr_res.success: raise Exception(f"Virality failed: {vr_res.error}")
            
        update_stage("generating")
        cr_res = await run_crop(ctx)
        if not cr_res.success: raise Exception(f"Crop failed: {cr_res.error}")
            
        cropped_videos = ctx.artifacts.get("cropped_videos", [])
        hooks = ctx.artifacts.get("hooks", [])
        
        web_clips = []
        for i, clip_path in enumerate(cropped_videos):
            p = Path(clip_path)
            web_path = f"/projects_static/{ctx.project_id}/exports/{p.name}"
            
            score = hooks[i].get("viral_score", 90) if i < len(hooks) else 90
            duration_val = hooks[i].get("end_time", 15) - hooks[i].get("start_time", 0) if i < len(hooks) else 15
            
            web_clips.append({
                "id": i + 1,
                "title": hooks[i].get("justification", "Generated Clip") if i < len(hooks) else "Generated Clip",
                "duration": f"{int(duration_val)}s",
                "score": score,
                "url": web_path
            })
            
        update_status("completed", clips=web_clips)
        
    except Exception as e:
        update_status("failed", error=str(e))


def run_pipeline_sync(project_id: str, project_dir: Path, url: str, duration: str):
    # Runs in a separate threadpool managed by FastAPI BackgroundTasks
    ctx = SimpleContext(
        project_id=project_id,
        project_dir=project_dir,
        config={"youtube_url": url, "duration": duration}
    )
    asyncio.run(process_pipeline_async(ctx))

@router.post("/generate-shorts")
async def generate_shorts(background_tasks: BackgroundTasks, url: str = Form(...), duration: str = Form("<30s")):
    project = ProjectManager.create_project("Youtube Short")
    project.pipeline.status = "processing"
    project.pipeline.current_stage = "starting"
    ProjectManager.save_project(project.id, project)
    
    project_dir = ProjectManager.get_project_dir(project.id)
    
    background_tasks.add_task(run_pipeline_sync, project.id, project_dir, url, duration)
    
    return {"status": "processing", "project_id": project.id}

@router.get("/generate-shorts/{project_id}/status")
async def get_generation_status(project_id: str):
    project = ProjectManager.load_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    return {
        "status": project.pipeline.status,
        "current_stage": project.pipeline.current_stage,
        "error": project.pipeline.error,
        "clips": project.pipeline.clips
    }
