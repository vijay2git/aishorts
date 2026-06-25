import logging
import asyncio
from pathlib import Path
from app.config.settings import settings
from app.schemas.project import Thumbnail

logger = logging.getLogger(__name__)

class ThumbnailGenerator:
    @staticmethod
    async def generate_thumbnails(video_path: Path, output_dir: Path, duration: float, interval: int = 5) -> list[Thumbnail]:
        """
        Extracts frames using ffmpeg at a specific interval.
        If the video is shorter than the interval, one thumbnail is taken at t=0.
        Returns a list of Thumbnail models containing the timestamp and filename.
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # Clamp the interval so we always produce at least one frame
        effective_interval = min(interval, max(1, int(duration)))
        fps = 1.0 / float(effective_interval)

        output_pattern = str(output_dir / "thumb_%04d.jpg")

        cmd = [
            settings.FFMPEG_BINARY,
            "-y",
            "-i", str(video_path),
            "-vf", f"fps={fps}",
            "-q:v", "2",
            "-strict", "unofficial",
            output_pattern
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"ffmpeg thumbnail generation failed: {stderr.decode()}")
                raise RuntimeError("Failed to generate thumbnails")

            # Collect generated thumbnails and map them to their timestamps
            thumbnails = []
            files = sorted(list(output_dir.glob("thumb_*.jpg")))

            for index, file_path in enumerate(files):
                time_sec = float(index * effective_interval)
                if time_sec > duration:
                    time_sec = duration
                thumbnails.append(Thumbnail(time=time_sec, file=file_path.name))

            return thumbnails

        except Exception as e:
            logger.error(f"Error generating thumbnails for {video_path}: {e}")
            raise

class AudioExtractor:
    @staticmethod
    async def extract_audio(video_path: Path, output_path: Path) -> str:
        """
        Extracts audio as a 16kHz mono WAV PCM file.
        Returns the filename of the output.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        cmd = [
            settings.FFMPEG_BINARY,
            "-y",
            "-i", str(video_path),
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            str(output_path)
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                # Sometimes videos have no audio track, check stderr
                stderr_output = stderr.decode()
                if "does not contain any stream" in stderr_output or "Output file is empty" in stderr_output:
                    logger.warning(f"No audio stream found in {video_path}")
                    return ""
                logger.error(f"ffmpeg audio extraction failed: {stderr_output}")
                raise RuntimeError("Failed to extract audio")
                
            return output_path.name

        except Exception as e:
            logger.error(f"Error extracting audio from {video_path}: {e}")
            raise
