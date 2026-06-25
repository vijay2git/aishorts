import logging
from pathlib import Path
from typing import List

from faster_whisper import WhisperModel

from app.config.settings import settings
from app.schemas.analysis import TranscriptSegment, WordTimestamp

logger = logging.getLogger(__name__)

class WhisperTranscriber:
    _model = None

    @classmethod
    def _load_model(cls):
        if cls._model is None:
            logger.info(f"Loading Whisper model '{settings.WHISPER_MODEL}' on device '{settings.WHISPER_DEVICE}'")
            cls._model = WhisperModel(
                model_size_or_path=settings.WHISPER_MODEL,
                device=settings.WHISPER_DEVICE,
                compute_type=settings.WHISPER_COMPUTE_TYPE,
            )
        return cls._model

    @classmethod
    async def transcribe(cls, audio_path: Path) -> List[TranscriptSegment]:
        """Run Faster‑Whisper on the given audio file and return a list of
        TranscriptSegment objects with word‑level timestamps.
        """
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        model = cls._load_model()
        segments, info = model.transcribe(str(audio_path), word_timestamps=True)
        
        transcript = []
        for segment in segments:
            words = [
                WordTimestamp(word=w.word, start=w.start, end=w.end)
                for w in segment.words
            ]
            transcript.append(
                TranscriptSegment(
                    id=getattr(segment, "id", 0),
                    start=segment.start,
                    end=segment.end,
                    text=segment.text,
                    words=words,
                )
            )

        logger.info(f"Transcribed {len(transcript)} segments from {audio_path.name}")
        return transcript
