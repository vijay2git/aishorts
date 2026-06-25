import json
import os
from pathlib import Path
from typing import Optional

from ..schemas.timeline_schema import Timeline
from .timeline_validator import TimelineValidator, ValidationResult
from .timeline_asset_registry import TimelineAssetRegistry


class TimelineSerializer:
    """Handles persistent storage of generated and editable timelines.

    All file I/O for timelines is centralized here. The serializer never mutates
    a ``Timeline`` instance; it only reads from or writes to JSON files.
    """

    def __init__(self, project_root: str, asset_registry: TimelineAssetRegistry):
        """Create a serializer tied to a specific project.

        Parameters
        ----------
        project_root: str
            Absolute path to the project directory (contains ``timeline`` folder).
        asset_registry: TimelineAssetRegistry
            Registry used for validation of asset references.
        """
        self.project_root = Path(project_root).resolve()
        self.asset_registry = asset_registry
        self.timeline_dir = self.project_root / "timeline"
        self.timeline_dir.mkdir(parents=True, exist_ok=True)
        self.generated_path = self.timeline_dir / "generated.json"
        self.timeline_path = self.timeline_dir / "timeline.json"

    # ---------------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------------
    @staticmethod
    def _atomic_write(target: Path, data: dict) -> None:
        """Write *data* to *target* atomically using a temporary file.
        """
        tmp_path = target.with_suffix(target.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4, sort_keys=True, default=str)
            f.write("\n")  # ensure trailing newline
        # Replace the original file atomically
        os.replace(tmp_path, target)

    @staticmethod
    def _load_json(path: Path) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ---------------------------------------------------------------------
    # Public load methods
    # ---------------------------------------------------------------------
    def load_generated(self) -> Timeline:
        """Load the generated (baseline) timeline from ``generated.json``.
        """
        if not self.generated_path.is_file():
            raise FileNotFoundError(f"Generated timeline not found: {self.generated_path}")
        data = self._load_json(self.generated_path)
        return Timeline.parse_obj(data)

    def load_timeline(self) -> Timeline:
        """Load the user‑editable timeline.

        If ``timeline.json`` is missing or cannot be parsed, fall back to the
        generated timeline to allow recovery.
        """
        try:
            if self.timeline_path.is_file():
                data = self._load_json(self.timeline_path)
                return Timeline.parse_obj(data)
        except Exception:
            # Corrupted file – fall back to generated
            pass
        # Fallback
        return self.load_generated()

    # ---------------------------------------------------------------------
    # Save methods – always validate first
    # ---------------------------------------------------------------------
    def _validate(self, timeline: Timeline) -> ValidationResult:
        # Gather transcript segment IDs for reference checks – optional but useful
        transcript_ids = None
        # Attempt to load transcript segment IDs if the project contains them
        transcript_path = self.project_root / "analysis" / "v1" / "transcript.json"
        if transcript_path.is_file():
            try:
                segs = self._load_json(transcript_path)
                transcript_ids = {seg["id"] if isinstance(seg["id"], str) else seg["id"] for seg in segs}
            except Exception:
                transcript_ids = None
        return TimelineValidator.validate(timeline, self.asset_registry, transcript_ids)

    def save_generated(self, timeline: Timeline) -> ValidationResult:
        """Validate and persist the *generated* timeline.

        Returns a ``ValidationResult``. If ``valid`` is ``False`` the file is **not**
        written.
        """
        result = self._validate(timeline)
        if result.valid:
            self._atomic_write(self.generated_path, timeline.dict())
        return result

    def save_timeline(self, timeline: Timeline) -> ValidationResult:
        """Validate and persist the editable ``timeline.json``.

        Returns a ``ValidationResult``. On validation failure the existing file is
        left untouched.
        """
        result = self._validate(timeline)
        if result.valid:
            self._atomic_write(self.timeline_path, timeline.dict())
        return result

    # ---------------------------------------------------------------------
    # Convenience method for round‑trip verification
    # ---------------------------------------------------------------------
    def round_trip_verify(self, timeline: Timeline) -> bool:
        """Save the timeline, reload it, and compare for deep equality.
        Returns ``True`` if the persisted and reloaded objects are identical.
        """
        res = self.save_timeline(timeline)
        if not res.valid:
            return False
        loaded = self.load_timeline()
        return loaded.dict() == timeline.dict()
