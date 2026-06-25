import asyncio
import json
import logging
from typing import AsyncIterator

logger = logging.getLogger(__name__)


class SSEManager:
    _subscribers: dict[str, list[asyncio.Queue]] = {}
    _lock = asyncio.Lock()

    @classmethod
    async def subscribe(cls, project_id: str) -> asyncio.Queue:
        async with cls._lock:
            if project_id not in cls._subscribers:
                cls._subscribers[project_id] = []
            queue: asyncio.Queue = asyncio.Queue()
            cls._subscribers[project_id].append(queue)
            logger.info(f"SSE subscriber added for project {project_id} (total: {len(cls._subscribers[project_id])})")
            return queue

    @classmethod
    async def unsubscribe(cls, project_id: str, queue: asyncio.Queue):
        async with cls._lock:
            if project_id in cls._subscribers:
                try:
                    cls._subscribers[project_id].remove(queue)
                except ValueError:
                    pass
                if not cls._subscribers[project_id]:
                    del cls._subscribers[project_id]
                logger.info(f"SSE subscriber removed for project {project_id}")

    @classmethod
    async def broadcast(cls, project_id: str, event: str, data: dict):
        async with cls._lock:
            queues = list(cls._subscribers.get(project_id, []))
        message = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        for queue in queues:
            try:
                await queue.put(message)
            except Exception as e:
                logger.warning(f"SSE broadcast failed to a subscriber: {e}")

    @classmethod
    async def progress(cls, project_id: str, step: str, progress: float, message: str = ""):
        await cls.broadcast(project_id, "progress", {
            "step": step,
            "progress": round(progress, 1),
            "message": message,
        })

    @classmethod
    async def analysis_complete(cls, project_id: str, result: dict):
        await cls.broadcast(project_id, "analysis_complete", result)

    @classmethod
    async def analysis_failed(cls, project_id: str, error: str):
        await cls.broadcast(project_id, "analysis_failed", {"error": error})

    @classmethod
    async def export_progress(cls, project_id: str, export_id: str, progress: float, eta: str = ""):
        await cls.broadcast(project_id, "export_progress", {
            "export_id": export_id,
            "progress": round(progress, 1),
            "eta": eta,
        })

    @classmethod
    async def export_complete(cls, project_id: str, export_id: str, download_url: str):
        await cls.broadcast(project_id, "export_complete", {
            "export_id": export_id,
            "download_url": download_url,
        })

    @classmethod
    async def export_failed(cls, project_id: str, export_id: str, error: str):
        await cls.broadcast(project_id, "export_failed", {
            "export_id": export_id,
            "error": error,
        })

    @classmethod
    async def event_generator(cls, project_id: str) -> AsyncIterator[str]:
        queue = await cls.subscribe(project_id)
        try:
            yield "event: connected\ndata: {}\n\n"
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield message
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            await cls.unsubscribe(project_id, queue)