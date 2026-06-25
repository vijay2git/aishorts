import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set

from pydantic import ValidationError

from ..schemas.media_asset_schema import MediaAsset


class ValidationResult:
    """Simple container for validation outcomes.

    Attributes
    ----------
    is_valid: bool
        Overall validity flag.
    errors: List[str]
        Human‑readable error messages.
    """

    def __init__(self, is_valid: bool, errors: List[str] | None = None):
        self.is_valid = is_valid
        self.errors = errors or []

    def __bool__(self):
        return self.is_valid

    def __repr__(self) -> str:
        return f"ValidationResult(is_valid={self.is_valid}, errors={self.errors})"


class TimelineAssetRegistry:
    """Registry that tracks all media assets used by a project.

    The registry is built from ``project.json`` and the ``media/`` folder. It provides
    CRUD operations, validation, and reference tracking for assets.
    """

    SUPPORTED_TYPES = {"video", "audio", "image", "overlay"}

    def __init__(self, project_root: str):
        """Create a registry for the project located at *project_root*.

        Parameters
        ----------
        project_root: str
            Absolute path to the project's root directory (the folder that contains
            ``project.json`` and the ``media`` sub‑directory).
        """
        self.project_root = Path(project_root).resolve()
        self.assets: Dict[str, MediaAsset] = {}
        # Mapping of asset_id -> set of referencing clip IDs (filled by the builder later)
        self._references: Dict[str, Set[str]] = {}
        self._load_assets()

    # ---------------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------------
    def _load_assets(self) -> None:
        """Populate ``self.assets`` from ``project.json`` and the ``media`` folder.

        The current implementation treats any file inside the ``media`` directory as a
        potential asset. The asset ``type`` is inferred from the file extension.
        """
        # 1. Load assets recorded in project.json if they exist
        project_json_path = self.project_root / "project.json"
        if project_json_path.is_file():
            try:
                import json
                data = json.loads(project_json_path.read_text())
                assets_data = data.get("media_assets", [])
                for entry in assets_data:
                    try:
                        asset = MediaAsset(**entry)
                        self.assets[asset.id] = asset
                        self._references.setdefault(asset.id, set())
                    except ValidationError as ve:
                        # Skip malformed entries – they will be caught by validation later
                        pass
            except Exception:
                # If project.json is malformed we simply ignore it – validation will flag it later
                pass
        # 2. Scan the media directory for files not yet registered
        media_dir = self.project_root / "media"
        if media_dir.is_dir():
            for root, _, files in os.walk(media_dir):
                for fname in files:
                    fpath = Path(root) / fname
                    asset_id = f"asset_{fpath.stem}"  # simple deterministic ID
                    if asset_id in self.assets:
                        continue
                    asset_type = self._infer_type(fpath.suffix.lower())
                    asset = MediaAsset(
                        id=asset_id,
                        type=asset_type,
                        path=str(fpath.relative_to(self.project_root)),
                        created_at=datetime.utcnow(),
                    )
                    self.assets[asset.id] = asset
                    self._references.setdefault(asset.id, set())

    @staticmethod
    def _infer_type(ext: str) -> str:
        """Return a supported asset type based on a file extension.
        """
        if ext in {".mp4", ".mov", ".avi", ".mkv"}:
            return "video"
        if ext in {".wav", ".mp3", ".aac", ".flac"}:
            return "audio"
        if ext in {".png", ".jpg", ".jpeg", ".bmp", ".gif"}:
            return "image"
        # Default fallback – treat as overlay (future‑proof)
        return "overlay"

    # ---------------------------------------------------------------------
    # Public CRUD API
    # ---------------------------------------------------------------------
    def register_asset(self, asset: MediaAsset) -> None:
        """Add a new asset to the registry.

        Raises
        ------
        ValueError
            If an asset with the same ``id`` or ``path`` already exists.
        """
        if asset.id in self.assets:
            raise ValueError(f"Asset with id '{asset.id}' already exists.")
        if any(a.path == asset.path for a in self.assets.values()):
            raise ValueError(f"Asset with path '{asset.path}' already registered.")
        if asset.type not in self.SUPPORTED_TYPES:
            raise ValueError(f"Unsupported asset type '{asset.type}'.")
        self.assets[asset.id] = asset
        self._references.setdefault(asset.id, set())

    def get_asset(self, asset_id: str) -> MediaAsset:
        """Return the ``MediaAsset`` identified by *asset_id*.
        """
        try:
            return self.assets[asset_id]
        except KeyError as exc:
            raise KeyError(f"Asset '{asset_id}' not found.") from exc

    def list_assets(self) -> List[MediaAsset]:
        """Return a list of all registered assets.
        """
        return list(self.assets.values())

    def replace_asset(self, asset: MediaAsset) -> None:
        """Replace an existing asset with the same ``id``.

        The replacement retains any existing references.
        """
        if asset.id not in self.assets:
            raise KeyError(f"Asset '{asset.id}' does not exist and cannot be replaced.")
        # Preserve the reference set
        refs = self._references.get(asset.id, set())
        self.assets[asset.id] = asset
        self._references[asset.id] = refs

    def remove_asset(self, asset_id: str) -> None:
        """Remove an asset from the registry.

        Raises
        ------
        ValueError
            If the asset is still referenced by timeline clips.
        """
        if asset_id not in self.assets:
            raise KeyError(f"Asset '{asset_id}' not found.")
        if self._references.get(asset_id):
            raise ValueError(
                f"Cannot remove asset '{asset_id}' because it is referenced by clips: "
                f"{self._references[asset_id]}"
            )
        del self.assets[asset_id]
        self._references.pop(asset_id, None)

    # ---------------------------------------------------------------------
    # Validation helpers
    # ---------------------------------------------------------------------
    def validate_asset(self, asset_id: str) -> bool:
        """Validate a single asset.

        Checks that the file exists, the type is supported, and required metadata is present.
        Returns ``True`` if the asset passes all checks.
        """
        asset = self.get_asset(asset_id)
        # Path existence (relative to project root)
        asset_path = self.project_root / asset.path
        if not asset_path.is_file():
            return False
        if asset.type not in self.SUPPORTED_TYPES:
            return False
        # Minimal metadata consistency – video/audio should have a duration
        if asset.type in {"video", "audio"} and (asset.duration is None or asset.duration <= 0):
            return False
        return True

    def validate_all(self) -> ValidationResult:
        """Validate every registered asset and return a ``ValidationResult``.
        """
        errors: List[str] = []
        # Duplicate ID / path checks (should never happen because we enforce on register)
        ids = set()
        paths = set()
        for asset in self.assets.values():
            if asset.id in ids:
                errors.append(f"Duplicate asset id '{asset.id}'.")
            else:
                ids.add(asset.id)
            if asset.path in paths:
                errors.append(f"Duplicate asset path '{asset.path}'.")
            else:
                paths.add(asset.path)
            if not self.validate_asset(asset.id):
                errors.append(f"Asset '{asset.id}' failed validation (missing file or metadata).")
        return ValidationResult(is_valid=not errors, errors=errors)

    # ---------------------------------------------------------------------
    # Reference tracking
    # ---------------------------------------------------------------------
    def add_reference(self, asset_id: str, clip_id: str) -> None:
        """Record that *clip_id* references *asset_id*.
        This is intended for the TimelineBuilder (read‑only for callers).
        """
        if asset_id not in self.assets:
            raise KeyError(f"Asset '{asset_id}' not found when adding reference.")
        self._references.setdefault(asset_id, set()).add(clip_id)

    def remove_reference(self, asset_id: str, clip_id: str) -> None:
        """Remove a reference entry – useful when a clip is deleted.
        """
        refs = self._references.get(asset_id)
        if refs:
            refs.discard(clip_id)

    def find_references(self, asset_id: str) -> Set[str]:
        """Return the set of clip IDs that reference *asset_id*.
        """
        return self._references.get(asset_id, set()).copy()

    # ---------------------------------------------------------------------
    # Utility
    # ---------------------------------------------------------------------
    def as_dict(self) -> dict:
        """Serialise the registry to a plain ``dict`` – useful for debugging.
        """
        return {aid: asset.dict() for aid, asset in self.assets.items()}
