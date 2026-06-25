from app.analysis.base import AnalysisModule
from typing import Dict, Any, Callable, Awaitable

class TitleGeneratorModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "title"

    async def run(
        self,
        project_id: str,
        project_data: dict,
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        # Placeholder: no title generation implemented
        await progress_callback(0.0, "Title generation skipped (not implemented).")
        return True
