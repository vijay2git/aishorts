import os
from pathlib import Path
from typing import List, Callable, Any

from app.managers.project_manager import ProjectManager
from app.schemas.project import ProjectSchema, PipelineInfo

class PipelineContext:
    """Holds state for the preprocessing pipeline execution.

    Attributes:
        project_id: Identifier of the project.
        project: Loaded ProjectSchema instance.
        version: Current version counter for analysis artifacts.
    """
    def __init__(self, project_id: str):
        self.project_id = project_id
        # Base project directory
        self.project_dir = ProjectManager.get_project_dir(project_id)
        # Load project
        self.project: ProjectSchema = ProjectManager.load_project(project_id)
        if not self.project:
            raise ValueError(f"Project {project_id} not found")
        # Determine next version
        self.version = self._determine_next_version()
        # Ensure analysis and version dirs exist
        self._analysis_dir().mkdir(parents=True, exist_ok=True)
        self._version_dir().mkdir(parents=True, exist_ok=True)
        # Initialise pipeline info if missing
        if not hasattr(self.project, "pipeline") or self.project.pipeline is None:
            self.project.pipeline = PipelineInfo()
        # Set initial pipeline state
        self._update_pipeline(current_stage="", status="in_progress", completed=[])
        self._save()


    def _analysis_dir(self) -> Path:
        """Base analysis directory (contains version subfolders)."""
        return ProjectManager.get_project_dir(self.project_id) / "analysis"

    def _determine_next_version(self) -> int:
        """Determine the next version folder name (vN).
        Looks for subdirectories named `v<number>` and returns max+1.
        """
        analysis_dir = self._analysis_dir()
        if not analysis_dir.exists():
            return 1
        max_v = 0
        for child in analysis_dir.iterdir():
            if child.is_dir() and child.name.startswith('v'):
                num_part = child.name[1:]
                if num_part.isdigit():
                    max_v = max(max_v, int(num_part))
        return max_v + 1

    def _version_dir(self) -> Path:
        """Path to the current version folder, e.g. analysis/v1"""
        return self._analysis_dir() / f"v{self.version}"

    def versioned_path(self, name: str, ext: str = "json") -> Path:
        """Return path inside the current version folder, e.g. analysis/v1/<name>.json"""
        filename = f"{name}.{ext}"
        return self._version_dir() / filename

    def _update_pipeline(self, *, current_stage: str = None, status: str = None, completed: List[str] = None):
        if current_stage is not None:
            self.project.pipeline.current_stage = current_stage
        if status is not None:
            self.project.pipeline.status = status
        if completed is not None:
            self.project.pipeline.completed = completed

    def _save(self):
        ProjectManager.save_project(self.project_id, self.project)

    def advance_stage(self, stage_name: str, completed_stages: List[str]):
        """Update pipeline info after a stage completes and persist."""
        self._update_pipeline(current_stage=stage_name, status="completed", completed=completed_stages)
        self._save()

    def set_in_progress(self, stage_name: str):
        self._update_pipeline(current_stage=stage_name, status="in_progress")
        self._save()

    def mark_failed(self, stage_name: str, error_msg: str):
        self._update_pipeline(current_stage=stage_name, status="failed")
        self._save()

    def manifest_path(self) -> Path:
        """Path to manifest.json inside the current version folder."""
        return self._version_dir() / "manifest.json"

    def write_manifest(self, manifest_obj) -> None:
        """Serialise a pydantic manifest model to JSON.
        The manifest records version, timestamps, settings, and completed stages.
        """
        import json
        with open(self.manifest_path(), "w", encoding="utf-8") as f:
            json.dump(manifest_obj.dict(), f, default=str, indent=2)

class Stage:
    """Base class for a pipeline stage.

    Subclasses must implement async run(context: PipelineContext) -> Any.
    """
    name: str = ""

    async def run(self, context: PipelineContext) -> Any:
        raise NotImplementedError

# Example stage implementations (metadata, thumbnails, audio, waveform, transcript)
# These will be defined in separate modules and imported here for registration.
