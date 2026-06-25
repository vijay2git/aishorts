import json
import hashlib
from pathlib import Path

class AnalysisArtifactManager:
    """Centralized helper for versioned analysis artifacts.

    Provides atomic write, load, and SHA‑256 checksum generation.
    """

    def __init__(self, version_dir: Path):
        self.version_dir = version_dir
        self.version_dir.mkdir(parents=True, exist_ok=True)

    def _atomic_write(self, target: Path, data: str) -> None:
        tmp_path = target.with_suffix('.tmp')
        tmp_path.write_text(data, encoding='utf-8')
        tmp_path.replace(target)

    def _calc_sha256(self, path: Path) -> str:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                h.update(chunk)
        return h.hexdigest()

    def save_transcript(self, transcript_obj) -> Path:
        path = self.version_dir / 'transcript.json'
        self._atomic_write(path, json.dumps([t.dict() for t in transcript_obj], indent=2))
        return path

    def save_waveform(self, waveform_obj) -> Path:
        path = self.version_dir / 'waveform.json'
        self._atomic_write(path, json.dumps(waveform_obj.dict(), indent=2))
        return path

    def save_manifest(self, manifest_obj) -> Path:
        path = self.version_dir / 'manifest.json'
        self._atomic_write(path, json.dumps(manifest_obj.dict(), indent=2))
        return path

    def load_transcript(self) -> list:
        path = self.version_dir / 'transcript.json'
        return json.loads(path.read_text())

    def load_waveform(self) -> dict:
        path = self.version_dir / 'waveform.json'
        return json.loads(path.read_text())
