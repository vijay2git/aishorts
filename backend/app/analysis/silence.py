import logging
import wave
from pathlib import Path
from typing import Any, Callable, Awaitable

import numpy as np

from app.analysis.base import AnalysisModule
from app.config.settings import settings
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)


class SilenceDetectModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "silence"

    async def run(
        self,
        project_id: str,
        project_data: dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]],
    ) -> bool:
        await progress_callback(5.0, "Analyzing audio for silence regions...")
        project_dir = StorageManager.get_project_dir(project_id)
        audio_path = project_dir / "audio.wav"

        if not audio_path.exists():
            await progress_callback(0.0, "Error: Audio file not found. Cannot detect silence.")
            return False

        if not project_data["video"].get("has_audio", True):
            project_data["analysis"]["silence"] = []
            StorageManager.save_project_data(project_id, project_data)
            await progress_callback(100.0, "No audio track. Skipping silence detection.")
            return True

        try:
            silent_regions = await self._detect_silence(
                audio_path,
                threshold=settings.SILENCE_THRESHOLD,
                min_duration=settings.SILENCE_MIN_DURATION,
            )
        except Exception as e:
            logger.error(f"Silence detection failed: {e}")
            await progress_callback(0.0, f"Error: Silence detection failed: {str(e)}")
            return False

        project_data["analysis"]["silence"] = silent_regions
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, f"Detected {len(silent_regions)} silent regions.")
        return True

    async def _detect_silence(
        self, audio_path: Path, threshold: float = 0.02, min_duration: float = 0.5,
    ) -> list[dict]:
        import asyncio
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self._detect_silence_sync, audio_path, threshold, min_duration,
        )

    @staticmethod
    def _detect_silence_sync(
        audio_path: Path, threshold: float, min_duration: float,
    ) -> list[dict]:
        with wave.open(str(audio_path), "rb") as w:
            framerate = w.getframerate()
            n_frames = w.getnframes()
            raw = w.readframes(n_frames)
            data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

        window_size = int(framerate * 0.05)
        step = window_size // 2
        if len(data) < window_size:
            return []

        is_silent = []
        for start in range(0, len(data) - window_size + 1, step):
            chunk = data[start:start + window_size]
            rms = float(np.sqrt(np.mean(chunk ** 2)))
            is_silent.append(rms < threshold)

        regions = []
        in_silence = False
        silence_start = 0.0
        time_per_step = step / framerate

        for i, silent in enumerate(is_silent):
            time_sec = i * time_per_step
            if silent and not in_silence:
                silence_start = time_sec
                in_silence = True
            elif not silent and in_silence:
                silence_end = time_sec
                duration = silence_end - silence_start
                if duration >= min_duration:
                    regions.append({
                        "start": round(silence_start, 2),
                        "end": round(silence_end, 2),
                        "duration": round(duration, 2),
                    })
                in_silence = False

        if in_silence:
            silence_end = len(is_silent) * time_per_step
            duration = silence_end - silence_start
            if duration >= min_duration:
                regions.append({
                    "start": round(silence_start, 2),
                    "end": round(silence_end, 2),
                    "duration": round(duration, 2),
                })

        return regions