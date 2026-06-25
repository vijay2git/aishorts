from abc import ABC, abstractmethod
from typing import Dict, Any, Callable, Awaitable

class AnalysisModule(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Returns the module name (e.g. 'metadata', 'whisper', etc.)."""
        pass

    @abstractmethod
    async def run(
        self,
        project_id: str,
        project_data: Dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        """Runs the analysis step, updates project_data in place, and returns success."""
        pass
