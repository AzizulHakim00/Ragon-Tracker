"""Exercise the real Qt/FFmpeg MP4 encoder with generated frames only."""
import os
from pathlib import Path
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize, QUrl
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import (
    QMediaCaptureSession, QMediaFormat, QMediaPlayer, QMediaRecorder,
    QVideoFrame, QVideoFrameFormat, QVideoFrameInput,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from services.recording import ScreenRecorder
from unittest.mock import Mock


class VideoEncoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_synthetic_frames_encode_into_a_readable_mp4(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.mp4"
            capture = QMediaCaptureSession()
            source = QVideoFrameInput()
            recorder = QMediaRecorder()
            capture.setVideoFrameInput(source)
            capture.setRecorder(recorder)
            media_format = QMediaFormat()
            media_format.setFileFormat(QMediaFormat.FileFormat.MPEG4)
            media_format.setVideoCodec(QMediaFormat.VideoCodec.MPEG4)
            recorder.setMediaFormat(media_format)
            recorder.setVideoResolution(320, 180)
            recorder.setVideoFrameRate(10)
            recorder.setOutputLocation(QUrl.fromLocalFile(str(path)))
            errors = []
            recorder.errorOccurred.connect(lambda code, message: errors.append(message))
            recorder.record()
            sent = 0
            deadline = time.monotonic() + 10
            while sent < 20 and not errors and time.monotonic() < deadline:
                image = QImage(320, 180, QImage.Format.Format_RGBA8888)
                image.fill(0xff183b65 + sent)
                frame = QVideoFrame(image)
                frame.setStartTime(sent * 100_000)
                frame.setEndTime((sent + 1) * 100_000)
                if source.sendVideoFrame(frame):
                    sent += 1
                QTest.qWait(20)
            source.sendVideoFrame(QVideoFrame())
            recorder.stop()
            deadline = time.monotonic() + 8
            while recorder.recorderState() != QMediaRecorder.RecorderState.StoppedState and time.monotonic() < deadline:
                QTest.qWait(20)
            self.assertEqual(errors, [])
            self.assertEqual(sent, 20)
            self.assertTrue(path.is_file())
            self.assertIn(b"ftyp", path.read_bytes()[:40])
            player = QMediaPlayer()
            player.setSource(QUrl.fromLocalFile(str(path)))
            deadline = time.monotonic() + 8
            while player.duration() == 0 and time.monotonic() < deadline:
                QTest.qWait(20)
            duration = player.duration()
            player.setSource(QUrl())
            capture.setRecorder(None)
            capture.setVideoFrameInput(None)
            QTest.qWait(100)
            self.assertGreaterEqual(duration, 1800)

    def test_screen_recorder_lifecycle_with_generated_video_input(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = ScreenRecorder()
            recorder.session.setScreenCapture(None)
            source = QVideoFrameInput()
            recorder.session.setVideoFrameInput(source)
            recorder.capture = Mock()
            screen = Mock()
            screen.size.return_value = QSize(320, 180)
            finished = []
            recorder.finished.connect(lambda *args: finished.append(args))
            path = Path(folder) / "clip.mp4"
            recorder.start(screen, path)
            sent = 0
            deadline = time.monotonic() + 5
            while sent < 10 and time.monotonic() < deadline:
                image = QImage(320, 180, QImage.Format.Format_RGBA8888)
                image.fill(0xff123456)
                frame = QVideoFrame(image)
                frame.setStartTime(sent * 100_000)
                frame.setEndTime((sent + 1) * 100_000)
                if source.sendVideoFrame(frame):
                    sent += 1
                QTest.qWait(20)
            source.sendVideoFrame(QVideoFrame())
            recorder.stop()
            deadline = time.monotonic() + 8
            while not finished and time.monotonic() < deadline:
                QTest.qWait(20)
            self.assertEqual(sent, 10)
            self.assertEqual(len(finished), 1)
            self.assertEqual(finished[0][2], "")
            self.assertGreater(finished[0][1], 0)
            recorder.session.setRecorder(None)
            recorder.session.setVideoFrameInput(None)
