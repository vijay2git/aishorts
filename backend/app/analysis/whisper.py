import asyncio
import logging
from typing import Dict, Any, Callable, Awaitable
from app.analysis.base import AnalysisModule
from app.storage.manager import StorageManager

logger = logging.getLogger(__name__)

class WhisperModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "whisper"

    async def run(
        self,
        project_id: str,
        project_data: Dict[str, Any],
        progress_callback: Callable[[float, str], Awaitable[None]]
    ) -> bool:
        await progress_callback(5.0, "Loading Whisper Speech-to-Text engine...")
        project_dir = StorageManager.get_project_dir(project_id)
        audio_path = project_dir / "audio.wav"

        if not audio_path.exists():
            await progress_callback(0.0, "Error: Audio WAV track is missing. Cannot transcribe.")
            return False

        # Run transcription inside an executor to avoid blocking the asyncio event loop
        loop = asyncio.get_running_loop()
        try:
            transcript_data = await loop.run_in_executor(
                None, 
                self._transcribe_sync, 
                str(audio_path),
                progress_callback
            )
        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            await progress_callback(0.0, f"Error: Transcription failed: {str(e)}")
            return False

        # Map results back to project_data
        project_data["analysis"]["transcript"] = transcript_data["segments"]
        project_data["analysis"]["captions"] = transcript_data["captions"]
        
        # Populate timeline captions skeleton
        project_data["timeline"]["tracks"]["transcript"] = transcript_data["segments"]
        project_data["timeline"]["tracks"]["captions"] = transcript_data["captions"]

        # Save changes
        StorageManager.save_project_data(project_id, project_data)
        await progress_callback(100.0, "Speech transcription completed successfully!")
        return True

    def _transcribe_sync(self, audio_path: str, progress_callback) -> Dict[str, Any]:
        import torch
        from faster_whisper import WhisperModel

        # Check CUDA availability
        device = "cuda" if torch.cuda.is_available() else "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
        
        logger.info(f"Initializing WhisperModel using device={device} and compute_type={compute_type}")
        
        # We use a stable small model size: "base" which has excellent speed & precision.
        # It's local, lightweight and runs fast.
        model = WhisperModel("base", device=device, compute_type=compute_type)

        logger.info("WhisperModel loaded. Starting transcription...")
        
        # Transcribe audio with word-level timestamps enabled
        segments, info = model.transcribe(
            audio_path,
            beam_size=5,
            word_timestamps=True,
            vad_filter=True, # Auto filter out large silent sections
            vad_parameters=dict(min_silence_duration_ms=500)
        )

        logger.info(f"Speech language detected: {info.language} with probability {info.language_probability:.2f}")

        processed_segments = []
        all_word_captions = []
        word_index = 0

        # Note: segments is a generator, so we must iterate over it
        # Since we don't have duration easily here, we'll estimate progress based on segment timestamps
        total_duration = info.duration
        
        for seg in segments:
            # Calculate estimated progress
            progress_pct = 10.0 + (seg.end / total_duration) * 85.0
            progress_pct = min(95.0, max(10.0, progress_pct))
            
            # Since progress_callback is an async function, we have to run it in a thread-safe way, 
            # but since we are running in run_in_executor, we can invoke it via asyncio.run_coroutine_threadsafe.
            # However, for simplicity and safety, we will just log segment progress and update periodically.
            logger.info(f"Transcribed segment: [{seg.start:.2f}s -> {seg.end:.2f}s] {seg.text}")

            words_list = []
            if seg.words:
                for w in seg.words:
                    word_clean = w.word.strip()
                    word_item = {
                        "word": word_clean,
                        "start": round(w.start, 2),
                        "end": round(w.end, 2),
                        "confidence": round(w.probability, 2)
                    }
                    words_list.append(word_item)
                    
                    # Also append to the master captions track list
                    all_word_captions.append({
                        "id": f"word_{word_index:05d}",
                        "word": word_clean,
                        "start": round(w.start, 2),
                        "end": round(w.end, 2),
                        "index": word_index
                    })
                    word_index += 1

            processed_segments.append({
                "id": len(processed_segments),
                "start": round(seg.start, 2),
                "end": round(seg.end, 2),
                "text": seg.text.strip(),
                "words": words_list
            })

        return {
            "segments": processed_segments,
            "captions": all_word_captions
        }
