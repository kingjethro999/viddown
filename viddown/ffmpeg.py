"""Optional FFmpeg helpers: audio extraction/conversion after download."""
from __future__ import annotations
import shutil, subprocess
from pathlib import Path
from .errors import DownloadError, UnsupportedError, ValidationError

AUDIO_FORMATS = {"mp3", "aac", "wav", "opus", "flac", "m4a"}

def find_ffmpeg() -> str | None: return shutil.which("ffmpeg")

def _run_ffmpeg(cmd: list[str]):
    try:
        return subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        raise UnsupportedError(f"could not run ffmpeg ({cmd[0]}): {exc}") from exc

def build_audio_command(ffmpeg: str, src, dest, audio_format: str, quality: int | None = None) -> list[str]:
    fmt = audio_format.lower().lstrip(".")
    if fmt not in AUDIO_FORMATS: raise ValidationError(f"unsupported audio format {audio_format!r}; choose from {sorted(AUDIO_FORMATS)}")
    codec = {"mp3": ["-codec:a", "libmp3lame", "-q:a", "2"], "m4a": ["-codec:a", "aac"],
             "aac": ["-codec:a", "aac"], "wav": ["-codec:a", "pcm_s16le"],
             "flac": ["-codec:a", "flac"], "opus": ["-codec:a", "libopus", "-q:a", "2"]}[fmt]
    if quality is not None:
        if not isinstance(quality, int) or not 0 <= quality <= 10:
            raise ValidationError(f"audio quality must be an integer 0-10, got {quality!r}")
        if "-q:a" in codec: codec[codec.index("-q:a") + 1] = str(quality)
    return [ffmpeg, "-y", "-i", str(src), "-vn", *codec, str(dest)]

def extract_audio(src, dest, audio_format: str = "mp3", ffmpeg: str | None = None, quality: int | None = None) -> Path:
    exe = ffmpeg or find_ffmpeg()
    if not exe: raise UnsupportedError("--extract-audio needs ffmpeg on PATH (install ffmpeg, or download without it)")
    dest = Path(dest)
    proc = _run_ffmpeg(build_audio_command(exe, src, dest, audio_format, quality))
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise DownloadError(f"ffmpeg audio extraction failed:\n" + "\n".join(tail))
    return dest


def embed_subtitles(video_src, subtitle_src, dest, ffmpeg: str | None = None) -> Path:
    """Mux a subtitle file into an MP4 (mov_text); source files are kept."""
    exe = ffmpeg or find_ffmpeg()
    if not exe: raise UnsupportedError("--embed-subs needs ffmpeg on PATH (install ffmpeg)")
    dest = Path(dest)
    cmd = [exe, "-y", "-i", str(video_src), "-i", str(subtitle_src),
           "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text", str(dest)]
    proc = _run_ffmpeg(cmd)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise DownloadError("ffmpeg subtitle embedding failed:\n" + "\n".join(tail))
    return dest


def convert_subtitle(src, dest, subtitle_format: str, ffmpeg: str | None = None) -> Path:
    """Convert a subtitle file with ffmpeg (vtt/srt/ass by destination ext)."""
    exe = ffmpeg or find_ffmpeg()
    if not exe: raise UnsupportedError("--convert-subs needs ffmpeg on PATH (install ffmpeg)")
    dest = Path(dest)
    proc = _run_ffmpeg([exe, "-y", "-i", str(src), str(dest)])
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise DownloadError("ffmpeg subtitle conversion failed:\n" + "\n".join(tail))
    return dest
