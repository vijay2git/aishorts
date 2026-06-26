import subprocess
import glob
import os
import asyncio
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

@dataclass
class StageResult:
    success: bool
    error: Optional[Exception] = None

async def run_download(ctx) -> StageResult:
    """Downloads audio-only ASAP for transcription, full video in parallel."""
    url = ctx.config.get("youtube_url")
    if not url:
        return StageResult(success=False, error=ValueError("youtube_url missing from context config"))
    
    out_dir = ctx.project_dir / "media"
    out_dir.mkdir(parents=True, exist_ok=True)
    
    import imageio_ffmpeg
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    audio_path = out_dir / "audio.m4a"
    video_path = out_dir / "raw_video.mp4"

    # Download audio-only first (tiny file, done in seconds) so transcription can start immediately
    audio_cmd = [
        "yt-dlp",
        "-f", "bestaudio[ext=m4a]/bestaudio",
        "-o", str(audio_path),
        "--no-playlist",
        url
    ]

    # Download video-only (no audio) in parallel with transcription
    video_tmp = out_dir / "video_only.mp4"
    video_cmd = [
        "yt-dlp",
        "-f", "bestvideo[height<=720][ext=mp4]/bestvideo[height<=720]",
        "-o", str(video_tmp),
        "--no-playlist",
        url
    ]

    try:
        loop = asyncio.get_event_loop()

        # Download audio first (blocks briefly — it's small)
        await loop.run_in_executor(None, lambda: subprocess.run(audio_cmd, check=True, capture_output=True, text=True))
        ctx.artifacts["audio"] = str(audio_path)

        # Kick off video-only download in background (non-blocking)
        ctx.artifacts["video_download_future"] = loop.run_in_executor(
            None, lambda: subprocess.run(video_cmd, check=True, capture_output=True, text=True)
        )
        ctx.artifacts["video_tmp"] = str(video_tmp)
        ctx.artifacts["ffmpeg_exe"] = ffmpeg_exe
        ctx.artifacts["raw_video"] = str(video_path)  # final merged path

        return StageResult(success=True)
    except subprocess.CalledProcessError as e:
        return StageResult(success=False, error=RuntimeError(f"yt-dlp failed: {e.stderr}"))


async def wait_for_video_and_merge(ctx) -> StageResult:
    """Called after transcription — waits for video download to finish and merges audio+video."""
    future = ctx.artifacts.get("video_download_future")
    video_tmp = ctx.artifacts.get("video_tmp")
    audio_path = ctx.artifacts.get("audio")
    ffmpeg_exe = ctx.artifacts.get("ffmpeg_exe")
    out_path = ctx.artifacts.get("raw_video")

    try:
        if future:
            await future  # wait for background video download

        # Merge video + audio
        merge_cmd = [
            ffmpeg_exe, "-y",
            "-i", video_tmp,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "copy",
            out_path
        ]
        subprocess.run(merge_cmd, check=True, capture_output=True, text=True)
        return StageResult(success=True)
    except Exception as e:
        return StageResult(success=False, error=RuntimeError(str(e)))
