import logging
from typing import Any, Callable, Awaitable

from app.analysis.base import AnalysisModule
from app.analysis.llm import LLMClient
from app.schemas.analysis import HookSuggestion
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)


class HookGeneratorModule(AnalysisModule):
    def __init__(self):
        self._llm = LLMClient()

    @property
    def name(self) -> str:
        return "hooks"

    async def run(
        self,
        project_id: str,
        project_data: dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]],
    ) -> bool:
        await progress_callback(5.0, "Generating AI attention hooks...")

        transcript = project_data["analysis"].get("transcript", [])
        if not transcript:
            project_data["analysis"]["hooks"] = []
            StorageManager.save_project_data(project_id, project_data)
            await progress_callback(100.0, "No transcript available. Skipping hook generation.")
            return True

        full_text = " ".join(seg["text"] for seg in transcript[:20])
        if len(full_text) > 3000:
            full_text = full_text[:3000]

        prompt = (
            "You are a social media video editor. Given the following transcript from the start of a video, "
            "generate 5-10 attention-grabbing opening hooks (under 15 words each) that would make viewers "
            "want to keep watching. Return a JSON object with a single key 'hooks' containing an array of "
            "objects, each with fields 'text' (string), 'score' (float 0-1), and 'type' (string, one of: "
            "'question', 'statistic', 'story', 'controversial', 'curiosity')."
            f"\n\nTranscript:\n{full_text}"
        )

        result = await self._llm.generate(prompt, HookSuggestion)
        if result is None:
            project_data["analysis"]["hooks"] = []
            StorageManager.save_project_data(project_id, project_data)
            await progress_callback(100.0, "Hook generation skipped (no API key or LLM error).")
            return True

        hooks = result.get("hooks", [])
        project_data["analysis"]["hooks"] = hooks
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, f"Generated {len(hooks)} hooks.")
        return True