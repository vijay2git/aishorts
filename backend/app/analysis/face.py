import asyncio
import logging
from pathlib import Path
from typing import Any, Callable, Awaitable

import cv2
import numpy as np

from app.analysis.base import AnalysisModule
from app.config.settings import settings
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)


class FaceDetectModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "face"

    async def run(
        self,
        project_id: str,
        project_data: dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]],
    ) -> bool:
        await progress_callback(5.0, "Initializing face detection model...")
        video_path = self._get_video_path(project_id, project_data)
        if not video_path or not video_path.exists():
            await progress_callback(0.0, "Error: Video file not found for face detection.")
            return False

        duration = project_data["video"]["duration"]
        sample_interval = settings.FACE_SAMPLE_INTERVAL

        try:
            loop = asyncio.get_running_loop()
            detections = await loop.run_in_executor(
                None, self._detect_faces_sync, video_path, duration, sample_interval, project_id,
            )
        except Exception as e:
            logger.error(f"Face detection failed: {e}")
            await progress_callback(0.0, f"Error: Face detection failed: {str(e)}")
            return False

        project_data["analysis"]["faces"] = detections
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, f"Face detection completed. Sampled at {sample_interval}s intervals.")
        return True

    def _get_video_path(self, project_id: str, project_data: dict) -> Path:
        project_dir = StorageManager.get_project_dir(project_id)
        use_proxy = project_data["video"].get("use_proxy", False)
        if use_proxy and project_data["video"].get("proxy_filename"):
            return project_dir / project_data["video"]["proxy_filename"]
        return project_dir / project_data["video"]["filename"]

    def _detect_faces_sync(
        self, video_path: Path, duration: float, sample_interval: float, project_id: str,
    ) -> list[dict]:
        import mediapipe as mp

        mp_face_detection = mp.solutions.face_detection
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            logger.error("Could not open video for face detection.")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        detections = []
        faces_dir = StorageManager.get_project_dir(project_id) / "faces"
        faces_dir.mkdir(parents=True, exist_ok=True)

        with mp_face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.5) as face_detector:
            sample_frame_interval = max(1, int(sample_interval * fps))
            for frame_idx in range(0, total_frames, sample_frame_interval):
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                success, frame = cap.read()
                if not success or frame is None:
                    continue

                timestamp = round(frame_idx / fps, 2)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = face_detector.process(rgb)

                face_list = []
                if results.detections:
                    h, w = frame.shape[:2]
                    for det in results.detections:
                        bbox = det.location_data.relative_bounding_box
                        abs_bbox = {
                            "x": int(bbox.xmin * w),
                            "y": int(bbox.ymin * h),
                            "w": int(bbox.width * w),
                            "h": int(bbox.height * h),
                        }
                        landmarks_list = []
                        if det.location_data.relative_keypoints:
                            for kp in det.location_data.relative_keypoints:
                                landmarks_list.append({
                                    "x": round(kp.x, 4),
                                    "y": round(kp.y, 4),
                                    "z": 0.0,
                                })
                        face_list.append({
                            "bbox": abs_bbox,
                            "landmarks": landmarks_list,
                            "confidence": round(det.score[0], 4),
                        })

                        face_img = frame[
                            max(0, abs_bbox["y"]):min(h, abs_bbox["y"] + abs_bbox["h"]),
                            max(0, abs_bbox["x"]):min(w, abs_bbox["x"] + abs_bbox["w"]),
                        ]
                        if face_img.size > 0:
                            face_thumb_path = faces_dir / f"face_{frame_idx}_{len(face_list)}.jpg"
                            cv2.imwrite(str(face_thumb_path), face_img)

                detections.append({
                    "timestamp": timestamp,
                    "count": len(face_list),
                    "faces": face_list,
                })

        cap.release()
        return detections