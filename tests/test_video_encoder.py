"""Exercise the actual standalone H.264 encoder and Qt pipe lifecycle."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPixmap, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from services.recording import ScreenRecorder
from services.video_encoder import (
    FPS, conversion_args, frame_dimensions, raw_video_args, run_encoder, validate_mp4, verify_encoder,
)


class SyntheticScreen:
    def grabWindow(self, window):
        if window != 0:
            raise ValueError("Only the selected screen may be grabbed")
        pixmap = QPixmap(320, 180)
        pixmap.fill(QColor("#183b65"))
        return pixmap


class VideoEncoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def wait(self, predicate, seconds=20):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(20)
        self.assertTrue(predicate(), "Timed out waiting for the encoder")

    def test_synthetic_frames_encode_and_decode_h264(self):
        verify_encoder()

    def test_dimensions_and_validation(self):
        self.assertEqual(frame_dimensions(1920, 1080), (1280, 720))
        self.assertEqual(frame_dimensions(1080, 1920), (404, 720))
        self.assertEqual(frame_dimensions(321, 181), (320, 180))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.mp4"
            path.write_bytes(b"not an MP4")
            with self.assertRaises(ValueError):
                validate_mp4(path)

    def test_real_pipe_lifecycle_with_synthetic_screen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.partial.mp4"
            recorder = ScreenRecorder()
            finished = []
            recorder.finished.connect(lambda *args: finished.append(args))
            recorder.start(SyntheticScreen(), path)
            self.wait(lambda: recorder.frames >= 10 or bool(finished))
            recorder.stop()
            recorder.stop()
            self.wait(lambda: bool(finished))
            self.assertEqual(len(finished), 1)
            self.assertEqual(finished[0][2], "")
            self.assertGreaterEqual(finished[0][1], 1)
            validate_mp4(path)
            run_encoder(["-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"])
            # A second recording can start only after full process shutdown.
            second = Path(folder) / "second.mp4"
            recorder.start(SyntheticScreen(), second)
            self.wait(lambda: recorder.frames >= 3 or len(finished) == 2)
            recorder.stop()
            self.wait(lambda: len(finished) == 2)
            self.assertEqual(finished[1][2], "")
            validate_mp4(second)

    def test_missing_encoder_reports_failure_without_crashing_ui(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = ScreenRecorder()
            finished = []
            recorder.finished.connect(lambda *args: finished.append(args))
            with patch("services.recording.ffmpeg_executable", return_value=str(Path(folder) / "missing.exe")):
                recorder.start(SyntheticScreen(), Path(folder) / "clip.mp4")
                self.wait(lambda: bool(finished))
            self.assertEqual(len(finished), 1)
            self.assertTrue(finished[0][2])
            self.assertIsNone(recorder.output)

    def test_legacy_conversion_creates_h264_without_touching_input(self):
        with tempfile.TemporaryDirectory() as folder:
            original, converted = Path(folder) / "legacy.mp4", Path(folder) / "converted.mp4"
            frame = bytes((20, 80, 150)) * 64 * 48
            run_encoder(["-v", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
                         "-video_size", "64x48", "-framerate", str(FPS), "-i", "pipe:0",
                         "-an", "-c:v", "mpeg4", "-pix_fmt", "yuv420p", str(original)], data=frame * FPS)
            original_bytes = original.read_bytes()
            with self.assertRaises(ValueError):
                validate_mp4(original)
            run_encoder(conversion_args(original, converted))
            validate_mp4(converted)
            run_encoder(["-v", "error", "-xerror", "-i", str(converted), "-f", "null", "-"])
            self.assertEqual(original.read_bytes(), original_bytes)


if __name__ == "__main__":
    unittest.main()
