import json
import os
import time
import google.generativeai as genai
from dataclasses import dataclass
from typing import Optional

@dataclass
class StageResult:
    success: bool
    error: Optional[Exception] = None

async def run_virality(ctx) -> StageResult:
    transcript_path = ctx.artifacts.get("transcript")
    if not transcript_path:
        return StageResult(success=False, error=ValueError("transcript missing"))
        
    target_duration_str = ctx.config.get("duration", "<30s")
    if target_duration_str == "30-60s":
        target_len = 45.0
    elif target_duration_str == "60-90s":
        target_len = 75.0
    else:
        target_len = 20.0
        
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        from app.config.settings import settings
        api_key = settings.GEMINI_API_KEY
        
    if not api_key:
        _use_mock(ctx, target_len)
        return StageResult(success=True)
        
    try:
        from app.config.settings import settings
        with open(transcript_path, "r") as f:
            transcript_data = json.load(f)
            
        text = " ".join([w["word"] for w in transcript_data])
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(settings.LLM_MODEL)
        prompt = (
            f"Find 2 viral hook segments from this transcript. "
            f"Each segment must be exactly {int(target_len)} seconds long. "
            f"Return ONLY a JSON array (no markdown) with fields: start_time, end_time, viral_score (0-100), justification.\n\n"
            f"Transcript:\n{text}"
        )
        
        # Retry up to 4 times with exponential backoff on 429
        response = None
        last_err = None
        for attempt in range(4):
            try:
                response = model.generate_content(prompt)
                break
            except Exception as e:
                last_err = e
                err_str = str(e)
                if "429" in err_str or "quota" in err_str.lower() or "rate" in err_str.lower():
                    wait = 15 * (2 ** attempt)  # 15s, 30s, 60s, 120s
                    print(f"[virality] 429 rate limit hit, retrying in {wait}s (attempt {attempt+1}/4)...")
                    time.sleep(wait)
                    continue
                # Non-429 error — don't retry
                raise
        
        if response is None:
            # All retries exhausted — gracefully fall back to mock hooks
            print(f"[virality] All retries exhausted ({last_err}), falling back to mock hooks")
            _use_mock(ctx, target_len)
            return StageResult(success=True)
        
        content = response.text
        # Strip markdown code fences if present
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
            
        try:
            hooks = json.loads(content.strip())
        except Exception:
            hooks = [{"start_time": 0.0, "end_time": target_len, "viral_score": 80, "justification": "Fallback hook"}]
            
        ctx.artifacts["hooks"] = hooks
        return StageResult(success=True)
    except Exception as e:
        return StageResult(success=False, error=RuntimeError(str(e)))

def _use_mock(ctx, target_len: float):
    mock_hooks = [
        {"start_time": 0.0, "end_time": target_len, "viral_score": 95, "justification": "Mock hook 1"},
        {"start_time": target_len + 5.0, "end_time": target_len * 2 + 5.0, "viral_score": 88, "justification": "Mock hook 2"},
    ]
    ctx.artifacts["hooks"] = mock_hooks

