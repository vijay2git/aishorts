# Timeline Architecture

## Core Model

```python
class Timeline(BaseModel):
    metadata: TimelineMetadata
    settings: TimelineSettings
    tracks: list[Track]
```

* **TimelineMetadata** – user‑defined title, description, start/end, etc.
* **TimelineSettings** – editor preferences (snap, ripple, frame‑rate lock, etc.).
* **Track** – a named container (`video`, `audio`, `captions`, `markers`). Each track holds a list of items:
  * **VideoClip** – references a `MediaAsset`, start/end times, z‑order, optional effects.
  * **AudioClip** – similar to `VideoClip` but for audio assets.
  * **CaptionClip** – transcript segment reference (`segment_id: str`), styling, position.
  * **Marker** – simple timestamp marker for user annotations.

## Asset Registry

`TimelineAssetRegistry` maintains a **CRUD** store of `MediaAsset` objects **and** a reverse‑lookup of which timeline items reference each asset.

```python
class TimelineAssetRegistry:
    def register_asset(self, asset: MediaAsset) -> None: ...
    def get_asset(self, asset_id: str) -> MediaAsset: ...
    def find_references(self, asset_id: str) -> list[ClipReference]: ...
```

References are needed for safe deletion/replacement of assets.

## Builder (Pure)

`TimelineBuilder(project_root, version, registry)` reads:
* Project metadata (`project.json`)
* Transcript (`analysis/<version>/transcript.json`)
* Asset metadata from the registry

It **does not** write any files. It returns a fully populated `Timeline` instance using **deterministic ordering** (sorted by asset IDs, segment IDs, etc.).

## Validator (Pure)

`TimelineValidator.validate(timeline, registry, transcript_ids)` returns a
```python
class ValidationResult(BaseModel):
    valid: bool
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue]
```
The validation steps are:
1. Schema validation (Pydantic)
2. Metadata sanity checks
3. Track integrity (unique IDs, correct types)
4. UUID uniqueness across all clips
5. Asset reference existence
6. Transcript segment reference existence
7. Clip timing (no negative durations, start < end)
8. Overlap detection per track
9. Overall timeline duration consistency
10. Warnings (empty tracks, gaps, etc.)

## Serializer (Stateful)

* `load_generated()` / `load_timeline()` – read JSON files, parse into `Timeline`.
* `save_generated(timeline)` – validate then atomically write `generated.json`.
* `save_timeline(timeline)` – same but writes `timeline.json` (editable copy).
* `round_trip_verify(timeline)` – save, reload, compare with `model_dump()` for deep equality.

All file I/O is performed **atomically** and **JSON‑encoded with `default=str`** to handle `uuid.UUID` objects.

## API

Only two thin endpoints exist:
* `GET /projects/{id}/timeline` – loads via `serializer.load_generated()` (or fallback to editable).
* `PUT /projects/{id}/timeline` – validates then persists via `serializer.save_timeline()`.

No business logic lives in the routes; they delegate to the serializer.

---

### Why This Matters

The architecture isolates **pure logic** (builder/validator) from **stateful persistence** (serializer). This makes unit‑testing trivial, enables deterministic builds, and guarantees that the UI can freely edit the `timeline.json` copy without ever corrupting the generated baseline.

Future UI work (Phase 5A) will interact only with the API, ensuring the backend remains stable as the frontend evolves.
