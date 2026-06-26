import json
from faster_whisper import WhisperModel
from dataclasses import dataclass
from typing import Optional

@dataclass
class StageResult:
    success: bool
    error: Optional[Exception] = None

async def run_transcribe(ctx) -> StageResult:
    # Use audio-only file (downloaded first) — much faster than processing full video
    video_path = ctx.artifacts.get("audio") or ctx.artifacts.get("raw_video")
    if not video_path:
        return StageResult(success=False, error=ValueError("audio/raw_video missing"))
        
    try:
        model = WhisperModel("tiny", device="cpu", compute_type="int8", cpu_threads=8)
        segments, _ = model.transcribe(
            video_path,
            word_timestamps=True,
            beam_size=1,          # greedy decoding — fastest possible
            best_of=1,            # no sampling
            temperature=0,        # deterministic
            vad_filter=True,      # skip silent sections
            condition_on_previous_text=False,  # no context carry — faster
        )
        
        transcript_data = []
        for segment in segments:
            for word in segment.words:
                transcript_data.append({
                    "word": word.word,
                    "start": word.start,
                    "end": word.end
                })
                
        out_dir = ctx.project_dir / "analysis" / "v1"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "transcript.json"
        
        with open(out_path, "w") as f:
            json.dump(transcript_data, f, indent=2)
            
        ctx.artifacts["transcript"] = str(out_path)
        return StageResult(success=True)
    except Exception as e:
        return StageResult(success=False, error=RuntimeError(str(e)))
