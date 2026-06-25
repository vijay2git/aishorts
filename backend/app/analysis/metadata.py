import json
import logging
import asyncio
from pathlib import Path

from app.config.settings import settings
from app.schemas.project import VideoMetadata

logger = logging.getLogger(__name__)

class MetadataExtractor:
    @staticmethod
    async def extract_metadata(video_path: Path) -> VideoMetadata:
        """
        Extracts metadata using ffprobe and returns a typed VideoMetadata object.
        """
        cmd = [
            settings.FFPROBE_BINARY,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(video_path)
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"ffprobe failed: {stderr.decode()}")
                raise RuntimeError("Failed to extract metadata")

            data = json.loads(stdout.decode())
            
            # Default empty values
            duration = 0.0
            width = 0
            height = 0
            fps = 0.0
            video_codec = ""
            audio_codec = ""
            bitrate = 0
            rotation = 0
            has_audio = False
            
            # Parse streams
            for stream in data.get("streams", []):
                if stream.get("codec_type") == "video":
                    video_codec = stream.get("codec_name", "")
                    width = int(stream.get("width", 0))
                    height = int(stream.get("height", 0))
                    
                    # Parse fps (e.g. "30000/1001" or "30/1")
                    r_frame_rate = stream.get("r_frame_rate", "0/0")
                    if "/" in r_frame_rate:
                        num, den = r_frame_rate.split("/")
                        if den != "0":
                            fps = float(num) / float(den)
                            
                    # Parse duration (might be in format)
                    if "duration" in stream:
                        duration = float(stream["duration"])
                        
                    # Parse rotation from tags
                    tags = stream.get("tags", {})
                    # Rotation might be stored as side data or tags
                    if "rotate" in tags:
                        rotation = int(tags["rotate"])
                    
                    # Parse side data for rotation in newer ffmpeg versions
                    for side_data in stream.get("side_data_list", []):
                        if side_data.get("side_data_type") == "Display Matrix":
                            rot = side_data.get("rotation", 0)
                            # the rotation value is often -90 or 90
                            if rot:
                                rotation = int(float(rot))

                elif stream.get("codec_type") == "audio":
                    has_audio = True
                    audio_codec = stream.get("codec_name", "")

            # Parse format
            fmt = data.get("format", {})
            if "duration" in fmt and duration == 0.0:
                duration = float(fmt["duration"])
            
            if "bit_rate" in fmt:
                bitrate = int(fmt["bit_rate"])
                
            file_size = int(fmt.get("size", 0)) if "size" in fmt else video_path.stat().st_size
            
            metadata = VideoMetadata(
                filename=video_path.name,
                duration=duration,
                width=width,
                height=height,
                fps=fps,
                bitrate=bitrate,
                has_audio=has_audio,
                video_codec=video_codec,
                audio_codec=audio_codec,
                rotation=rotation,
                file_size=file_size
            )
            return metadata

        except Exception as e:
            logger.error(f"Error extracting metadata from {video_path}: {e}")
            raise
