import subprocess
from dataclasses import dataclass
from typing import Optional

@dataclass
class StageResult:
    success: bool
    error: Optional[Exception] = None

async def run_crop(ctx) -> StageResult:
    video_path = ctx.artifacts.get("raw_video")
    hooks = ctx.artifacts.get("hooks")
    
    if not video_path or not hooks:
        return StageResult(success=False, error=ValueError("Missing video or hooks"))
        
    out_dir = ctx.project_dir / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    
    cropped_paths = []
    try:
        for i, hook in enumerate(hooks):
            start = hook.get("start_time", 0.0)
            end = hook.get("end_time", 10.0)
            
            out_path = out_dir / f"clip_{i}.mp4"
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            
            cmd = [
                ffmpeg_exe, "-y",
                "-ss", str(start),
                "-i", str(video_path),
                "-t", str(end - start),
                "-vf", "crop=ih*9/16:ih",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                "-c:a", "copy",
                str(out_path)
            ]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            cropped_paths.append(str(out_path))
            
        ctx.artifacts["cropped_videos"] = cropped_paths
        return StageResult(success=True)
    except Exception as e:
        return StageResult(success=False, error=RuntimeError(str(e)))
