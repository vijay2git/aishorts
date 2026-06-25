import struct
import logging
from pathlib import Path
import numpy as np

from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)

WAVEFORM_FILENAME = "waveform.dat"


def save_waveform(project_id: str, peaks: list[float]) -> Path:
    project_dir = StorageManager.get_project_dir(project_id)
    path = project_dir / WAVEFORM_FILENAME
    binary = struct.pack(f"{len(peaks)}f", *peaks)
    path.write_bytes(binary)
    logger.info(f"Saved waveform ({len(peaks)} peaks) to {path}")
    return path


def load_waveform(project_id: str) -> np.ndarray | None:
    project_dir = StorageManager.get_project_dir(project_id)
    path = project_dir / WAVEFORM_FILENAME
    if not path.exists():
        return None
    try:
        raw = path.read_bytes()
        return np.frombuffer(raw, dtype=np.float32)
    except Exception as e:
        logger.error(f"Failed to load waveform for {project_id}: {e}")
        return None


def waveform_exists(project_id: str) -> bool:
    project_dir = StorageManager.get_project_dir(project_id)
    return (project_dir / WAVEFORM_FILENAME).exists()


def delete_waveform(project_id: str) -> bool:
    project_dir = StorageManager.get_project_dir(project_id)
    path = project_dir / WAVEFORM_FILENAME
    if path.exists():
        path.unlink()
        return True
    return False