import asyncio
import logging
from typing import Optional
from app.engine.export_planner import ExportPlanner
from app.schemas.export import ExportPlan

logger = logging.getLogger(__name__)

class ExportQueue:
    _instance: Optional["ExportQueue"] = None
    _queue: asyncio.Queue
    _worker_task: Optional[asyncio.Task] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._queue = asyncio.Queue()
        return cls._instance

    async def add_export(self, plan: ExportPlan):
        """Add an export plan to the queue."""
        await self._queue.put(plan)
        logger.info(f"Added export plan {plan.export_id} to queue. Queue size: {self._queue.qsize()}")

    def start(self):
        """Start the background worker if not already running."""
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker())
            logger.info("Export queue worker started.")

    async def _worker(self):
        """Worker loop that processes export plans from the queue."""
        while True:
            plan = await self._queue.get()
            try:
                logger.info(f"Starting export {plan.export_id} for project {plan.project_id}")
                # Update status to planning
                await self._update_status(plan.export_id, plan.project_id, "planning", 0.0, "Planning export...")
                # Delegate to export engine
                from .export_engine import ExportEngine  # local import to avoid circular
                await ExportEngine.execute(plan)
                # After successful export, status will be set to completed by engine
                logger.info(f"Export {plan.export_id} completed successfully.")
            except Exception as e:
                logger.exception(f"Export {plan.export_id} failed: {e}")
                await self._update_status(plan.export_id, plan.project_id, "failed", 0.0, str(e))
            finally:
                self._queue.task_done()

    async def _update_status(self, export_id: str, project_id: str, status: str, progress: float, message: str):
        """Update the export status JSON file."""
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
            progress=progress,
            message=message,
        )
        try:
            status_path.write_text(status_obj.json(indent=2), encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to write status for export {export_id}: {e}")

    def shutdown(self):
        """Signal the worker to stop and wait for it to finish."""
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
# Singleton instance
export_queue = ExportQueue()
