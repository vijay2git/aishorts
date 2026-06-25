import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from app.config.settings import settings

logger = logging.getLogger(__name__)

class StorageManager:
    @staticmethod
    def get_project_dir(project_id: str) -> Path:
        """Returns the project's absolute directory path."""
        project_dir = settings.PROJECTS_DIR / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        return project_dir

    @staticmethod
    def get_project_file_path(project_id: str, filename: str) -> Path:
        """Returns path to a specific file inside the project directory."""
        return StorageManager.get_project_dir(project_id) / filename

    @staticmethod
    def project_exists(project_id: str) -> bool:
        """Checks if a project directory exists and contains project.json."""
        project_dir = settings.PROJECTS_DIR / project_id
        return project_dir.exists() and (project_dir / "project.json").exists()

    @classmethod
    def load_project_data(cls, project_id: str) -> Optional[Dict[str, Any]]:
        """Loads and parses project.json from disk."""
        project_json_path = cls.get_project_file_path(project_id, "project.json")
        if not project_json_path.exists():
            return None
        try:
            with open(project_json_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load project.json for {project_id}: {e}")
            return None

    @classmethod
    def save_project_data(cls, project_id: str, data: Dict[str, Any]) -> bool:
        """Saves project data atomically to project.json."""
        project_json_path = cls.get_project_file_path(project_id, "project.json")
        temp_path = project_json_path.with_suffix(".tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            temp_path.replace(project_json_path)
            return True
        except Exception as e:
            logger.error(f"Failed to save project.json for {project_id}: {e}")
            if temp_path.exists():
                temp_path.unlink()
            return False

    @classmethod
    def create_empty_project(cls, project_id: str, project_name: str, video_filename: str) -> Dict[str, Any]:
        """Creates folder structure and default project.json for a new project."""
        project_dir = cls.get_project_dir(project_id)
        
        # Subdirectories for visual/audio assets
        (project_dir / "thumbnails").mkdir(parents=True, exist_ok=True)
        (project_dir / "frames").mkdir(parents=True, exist_ok=True)
        
        # Default project.json schema
        project_data = {
            "id": project_id,
            "name": project_name,
            "video": {
                "filename": video_filename,
                "duration": 0.0,
                "width": 0,
                "height": 0,
                "fps": 0.0,
                "bitrate": 0,
                "has_audio": True,
                "use_proxy": False,
                "proxy_filename": ""
            },
            "analysis": {
                "transcript": [],
                "captions": [],
                "hooks": [],
                "chapters": [],
                "keywords": [],
                "faces": [],
                "silence": []
            },
            "timeline": {
                "id": "timeline_default",
                "aspect_ratio": "16:9",
                "tracks": {
                    "media": [],
                    "captions": [],
                    "transcript": [],
                    "ai_suggestions": [],
                    "effects": [],
                    "audio": [],
                    "markers": []
                },
                "styles": {
                    "preset": "TikTok",
                    "font_name": "Arial",
                    "font_size": 40,
                    "primary_color": "#FFFFFF",
                    "outline_color": "#000000",
                    "active_word_color": "#FFFF00",
                    "uppercase": True,
                    "animations_enabled": True
                }
            },
            "export": {
                "preset": "TikTok",
                "bitrate_kbps": 8000,
                "fps": 30
            }
        }
        
        cls.save_project_data(project_id, project_data)
        return project_data
