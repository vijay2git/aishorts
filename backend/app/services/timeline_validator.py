import uuid
from datetime import datetime
from typing import List, Literal, Set

from pydantic import BaseModel, Field

from ..schemas.timeline_schema import (
    Timeline,
    TimelineMetadata,
    Track,
    BaseTimelineItem,
    VideoClip,
    AudioClip,
    CaptionClip,
    Marker,
)
from ..schemas.media_asset_schema import MediaAsset

# ------------------------------------------------------------
# Validation result models
# ------------------------------------------------------------
class ValidationIssue(BaseModel):
    severity: Literal["error", "warning"]
    code: str
    message: str
    location: str | None = None

class ValidationResult(BaseModel):
    valid: bool
    errors: List[ValidationIssue] = Field(default_factory=list)
    warnings: List[ValidationIssue] = Field(default_factory=list)

    def add_error(self, code: str, message: str, location: str | None = None):
        self.errors.append(ValidationIssue(severity="error", code=code, message=message, location=location))
        self.valid = False

    def add_warning(self, code: str, message: str, location: str | None = None):
        self.warnings.append(ValidationIssue(severity="warning", code=code, message=message, location=location))

# ------------------------------------------------------------
# TimelineValidator implementation
# ------------------------------------------------------------
class TimelineValidator:
    """Stateless validator for a :class:`~app.schemas.timeline_schema.Timeline`.

    The validator does **not** mutate any objects. It returns a
    :class:`ValidationResult` containing detailed error and warning information.
    """

    @staticmethod
    def validate(
        timeline: Timeline,
        asset_registry: "TimelineAssetRegistry",
        transcript_segment_ids: Set[uuid.UUID] | None = None,
    ) -> ValidationResult:
        """Validate *timeline* against several rules.

        Parameters
        ----------
        timeline: Timeline
            The timeline instance to validate.
        asset_registry: TimelineAssetRegistry
            Registry providing asset lookup for reference validation.
        transcript_segment_ids: Set[uuid.UUID] | None, optional
            Set of IDs present in ``transcript.json``. If ``None`` the validator
            will skip segment‑reference checks.
        """
        result = ValidationResult(valid=True)

        # -----------------------------------------------------------------
        # 1. Schema validation – Pydantic has already validated on construction.
        # -----------------------------------------------------------------
        # No additional code needed; any parsing errors would raise before this point.

        # -----------------------------------------------------------------
        # 2. Timeline metadata validation
        # -----------------------------------------------------------------
        meta: TimelineMetadata = timeline.metadata
        if meta.duration <= 0:
            result.add_error("META_NEG_DURATION", "Timeline duration must be positive", location="metadata.duration")
        if meta.schema_version != "1":
            result.add_error("INVALID_SCHEMA_VERSION", f"Unsupported schema version '{meta.schema_version}'", location="metadata.schema_version")
        # min_supported_version is informational – only warn if lower than version
        if meta.min_supported_version and meta.schema_version < meta.min_supported_version:
            result.add_warning("SCHEMA_VERSION_MISMATCH", f"Schema version {meta.schema_version} is older than minimum supported {meta.min_supported_version}")

        # -----------------------------------------------------------------
        # 3. Track validation (name uniqueness, allowed names)
        # -----------------------------------------------------------------
        seen_track_names: Set[str] = set()
        for track in timeline.tracks:
            if track.name in seen_track_names:
                result.add_error("DUP_TRACK_NAME", f"Duplicate track name '{track.name}'", location=f"tracks[{track.name}]")
            else:
                seen_track_names.add(track.name)
            # Allowed names are enforced by the schema, but we double‑check for safety
            if track.name not in {"video", "audio", "captions", "markers"}:
                result.add_error("INVALID_TRACK_NAME", f"Track name '{track.name}' is not allowed", location=f"tracks[{track.name}]")

        # -----------------------------------------------------------------
        # 4. UUID uniqueness across all items
        # -----------------------------------------------------------------
        seen_ids: Set[uuid.UUID] = set()
        for track in timeline.tracks:
            for item in track.items:
                if item.id in seen_ids:
                    result.add_error("DUP_ITEM_ID", f"Duplicate item id {item.id}", location=f"tracks[{track.name}]/{item.type}")
                else:
                    seen_ids.add(item.id)

        # -----------------------------------------------------------------
        # 5. Asset references (VideoClip / AudioClip)
        # -----------------------------------------------------------------
        for track in timeline.tracks:
            for item in track.items:
                if isinstance(item, (VideoClip, AudioClip)):
                    asset_id = getattr(item, "asset_id", None)
                    if asset_id is None:
                        result.add_error("MISSING_ASSET_ID", f"Clip {item.id} missing asset_id", location=f"tracks[{track.name}]/{item.type}")
                    else:
                        try:
                            _ = asset_registry.get_asset(asset_id)
                        except KeyError:
                            result.add_error("UNKNOWN_ASSET", f"Asset '{asset_id}' referenced by clip {item.id} does not exist", location=f"tracks[{track.name}]/{item.type}")

        # -----------------------------------------------------------------
        # 6. Transcript segment references (CaptionClip)
        # -----------------------------------------------------------------
        if transcript_segment_ids is not None:
            for track in timeline.tracks:
                for item in track.items:
                    if isinstance(item, CaptionClip):
                        if item.segment_id not in transcript_segment_ids:
                            result.add_error("UNKNOWN_SEGMENT", f"CaptionClip {item.id} references missing segment {item.segment_id}", location=f"tracks[{track.name}]/caption")
        else:
            # No segment IDs provided – issue a warning that this check is skipped
            result.add_warning("SKIP_SEGMENT_CHECK", "Transcript segment IDs not supplied; segment reference validation skipped")

        # -----------------------------------------------------------------
        # 7. Clip timing (negative durations, start >= end)
        # -----------------------------------------------------------------
        for track in timeline.tracks:
            for item in track.items:
                if item.end <= item.start:
                    result.add_error("INVALID_TIMING", f"Clip {item.id} has non‑positive duration (start={item.start}, end={item.end})", location=f"tracks[{track.name}]/{item.type}")
                if item.start < 0 or item.end < 0:
                    result.add_error("NEGATIVE_TIME", f"Clip {item.id} contains negative time values", location=f"tracks[{track.name}]/{item.type}")

        # -----------------------------------------------------------------
        # 8. Overlap detection within each track (simple O(n^2) check, deterministic)
        # -----------------------------------------------------------------
        for track in timeline.tracks:
            sorted_items = sorted(track.items, key=lambda i: i.start)
            for i in range(len(sorted_items) - 1):
                cur = sorted_items[i]
                nxt = sorted_items[i + 1]
                if cur.end > nxt.start:
                    result.add_error(
                        "OVERLAPPING_CLIPS",
                        f"Clips {cur.id} and {nxt.id} overlap in track '{track.name}'",
                        location=f"tracks[{track.name}]",
                    )

        # -----------------------------------------------------------------
        # 9. Clip duration vs timeline duration
        # -----------------------------------------------------------------
        timeline_duration = timeline.metadata.duration
        for track in timeline.tracks:
            for item in track.items:
                if item.end > timeline_duration:
                    result.add_error(
                        "CLIP_EXCEEDS_DURATION",
                        f"Clip {item.id} ends after timeline duration ({item.end} > {timeline_duration})",
                        location=f"tracks[{track.name}]/{item.type}",
                    )

        # -----------------------------------------------------------------
        # 10. Warnings – empty tracks, gaps, unused assets, very short clips, missing optional metadata
        # -----------------------------------------------------------------
        for track in timeline.tracks:
            if not track.items:
                result.add_warning("EMPTY_TRACK", f"Track '{track.name}' contains no items", location=f"tracks[{track.name}]")
            else:
                # Gap detection (simple: look for any space > 0 between consecutive items)
                sorted_items = sorted(track.items, key=lambda i: i.start)
                for i in range(len(sorted_items) - 1):
                    gap = sorted_items[i + 1].start - sorted_items[i].end
                    if gap > 0.1:  # arbitrary threshold for noticeable gap
                        result.add_warning(
                            "GAP_DETECTED",
                            f"Gap of {gap:.2f}s between clips {sorted_items[i].id} and {sorted_items[i + 1].id} in track '{track.name}'",
                            location=f"tracks[{track.name}]",
                        )
                # Very short clip warning (< 0.05s)
                for item in sorted_items:
                    if (item.end - item.start) < 0.05:
                        result.add_warning(
                            "VERY_SHORT_CLIP",
                            f"Clip {item.id} duration ({item.end - item.start:.3f}s) is unusually short",
                            location=f"tracks[{track.name}]/{item.type}",
                        )
        # Unused assets warning
        used_asset_ids: Set[str] = set()
        for track in timeline.tracks:
            for item in track.items:
                if isinstance(item, (VideoClip, AudioClip)):
                    used_asset_ids.add(item.asset_id)
        for asset in asset_registry.list_assets():
            if asset.id not in used_asset_ids:
                result.add_warning("UNUSED_ASSET", f"Asset '{asset.id}' is registered but not used in any clip", location="assets")

        # Missing optional metadata warnings for assets (duration, fps, etc.)
        for asset in asset_registry.list_assets():
            if asset.type == "video" and (asset.duration is None or asset.fps is None):
                result.add_warning(
                    "MISSING_VIDEO_METADATA",
                    f"Video asset '{asset.id}' lacks duration or fps information",
                    location="assets",
                )
            if asset.type == "audio" and (asset.duration is None or asset.sample_rate is None):
                result.add_warning(
                    "MISSING_AUDIO_METADATA",
                    f"Audio asset '{asset.id}' lacks duration or sample_rate information",
                    location="assets",
                )

        return result
