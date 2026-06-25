from app.analysis.base import AnalysisModule
from typing import Dict, Any, Callable, Awaitable

class ChapterGeneratorModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "chapters"

    async def run(
        self,
        project_id: str,
        project_data: dict,
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        # Placeholder: no chapter generation implemented
        await progress_callback(0.0, "Chapter generation skipped (not implemented).")
        return True
