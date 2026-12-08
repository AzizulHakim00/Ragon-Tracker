"""Local, software-only H.264 encoding. No network or capture input in FFmpeg."""
from pathlib import Path
import subprocess
import sys
import tempfile

import imageio_ffmpeg

FPS = 10


def ffmpeg_executable():
    # Use the shipped Windows binary, not an executable found on PATH or in
    # an environment override. PyInstaller copies it into the same subfolder.
    if sys.platform == "win32":
        root = Path(getattr(sys, "_MEIPASS", Path(imageio_ffmpeg.__file__).resolve().parent.parent))
        binaries = sorted((root / "imageio_ffmpeg" / "binaries").glob("ffmpeg-win-x86_64-*.exe"))
        if len(binaries) != 1:
            raise RuntimeError("Bundled video encoder is missing. Reinstall Rajon Tracker.")
        return str(binaries[0])
    return imageio_ffmpeg.get_ffmpeg_exe()


def output_options():
    return ["-map", "0:v:0", "-an", "-c:v", "libx264", "-preset", "ultrafast",
            "-threads", "2", "-crf", "25", "-maxrate", "1600k", "-bufsize", "3200k",
            "-pix_fmt", "yuv420p", "-profile:v", "baseline", "-tag:v", "avc1", "-movflags", "+faststart", "-f", "mp4"]


def frame_dimensions(width, height):
    if width < 4 or height < 2:
        raise ValueError("The selected screen returned an invalid image")
    scale = min(1.0, 1280 / width, 720 / height)
    # RGB888 rows must be multiples of four bytes; H.264 needs even dimensions.
    return max(4, int(width * scale) // 4 * 4), max(2, int(height * scale) // 2 * 2)


def raw_video_args(width, height, output):
    if width < 4 or height < 2 or width % 4 or height % 2:
        raise ValueError("Invalid raw frame dimensions")
    return ["-hide_banner", "-loglevel", "error", "-nostdin", "-n",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
            "-framerate", str(FPS), "-protocol_whitelist", "pipe,file", "-i", "pipe:0", *output_options(), str(output)]


def conversion_args(source, output):
    return ["-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-xerror", "-protocol_whitelist", "file,pipe", "-f", "mov", "-i", str(source),
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            *output_options(), str(output)]


def validate_mp4(path):
    # FFmpeg must also exit successfully. Parse the top-level MP4 boxes and
    # verify the fast-start metadata and H.264 sample entry, without reading
    # entire potentially large clips into memory.
    path = Path(path)
    size = path.stat().st_size
    with path.open("rb") as stream:
        offset = 0
        types = set()
        avc = False
        while offset + 8 <= size:
            stream.seek(offset)
            header = stream.read(8)
            length = int.from_bytes(header[:4], "big")
            kind = header[4:]
            header_size = 8
            if length == 1:
                length = int.from_bytes(stream.read(8), "big")
                header_size = 16
            elif length == 0:
                length = size - offset
            if length < header_size or offset + length > size:
                raise ValueError("Incomplete MP4 container")
            types.add(kind)
            if kind == b"moov":
                if length > 4 * 1024 * 1024:
                    raise ValueError("Unexpectedly large MP4 metadata")
                avc = b"avc1" in stream.read(length - header_size)
            offset += length
        if offset != size or not {b"ftyp", b"moov", b"mdat"}.issubset(types) or not avc:
            raise ValueError("No finalized H.264/AVC MP4 video")


def run_encoder(args, *, data=None, timeout=30):
    stdin_options = {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    return subprocess.run([ffmpeg_executable(), *args], **stdin_options,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def verify_encoder():
    """Actual encoding and decoding, using synthetic pixels only."""
    with tempfile.TemporaryDirectory(prefix="rajon-encoder-") as folder:
        path = Path(folder) / "sample.mp4"
        width, height = 64, 48
        frame = bytes((20, 80, 150)) * width * height
        run_encoder(raw_video_args(width, height, path), data=frame * FPS)
        validate_mp4(path)
        # The decoder must successfully read all encoded frames.
        run_encoder(["-hide_banner", "-loglevel", "error", "-xerror", "-i", str(path),
                     "-map", "0:v:0", "-f", "null", "-"])
