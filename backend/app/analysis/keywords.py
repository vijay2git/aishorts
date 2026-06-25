from app.analysis.base import AnalysisModule
from typing import Dict, Any, Callable, Awaitable

class KeywordGeneratorModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "keywords"

    async def run(
        self,
        project_id: str,
        project_data: dict,
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        # Placeholder: no keyword extraction implemented
        await progress_callback(0.0, "Keyword extraction skipped (not implemented).")
        return True
