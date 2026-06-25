import json
import logging
from typing import Dict, Any, Optional
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)

# Simple in-memory tracker for active asyncio Tasks
_active_tasks = {}

class JobTracker:
    @staticmethod
    def get_jobs_file_path(project_id: str):
        return StorageManager.get_project_file_path(project_id, "jobs.json")

    @classmethod
    def get_status(cls, project_id: str) -> Dict[str, Any]:
        """Loads jobs.json for a project. Returns idle if it does not exist."""
        path = cls.get_jobs_file_path(project_id)
        if not path.exists():
            return {"status": "idle", "current_step": "", "progress": 0.0, "message": ""}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to read jobs.json for {project_id}: {e}")
            return {"status": "error", "current_step": "", "progress": 0.0, "message": str(e)}

    @classmethod
    def update_progress(cls, project_id: str, status: str, current_step: str, progress: float, message: str = "") -> None:
        """Saves updated status to jobs.json."""
        path = cls.get_jobs_file_path(project_id)
        job_data = {
            "status": status,
            "current_step": current_step,
            "progress": round(progress, 1),
            "message": message
        }
        try:
            temp_path = path.with_suffix(".tmp")
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(job_data, f, indent=2, ensure_ascii=False)
            temp_path.replace(path)
        except Exception as e:
            logger.error(f"Failed to write jobs.json for {project_id}: {e}")

    @classmethod
    def register_task(cls, project_id: str, task) -> None:
        """Registers a running asyncio task in memory so it can be canceled."""
        cls.cancel_task(project_id)
        _active_tasks[project_id] = task

    @classmethod
    def cancel_task(cls, project_id: str) -> bool:
        """Cancels a registered running task."""
        task = _active_tasks.pop(project_id, None)
        if task and not task.done():
            task.cancel()
            cls.update_progress(project_id, "cancelled", "", 0.0, "Task cancelled by user.")
            return True
        return False

    @classmethod
    def is_running(cls, project_id: str) -> bool:
        """Checks if there's an active running asyncio task in memory."""
        task = _active_tasks.get(project_id)
        return task is not None and not task.done()
