import asyncio
import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Callable, Awaitable

import cv2
import numpy as np

from app.analysis.base import AnalysisModule
from app.config.settings import settings
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)


class SceneDetectModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "scene"

    async def run(
        self,
        project_id: str,
        project_data: dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]],
    ) -> bool:
        await progress_callback(5.0, "Running FFmpeg scene detection...")
        video_path = self._get_video_path(project_id, project_data)
        if not video_path or not video_path.exists():
            await progress_callback(0.0, "Error: Video file not found for scene detection.")
            return False

        duration = project_data["video"]["duration"]
        threshold = settings.SCENE_THRESHOLD

        candidates = await self._ffmpeg_scene_detect(video_path, threshold)
        await progress_callback(40.0, f"FFmpeg found {len(candidates)} candidate scenes. Verifying with OpenCV...")

        scenes = self._opencv_verify(video_path, candidates, duration)
        await progress_callback(85.0, f"Finalized {len(scenes)} scene boundaries.")

        if not scenes and duration > 0:
            scenes = [{"id": 0, "start": 0.0, "end": duration, "type": "single", "description": "Single continuous scene"}]

        project_data["analysis"]["scenes"] = scenes
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, "Scene detection completed.")
        return True

    def _get_video_path(self, project_id: str, project_data: dict) -> Path:
        project_dir = StorageManager.get_project_dir(project_id)
        use_proxy = project_data["video"].get("use_proxy", False)
        if use_proxy and project_data["video"].get("proxy_filename"):
            return project_dir / project_data["video"]["proxy_filename"]
        return project_dir / project_data["video"]["filename"]

    async def _ffmpeg_scene_detect(self, video_path: Path, threshold: float) -> list[float]:
        cmd = [
            "ffmpeg", "-i", str(video_path),
            "-filter:v", f"select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await proc.communicate()
            stderr_text = stderr.decode("utf-8", errors="replace")

            timestamps = []
            for line in stderr_text.split("\n"):
                match = re.search(r"pts_time:([\d.]+)", line)
                if match:
                    ts = float(match.group(1))
                    if ts > 0:
                        timestamps.append(ts)
            return sorted(timestamps)
        except Exception as e:
            logger.error(f"FFmpeg scene detection failed: {e}")
            return []

    def _opencv_verify(self, video_path: Path, candidates: list[float], duration: float) -> list[dict]:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            logger.error("Could not open video for OpenCV verification.")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        verified = []
        min_scene_duration = 2.0
        last_scene_end = 0.0

        for i, ts in enumerate(candidates):
            if ts - last_scene_end < min_scene_duration:
                continue

            frame_before = self._read_frame_at(cap, max(0, ts - 0.5))
            frame_after = self._read_frame_at(cap, min(duration, ts + 0.5))

            if frame_before is not None and frame_after is not None:
                diff = self._histogram_diff(frame_before, frame_after)
                if diff > 0.15:
                    scene_type = "cut" if diff > 0.5 else "transition"
                    verified.append({
                        "id": len(verified),
                        "start": round(last_scene_end, 2),
                        "end": round(ts, 2),
                        "type": scene_type,
                        "description": "",
                    })
                    last_scene_end = ts

        if last_scene_end < duration:
            verified.append({
                "id": len(verified),
                "start": round(last_scene_end, 2),
                "end": round(duration, 2),
                "type": "final",
                "description": "",
            })

        cap.release()
        return verified

    def _read_frame_at(self, cap: cv2.VideoCapture, time_sec: float):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(time_sec * cap.get(cv2.CAP_PROP_FPS)))
        success, frame = cap.read()
        return frame if success else None

    @staticmethod
    def _histogram_diff(frame1: np.ndarray, frame2: np.ndarray) -> float:
        hsv1 = cv2.cvtColor(frame1, cv2.COLOR_BGR2HSV)
        hsv2 = cv2.cvtColor(frame2, cv2.COLOR_BGR2HSV)
        hist1 = cv2.calcHist([hsv1], [0, 1], None, [50, 60], [0, 180, 0, 256])
        hist2 = cv2.calcHist([hsv2], [0, 1], None, [50, 60], [0, 180, 0, 256])
        cv2.normalize(hist1, hist1, 0, 1, cv2.NORM_MINMAX)
        cv2.normalize(hist2, hist2, 0, 1, cv2.NORM_MINMAX)
        return float(cv2.compareHist(hist1, hist2, cv2.HISTCMP_CHISQR))