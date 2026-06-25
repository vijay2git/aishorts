import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)

HISTORY_DIR = "history"
INDEX_FILENAME = "index.json"


class UndoEngine:
    @staticmethod
    def _history_dir(project_id: str) -> Path:
        d = StorageManager.get_project_dir(project_id) / HISTORY_DIR
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _load_index(project_id: str) -> list[str]:
        path = UndoEngine._history_dir(project_id) / INDEX_FILENAME
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load undo index for {project_id}: {e}")
            return []

    @staticmethod
    def _save_index(project_id: str, index: list[str]):
        path = UndoEngine._history_dir(project_id) / INDEX_FILENAME
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(index, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save undo index for {project_id}: {e}")

    @staticmethod
    def _batch_path(project_id: str, batch_id: str) -> Path:
        return UndoEngine._history_dir(project_id) / f"cmd_{batch_id}.json"

    @staticmethod
    def push_batch(project_id: str, batch_id: str, label: str,
                   commands: list[dict], forward_snapshot: dict,
                   inverse_snapshot: dict) -> bool:
        index = UndoEngine._load_index(project_id)
        pointer = UndoEngine._pointer(project_id)

        truncated = index[:pointer + 1]
        batch_data = {
            "batch_id": batch_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "label": label,
            "commands": [c.model_dump() if hasattr(c, "model_dump") else c for c in commands],
            "forward_snapshot": forward_snapshot,
            "inverse_snapshot": inverse_snapshot,
        }
        path = UndoEngine._batch_path(project_id, batch_id)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(batch_data, f, indent=2, ensure_ascii=False)
            truncated.append(batch_id)
            UndoEngine._save_index(project_id, truncated)
            UndoEngine._set_pointer(project_id, len(truncated) - 1)
            return True
        except Exception as e:
            logger.error(f"Failed to push undo batch for {project_id}: {e}")
            return False

    @staticmethod
    def undo(project_id: str) -> Optional[dict]:
        index = UndoEngine._load_index(project_id)
        pointer = UndoEngine._pointer(project_id)
        if pointer < 0 or pointer >= len(index):
            return None
        batch_id = index[pointer]
        batch_data = UndoEngine._load_batch(project_id, batch_id)
        if not batch_data:
            return None
        UndoEngine._set_pointer(project_id, pointer - 1)
        return batch_data

    @staticmethod
    def redo(project_id: str) -> Optional[dict]:
        index = UndoEngine._load_index(project_id)
        pointer = UndoEngine._pointer(project_id)
        next_pointer = pointer + 1
        if next_pointer >= len(index):
            return None
        batch_id = index[next_pointer]
        batch_data = UndoEngine._load_batch(project_id, batch_id)
        if not batch_data:
            return None
        UndoEngine._set_pointer(project_id, next_pointer)
        return batch_data

    @staticmethod
    def can_undo(project_id: str) -> bool:
        return UndoEngine._pointer(project_id) >= 0

    @staticmethod
    def can_redo(project_id: str) -> bool:
        index = UndoEngine._load_index(project_id)
        pointer = UndoEngine._pointer(project_id)
        return pointer + 1 < len(index)

    @staticmethod
    def _load_batch(project_id: str, batch_id: str) -> Optional[dict]:
        path = UndoEngine._batch_path(project_id, batch_id)
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load undo batch {batch_id}: {e}")
            return None

    @staticmethod
    def _pointer_path(project_id: str) -> Path:
        return UndoEngine._history_dir(project_id) / "pointer.txt"

    @staticmethod
    def _pointer(project_id: str) -> int:
        path = UndoEngine._pointer_path(project_id)
        if not path.exists():
            return -1
        try:
            return int(path.read_text().strip())
        except (ValueError, OSError):
            return -1

    @staticmethod
    def _set_pointer(project_id: str, value: int):
        UndoEngine._pointer_path(project_id).write_text(str(value))

    @staticmethod
    def clear_history(project_id: str):
        history_dir = UndoEngine._history_dir(project_id)
        if history_dir.exists():
            for f in history_dir.iterdir():
                f.unlink()
            logger.info(f"Cleared undo history for project {project_id}")