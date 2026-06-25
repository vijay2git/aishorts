import subprocess
import threading
from typing import Optional

class FFmpegInfo:
    """Utility to retrieve and cache the ffmpeg version string.

    The first call executes ``ffmpeg -version`` and stores the result.
    Subsequent calls return the cached value without spawning a subprocess.
    """
    _version: Optional[str] = None
    _lock = threading.Lock()

    @classmethod
    def get_version(cls) -> str:
        """Return the ffmpeg version string.

        Executes ``ffmpeg -version`` once and caches the first line of output.
        If ffmpeg is not found, returns a descriptive placeholder.
        """
        if cls._version is None:
            with cls._lock:
                if cls._version is None:
                    try:
                        result = subprocess.run(
                            ["ffmpeg", "-version"],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                            text=True,
                            check=True,
                        )
                        # The version line is the first line of stdout, e.g. "ffmpeg version 5.1 ..."
                        cls._version = result.stdout.splitlines()[0].strip()
                    except Exception as exc:
                        cls._version = f"ffmpeg not found: {exc}"
        return cls._version
