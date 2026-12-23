from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.ffmpeg_utils import check_returncode, ffmpeg_binary  # noqa: E402


class FfmpegUtilsTests(unittest.TestCase):
    def test_binary_defaults_and_honors_configured_path(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(ffmpeg_binary(), "ffmpeg")
        with patch.dict(os.environ, {"FFMPEG_BINARY": " /tmp/bundled ffmpeg "}, clear=True):
            self.assertEqual(ffmpeg_binary(), "/tmp/bundled ffmpeg")

    def test_empty_binary_is_rejected(self):
        with patch.dict(os.environ, {"FFMPEG_BINARY": "  "}, clear=True):
            with self.assertRaises(SystemExit):
                ffmpeg_binary()

    def test_zero_encoder_exit_is_accepted(self):
        check_returncode(0)

    def test_nonzero_encoder_exit_is_rejected(self):
        for code in (1, 7, 127):
            with self.subTest(code=code), self.assertRaisesRegex(SystemExit, str(code)):
                check_returncode(code)


if __name__ == "__main__":
    unittest.main()
