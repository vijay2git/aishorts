import os
import json
import uuid
from pathlib import Path
from typing import List

from ..schemas.timeline_schema import (
    Timeline,
    TimelineMetadata,
    TimelineSettings,
    Track,
    VideoClip,
    AudioClip,
    CaptionClip,
    Marker,
)
from ..schemas.media_asset_schema import MediaAsset
from .timeline_asset_registry import TimelineAssetRegistry


class TimelineBuilder:
    """Pure builder for a ``Timeline``.

    The builder does **not** perform any I/O other than reading the required
    JSON files (project metadata, transcript). It never mutates the registry,
    the project file, or the pipeline state. All inputs are provided explicitly
    and the returned :class:`~app.schemas.timeline_schema.Timeline` object can be
    passed to the validator and serializer.
    """

    def __init__(self, project_root: str, active_version: str, registry: TimelineAssetRegistry):
        """Create a builder instance.

        Parameters
        ----------
        project_root: str
            Absolute path to the project directory (contains ``project.json``).
        active_version: str
            The analysis version identifier (e.g., ``"v1"``). Used to locate the
            ``transcript.json`` file under ``analysis/<version>/``.
        registry: TimelineAssetRegistry
            Already‑initialized asset registry for the project.
        """
        self.project_root = Path(project_root).resolve()
        self.active_version = active_version
        self.registry = registry
        # Load transcript once – pure read operation
        self.transcript = self._load_transcript()
        # Load project metadata (used for duration, fps, etc.)
        self.project_meta = self._load_project_meta()

    # ---------------------------------------------------------------------
    # Internal helpers – pure reads
    # ---------------------------------------------------------------------
    def _load_transcript(self) -> List[dict]:
        """Load ``transcript.json`` and return a list of segment dicts.

        The file is expected to be a list of objects each containing at least:
        ``id`` (UUID string), ``start``, ``end`` and optionally ``words``.
        """
        transcript_path = self.project_root / "analysis" / self.active_version / "transcript.json"
        if not transcript_path.is_file():
            raise FileNotFoundError(f"Transcript file not found: {transcript_path}")
        with open(transcript_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Ensure deterministic ordering by start time
        return sorted(data, key=lambda seg: seg["start"])

    def _load_project_meta(self) -> dict:
        """Load ``project.json`` and extract timeline‑relevant fields.

        The test project stores ``duration`` and ``fps`` inside the first video
        asset rather than at the top level. This method now falls back to those
        values when they are missing, ensuring the builder receives accurate
        timing information.
        """
        project_path = self.project_root / "project.json"
        if not project_path.is_file():
            raise FileNotFoundError(f"Project file not found: {project_path}")
        with open(project_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Primary fields may be present at top‑level
        duration = data.get("duration")
        fps = data.get("fps")
        sample_rate = data.get("sample_rate")
        # If missing, look into the first video asset for defaults
        if duration is None or fps is None:
            video_assets = [a for a in data.get("media_assets", []) if a.get("type") == "video"]
            if video_assets:
                first_video = video_assets[0]
                if duration is None:
                    duration = first_video.get("duration", 0.0)
                if fps is None:
                    fps = first_video.get("fps")
        return {"duration": duration or 0.0, "fps": fps, "sample_rate": sample_rate}

    # ---------------------------------------------------------------------
    # Track builders – pure, deterministic
    # ---------------------------------------------------------------------
    def _build_video_track(self) -> Track:
        """Create the video track containing a single clip for the original video.
        """
        video_assets = [a for a in self.registry.list_assets() if a.type == "video"]
        if not video_assets:
            raise ValueError("No video asset found in registry for video track.")
        video_asset = sorted(video_assets, key=lambda a: a.id)[0]
        clip = VideoClip(
            start=0.0,
            end=self.project_meta.get("duration", 0.0),
            asset_id=video_asset.id,
        )
        return Track(name="video", items=[clip])

    def _build_audio_track(self) -> Track:
        """Create the audio track.

        If an audio asset is present, a single clip spanning the project duration is
        created. When no audio asset exists (e.g., a video‑only source), an empty
        audio track is returned so the timeline remains valid without raising an error.
        """
        audio_assets = [a for a in self.registry.list_assets() if a.type == "audio"]
        if not audio_assets:
            # Gracefully handle missing audio – return an empty track
            return Track(name="audio", items=[])
        audio_asset = sorted(audio_assets, key=lambda a: a.id)[0]
        clip = AudioClip(
            start=0.0,
            end=self.project_meta.get("duration", 0.0),
            asset_id=audio_asset.id,
        )
        return Track(name="audio", items=[clip])

    def _build_caption_track(self) -> Track:
        """Create caption clips – one per transcript segment.
        """
        items: List[CaptionClip] = []
        for seg in self.transcript:
            segment_id = str(seg["id"])
            caption = CaptionClip(
                start=seg["start"],
                end=seg["end"],
                segment_id=segment_id,
                word_start=None,
                word_end=None,
            )
            items.append(caption)
        return Track(name="captions", items=items)

    def _build_marker_track(self) -> Track:
        """Create an empty marker track (placeholder for future markers)."""
        return Track(name="markers", items=[])

    # ---------------------------------------------------------------------
    # Public build method – assembles the full Timeline object
    # ---------------------------------------------------------------------
    def build(self) -> Timeline:
        """Construct and return a fully populated ``Timeline`` instance.

        The method is pure: it only reads from the provided registry and JSON
        files and returns a new ``Timeline`` model. No files are written and no
        external state is mutated.
        """
        video_track = self._build_video_track()
        audio_track = self._build_audio_track()
        caption_track = self._build_caption_track()
        marker_track = self._build_marker_track()

        tracks = [video_track, audio_track, caption_track, marker_track]

        metadata = TimelineMetadata(
            fps=self.project_meta.get("fps"),
            duration=self.project_meta.get("duration", 0.0),
            sample_rate=self.project_meta.get("sample_rate"),
        )

        timeline = Timeline(
            metadata=metadata,
            settings=TimelineSettings(),
            tracks=tracks,
        )
        return timeline
