import asyncio
import json
import logging
import math
import subprocess
import wave
from pathlib import Path
from typing import Dict, Any, Callable, Awaitable, Optional
import cv2
import numpy as np

from app.analysis.base import AnalysisModule
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)

class IngestionModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "ingestion"

    async def run(
        self,
        project_id: str,
        project_data: Dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        await progress_callback(5.0, "Extracting video metadata...")
        project_dir = StorageManager.get_project_dir(project_id)
        video_filename = project_data["video"]["filename"]
        video_path = project_dir / video_filename

        if not video_path.exists():
            await progress_callback(0.0, f"Error: Original video file {video_filename} not found.")
            return False

        # 1. Extract Metadata using ffprobe
        metadata = self._extract_metadata(video_path)
        if not metadata:
            await progress_callback(0.0, "Error: Failed to extract video metadata.")
            return False

        # Update project data video properties
        project_data["video"]["duration"] = metadata["duration"]
        project_data["video"]["width"] = metadata["width"]
        project_data["video"]["height"] = metadata["height"]
        project_data["video"]["fps"] = metadata["fps"]
        project_data["video"]["bitrate"] = metadata["bitrate"]

        await progress_callback(15.0, "Checking proxy settings...")
        # 2. Check Proxy Requirement
        # If resolution > 1080p OR duration > 20 mins (1200 seconds), create proxy
        use_proxy = (metadata["width"] > 1920 or metadata["height"] > 1080) or (metadata["duration"] > 1200)
        project_data["video"]["use_proxy"] = use_proxy

        if use_proxy:
            proxy_filename = "proxy.mp4"
            proxy_path = project_dir / proxy_filename
            project_data["video"]["proxy_filename"] = proxy_filename
            
            if not proxy_path.exists():
                await progress_callback(20.0, "Generating lightweight proxy video (this may take a minute)...")
                success = await self._generate_proxy(video_path, proxy_path)
                if not success:
                    logger.warning("Proxy generation failed, falling back to original video.")
                    project_data["video"]["use_proxy"] = False
                    project_data["video"]["proxy_filename"] = ""
            else:
                logger.info("Proxy file already exists. Skipping proxy generation.")
        else:
            project_data["video"]["use_proxy"] = False
            project_data["video"]["proxy_filename"] = ""

        # 3. Extract Audio as WAV (16kHz, mono, 16-bit PCM)
        await progress_callback(40.0, "Extracting audio track...")
        audio_filename = "audio.wav"
        audio_path = project_dir / audio_filename
        has_audio = True
        
        if not audio_path.exists():
            has_audio = await self._extract_audio(video_path, audio_path)
            project_data["video"]["has_audio"] = has_audio
        else:
            logger.info("Audio track already exists. Skipping audio extraction.")

        # 4. Generate Waveform Peaks
        if has_audio and audio_path.exists():
            await progress_callback(60.0, "Generating audio waveform peaks...")
            try:
                peaks = self._generate_waveform_peaks(audio_path, num_peaks=1000)
                project_data["analysis"]["silence"] = []  # Initialize silence list
                project_data["analysis"]["waveform"] = peaks
            except Exception as e:
                logger.error(f"Failed to generate waveform: {e}")
                project_data["analysis"]["waveform"] = []
        else:
            project_data["video"]["has_audio"] = False
            project_data["analysis"]["waveform"] = []

        # 5. Extract Thumbnails spread evenly
        await progress_callback(80.0, "Generating video thumbnails...")
        try:
            await self._generate_thumbnails(video_path, project_dir / "thumbnails", duration=metadata["duration"])
        except Exception as e:
            logger.error(f"Failed to generate thumbnails: {e}")

        # Set up a skeleton timeline if none exists
        if not project_data["timeline"]["tracks"]["media"]:
            project_data["timeline"]["tracks"]["media"] = [
                {
                    "id": "main_video_clip",
                    "source_start": 0.0,
                    "source_end": metadata["duration"],
                    "timeline_start": 0.0,
                    "timeline_end": metadata["duration"],
                    "crop": {
                        "x_offset": 0.0,
                        "y_offset": 0.0,
                        "width": float(metadata["width"]),
                        "height": float(metadata["height"])
                    }
                }
            ]

        # Save project data
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, "Ingestion and preprocessing completed successfully.")
        return True

    def _extract_metadata(self, video_path: Path) -> Optional[Dict[str, Any]]:
        """Invokes ffprobe to extract essential video attributes."""
        try:
            cmd = [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,duration,bit_rate",
                "-of", "json", str(video_path)
            ]
            # Use subprocess run with a timeout
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
            data = json.loads(res.stdout)
            
            if "streams" not in data or len(data["streams"]) == 0:
                return None
                
            stream = data["streams"][0]
            width = int(stream["width"])
            height = int(stream["height"])
            
            # FPS Parsing (e.g. "30000/1001" or "30")
            fps_parts = stream["r_frame_rate"].split('/')
            if len(fps_parts) == 2:
                fps = float(fps_parts[0]) / float(fps_parts[1]) if float(fps_parts[1]) != 0 else 30.0
            else:
                fps = float(fps_parts[0]) if fps_parts[0] else 30.0

            # Duration Parsing (sometimes ffprobe returns it, sometimes we check format)
            duration = float(stream.get("duration", 0.0))
            if duration == 0.0:
                # Fallback to format duration
                cmd_fmt = [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration,bit_rate",
                    "-of", "json", str(video_path)
                ]
                res_fmt = subprocess.run(cmd_fmt, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
                data_fmt = json.loads(res_fmt.stdout)
                duration = float(data_fmt.get("format", {}).get("duration", 0.0))
                bitrate = int(data_fmt.get("format", {}).get("bit_rate", 0))
            else:
                bitrate = int(stream.get("bit_rate", 0))

            return {
                "width": width,
                "height": height,
                "fps": round(fps, 3),
                "duration": round(duration, 3),
                "bitrate": bitrate
            }
        except Exception as e:
            logger.error(f"ffprobe metadata extraction failed: {e}")
            return None

    async def _generate_proxy(self, video_path: Path, proxy_path: Path) -> bool:
        """Invokes ffmpeg to generate a lightweight 720p H.264 video proxy."""
        try:
            # -preset fast -g 30 (closed GOP for fast seeking) -crf 23 -vf scale=-2:720
            cmd = [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vf", "scale=-2:720",
                "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                "-g", "30", "-c:a", "aac", "-b:a", "128k",
                str(proxy_path)
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            _, stderr = await proc.communicate()
            if proc.returncode != 0:
                logger.error(f"FFmpeg proxy generation error: {stderr.decode()}")
                return False
            return True
        except Exception as e:
            logger.error(f"Proxy generation exception: {e}")
            return False

    async def _extract_audio(self, video_path: Path, audio_path: Path) -> bool:
        """Extracts audio channel as 16kHz mono WAV PCM."""
        try:
            cmd = [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
                str(audio_path)
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            _, stderr = await proc.communicate()
            if proc.returncode != 0:
                logger.warning(f"FFmpeg audio extraction error (perhaps video has no audio): {stderr.decode()}")
                # Generate silence fallback wav
                return await self._generate_silence_wav(audio_path, duration=5.0)
            return True
        except Exception as e:
            logger.error(f"Audio extraction exception: {e}")
            return False

    async def _generate_silence_wav(self, audio_path: Path, duration: float) -> bool:
        """Generates a dummy silence wav file if video has no audio."""
        try:
            cmd = [
                "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=16000:cl=mono",
                "-t", str(duration), "-acodec", "pcm_s16le", str(audio_path)
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.wait()
            return False # Indicates no actual video audio stream was found
        except Exception as e:
            logger.error(f"Failed to generate silence wav: {e}")
            return False

    def _generate_waveform_peaks(self, wav_path: Path, num_peaks: int = 1000) -> list:
        """Downsamples WAV audio to a list of floating point peaks between 0.0 and 1.0."""
        try:
            with wave.open(str(wav_path), 'rb') as w:
                n_frames = w.getnframes()
                if n_frames == 0:
                    return []
                # Read raw frames
                raw_data = w.readframes(n_frames)
                # Convert to numpy int16 array
                data = np.frombuffer(raw_data, dtype=np.int16)
                if len(data) == 0:
                    return []
                
                # Take absolute values
                abs_data = np.abs(data)
                
                # Chunk size calculation
                chunk_size = max(1, len(abs_data) // num_peaks)
                
                peaks = []
                for i in range(num_peaks):
                    chunk = abs_data[i * chunk_size : (i + 1) * chunk_size]
                    if len(chunk) > 0:
                        # Max peak normalized to float between 0.0 and 1.0 (int16 limit is 32768)
                        peak = float(np.max(chunk)) / 32768.0
                        peaks.append(round(peak, 4))
                    else:
                        peaks.append(0.0)
                
                # Max scale normalization so visual waveform stretches nicely
                max_peak = max(peaks) if peaks else 0
                if max_peak > 0:
                    peaks = [round(p / max_peak, 4) for p in peaks]
                    
                return peaks
        except Exception as e:
            logger.error(f"Waveform peak generation error: {e}")
            return []

    async def _generate_thumbnails(self, video_path: Path, thumbnail_dir: Path, duration: float) -> None:
        """Extracts 24 evenly spread thumbnail frames using OpenCV."""
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            logger.error("Could not open video file to generate thumbnails.")
            return

        num_thumbnails = 24
        interval = duration / num_thumbnails
        fps = cap.get(cv2.CAP_PROP_FPS)

        for i in range(num_thumbnails):
            time_sec = i * interval
            frame_num = int(time_sec * fps)
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            
            success, frame = cap.read()
            if success and frame is not None:
                # Resize to standard timeline thumbnail size, e.g. height 90px
                h, w = frame.shape[:2]
                target_h = 90
                target_w = int(w * (target_h / h))
                resized = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_AREA)
                
                out_path = thumbnail_dir / f"thumb_{i}.jpg"
                cv2.imwrite(str(out_path), resized)
            else:
                logger.warning(f"Failed to extract frame at time {time_sec}s (frame: {frame_num})")

        cap.release()
