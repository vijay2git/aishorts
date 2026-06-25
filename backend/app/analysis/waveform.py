import logging
import numpy as np
import wave
from pathlib import Path
from typing import Optional

from app.config.settings import settings
from app.schemas.project import WaveformData

logger = logging.getLogger(__name__)

class WaveformGenerator:
    @staticmethod
    async def generate_waveform(audio_path: Path) -> WaveformData:
        """Generate a simple waveform representation from a WAV file.
        Returns a WaveformData model containing normalized peaks.
        """
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        # Open wav file
        with wave.open(str(audio_path), "rb") as wav_file:
            n_channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            framerate = wav_file.getframerate()
            n_frames = wav_file.getnframes()
            raw_data = wav_file.readframes(n_frames)

        # Convert raw bytes to numpy array
        dtype = np.int16 if sample_width == 2 else np.uint8
        audio = np.frombuffer(raw_data, dtype=dtype)
        # If stereo, average channels to mono
        if n_channels > 1:
            audio = audio.reshape(-1, n_channels).mean(axis=1)
        # Normalise to [-1.0, 1.0]
        max_val = np.iinfo(dtype).max
        audio = audio.astype(np.float32) / max_val

        # Determine number of peaks based on config
        peaks_per_sec = settings.WAVEFORM_PEAKS_PER_SECOND
        total_peaks = int(framerate * audio.shape[0] / framerate / peaks_per_sec)
        if total_peaks <= 0:
            total_peaks = 1
        # Downsample by taking the absolute max in each window
        window_size = max(1, int(len(audio) / total_peaks))
        peaks = []
        for i in range(0, len(audio), window_size):
            window = audio[i : i + window_size]
            if len(window) == 0:
                continue
            peaks.append(float(np.max(np.abs(window))))

        waveform = WaveformData(
            peaks=peaks,
            sample_rate=framerate,
            duration=len(audio) / framerate,
            peaks_per_second=peaks_per_sec,
        )
        logger.info(f"Generated waveform with {len(peaks)} peaks from {audio_path.name}")
        return waveform
