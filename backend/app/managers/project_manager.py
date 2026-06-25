import json
import logging
import shutil
import uuid
from pathlib import Path
from typing import Optional

from app.config.settings import settings
from app.schemas.project import ProjectSchema, VideoMetadata, AnalysisResults, ExportConfig
from app.schemas.timeline import Timeline

logger = logging.getLogger(__name__)

class ProjectManager:
    @staticmethod
    def get_project_dir(project_id: str) -> Path:
        return settings.PROJECTS_DIR / project_id

    @classmethod
    def create_project(cls, project_name: str) -> ProjectSchema:
        """Creates folder structure and default project.json for a new project."""
        # Use UUIDv7 if available, fallback to v4.
        try:
            # We can use uuid_utils if we had it, but standard uuid doesn't have uuid7 yet
            # Let's import uuid_utils if available, else standard uuid.
            import uuid_utils
            project_id = str(uuid_utils.uuid7())
        except ImportError:
            project_id = str(uuid.uuid4())
            
        project_dir = cls.get_project_dir(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)
        
        project = ProjectSchema(
            id=project_id,
            name=project_name,
            video=VideoMetadata(),
            analysis=AnalysisResults(),
            timeline=Timeline(id="timeline_default"),
            export=ExportConfig()
        )
        
        cls.save_project(project_id, project)
        return project

    @classmethod
    def load_project(cls, project_id: str) -> Optional[ProjectSchema]:
        """Loads and parses project.json from disk."""
        project_json_path = cls.get_project_dir(project_id) / "project.json"
        if not project_json_path.exists():
            return None
        try:
            with open(project_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return ProjectSchema(**data)
        except Exception as e:
            logger.error(f"Failed to load project {project_id}: {e}")
            return None

    @classmethod
    def save_project(cls, project_id: str, project: ProjectSchema) -> bool:
        """Saves project data atomically to project.json."""
        project_json_path = cls.get_project_dir(project_id) / "project.json"
        temp_path = project_json_path.with_suffix(".tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(project.model_dump_json(indent=2))
            temp_path.replace(project_json_path)
            return True
        except Exception as e:
            logger.error(f"Failed to save project {project_id}: {e}")
            if temp_path.exists():
                temp_path.unlink()
            return False

    @classmethod
    def delete_project(cls, project_id: str) -> bool:
        """Completely removes project directory."""
        project_dir = cls.get_project_dir(project_id)
        if project_dir.exists():
            try:
                shutil.rmtree(project_dir)
                return True
            except Exception as e:
                logger.error(f"Failed to delete project {project_id}: {e}")
                return False
        return False
