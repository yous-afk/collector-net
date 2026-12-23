"""Shared ffmpeg executable selection and exit-status validation."""
from __future__ import annotations

import os


def ffmpeg_binary() -> str:
    """Return the configured encoder, defaulting to the runner's ffmpeg."""
    value = os.environ.get("FFMPEG_BINARY", "ffmpeg").strip()
    if not value:
        raise SystemExit("FFMPEG_BINARY must not be empty")
    return value


def check_returncode(return_code: int) -> None:
    """Prevent a failed encoder from being reported as a successful video."""
    if return_code != 0:
        raise SystemExit(f"ffmpeg failed with exit code {return_code}")
