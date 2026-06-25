# Architecture Overview

## High‑Level Design

The application is organised around a **pipeline‑first** approach where media files flow through a series of processing stages before they become part of an editable timeline.

```
Upload → Metadata → Thumbnails → Audio → Waveform → Whisper (transcript) → Timeline Builder → Timeline Validator → Timeline Serializer → API
```

* **Upload** – stores the raw video and extracts basic file information.
* **Metadata** – gathers technical details (duration, resolution, fps, audio channels, etc.).
* **Thumbnails** – creates low‑resolution preview images for the UI.
* **Audio / Waveform** – extracts the audio track and builds a JSON waveform for visualisation.
* **Whisper** – produces a transcript where each segment has a stable UUID‑style `id`.
* **Timeline Builder** – a **pure**, deterministic function that converts the transcript, assets and project metadata into a `Timeline` model.
* **Timeline Validator** – returns a structured `ValidationResult` (errors & warnings) without side‑effects.
* **Timeline Serializer** – owns persistence; it validates before writing, writes atomically and never mutates the registry or project state.
* **API** – thin HTTP endpoints (`GET /projects/{id}/timeline`, `PUT …`) that delegate to the serializer.

### Separation of Concerns

| Layer                     | Responsibility                                 | Side Effects |
|---------------------------|-----------------------------------------------|--------------|
| Builder (pure)            | Assemble `Timeline` from inputs                | ❌           |
| Validator (pure)          | Check schema, asset references, timing rules  | ❌           |
| Serializer (stateful)     | Load / save `generated.json` and `timeline.json`| ✅ (file I/O) |
| API routes                | HTTP handling, thin delegations                | ✅ (network) |

## Key Invariants
* The **schema is frozen** – no further structural changes are made unless a real implementation issue is discovered.
* `generated.json` is the **canonical baseline**; `timeline.json` is the user‑editable copy.
* All UUIDs from the transcript are stored as **string IDs** (`seg_<hex>`), guaranteeing stable references.
* The builder produces deterministic output – ordering is sorted, timestamps are not generated, and filesystem order is never used.

---

# Future Phases

1️⃣ **Phase 5A – Frontend Timeline Viewer** – a minimal UI that loads `timeline.json`, renders the four tracks, waveform, captions, and synchronises playback.
2️⃣ **Phase 5B – Timeline Editing** – drag‑and‑drop, clip trimming, undo/redo, autosave.
3️⃣ **Phase 6 – Analysis Extensions** – scene/shot detection, OCR, speaker segmentation, etc., added as timeline annotations.
4️⃣ **Phase 7 – AI Features** – Gemini‑driven hooks, viral‑moment detection, auto‑captions, titles, keywords.
5️⃣ **Phase 8 – Export** – final rendering, effects, social presets.

---

*Documentation is kept in `docs/` to stay close to the code base and aid onboarding.*
