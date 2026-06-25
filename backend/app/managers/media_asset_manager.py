import shutil
import logging
from pathlib import Path
from fastapi import UploadFile, HTTPException
from app.config.settings import settings
from app.managers.project_manager import ProjectManager

logger = logging.getLogger(__name__)

class MediaAssetManager:
    SUPPORTED_MIME_TYPES = ["video/mp4", "video/quicktime", "video/x-msvideo", "video/x-matroska"]
    SUPPORTED_EXTENSIONS = [".mp4", ".mov", ".avi", ".mkv"]

    @classmethod
    def create_media_directories(cls, project_id: str):
        project_dir = ProjectManager.get_project_dir(project_id)
        (project_dir / "media").mkdir(parents=True, exist_ok=True)
        (project_dir / "temp").mkdir(parents=True, exist_ok=True)
        (project_dir / "thumbnails").mkdir(parents=True, exist_ok=True)
        (project_dir / "frames").mkdir(parents=True, exist_ok=True)

    @classmethod
    async def store_original_video(cls, project_id: str, file: UploadFile) -> str:
        project_dir = ProjectManager.get_project_dir(project_id)
        media_dir = project_dir / "media"
        media_dir.mkdir(parents=True, exist_ok=True)
        
        # Validate extension
        ext = Path(file.filename).suffix.lower()
        if ext not in cls.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file extension: {ext}")

        # Validate MIME type
        if file.content_type not in cls.SUPPORTED_MIME_TYPES:
            raise ValueError(f"Unsupported MIME type: {file.content_type}")
            
        filename = f"original{ext}"
        filepath = media_dir / filename
        
        # We can also check upload size here, but FastAPI does it best via middleware or checking file size
        # We will stream and check size
        max_size_bytes = getattr(settings, "MAX_UPLOAD_SIZE_MB", 500) * 1024 * 1024
        
        bytes_written = 0
        with open(filepath, "wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                bytes_written += len(chunk)
                if bytes_written > max_size_bytes:
                    filepath.unlink(missing_ok=True)
                    raise ValueError(f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB")
                buffer.write(chunk)
                
        # reset file pointer just in case
        await file.seek(0)
            
        return str(filepath)

    @classmethod
    def get_original_video(cls, project_id: str) -> Path:
        media_dir = ProjectManager.get_project_dir(project_id) / "media"
        for ext in cls.SUPPORTED_EXTENSIONS:
            filepath = media_dir / f"original{ext}"
            if filepath.exists():
                return filepath
        return None

    @classmethod
    def cleanup_helpers(cls, project_id: str):
        temp_dir = ProjectManager.get_project_dir(project_id) / "temp"
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
            temp_dir.mkdir(parents=True, exist_ok=True)
