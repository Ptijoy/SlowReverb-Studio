import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from .dsp import Cancelled

INPUT_EXTENSIONS = (".mp4", ".mp3", ".wav")
MAX_MINUTES = 60
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class MediaError(Exception):
    pass


def ffmpeg_path():
    if getattr(sys, "frozen", False):
        return str(Path(sys._MEIPASS) / "ffmpeg.exe")
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _run(arguments):
    return subprocess.run(
        [ffmpeg_path(), "-hide_banner", "-nostdin", *arguments],
        capture_output=True,
        creationflags=_NO_WINDOW,
    )


def decode(path, any_format=False):
    path = Path(path)
    if not any_format and path.suffix.lower() not in INPUT_EXTENSIONS:
        raise MediaError("Format non pris en charge. Choisissez un fichier .mp4, .mp3 ou .wav.")
    if not path.is_file():
        raise MediaError("Fichier introuvable.")

    info = _run(["-i", str(path)]).stderr.decode("utf-8", "replace")
    stream = re.search(r"Stream #.*?Audio:.*?(\d+) Hz", info)
    if not stream:
        raise MediaError("Aucune piste audio lisible dans ce fichier.")
    sample_rate = int(stream.group(1))
    if sample_rate not in (44100, 48000):
        sample_rate = 48000

    result = _run([
        "-v", "error", "-i", str(path), "-map", "0:a:0", "-vn",
        "-t", str(MAX_MINUTES * 60 + 1),
        "-ac", "2", "-ar", str(sample_rate), "-f", "f32le", "pipe:1",
    ])
    audio = np.frombuffer(result.stdout, dtype=np.float32)
    if result.returncode != 0 or len(audio) < 2:
        raise MediaError("Impossible de décoder l'audio. Le fichier est peut-être endommagé.")
    audio = audio[: len(audio) // 2 * 2].reshape(-1, 2)
    if len(audio) > MAX_MINUTES * 60 * sample_rate:
        raise MediaError(f"Fichier trop long (maximum {MAX_MINUTES} minutes).")
    return np.nan_to_num(audio), sample_rate


def encode(audio, sample_rate, destination, cancelled=None):
    destination = Path(destination)
    formats = {
        ".mp3": ["-c:a", "libmp3lame", "-b:a", "320k", "-f", "mp3"],
        ".wav": ["-c:a", "pcm_s24le", "-f", "wav"],
    }
    codec = formats.get(destination.suffix.lower())
    if codec is None:
        raise MediaError("Le format d'export doit être .mp3 ou .wav.")

    handle, temporary = tempfile.mkstemp(suffix=".part", dir=destination.parent)
    os.close(handle)
    try:
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(
                [
                    ffmpeg_path(), "-hide_banner", "-v", "error", "-y",
                    "-f", "f32le", "-ar", str(sample_rate), "-ac", "2", "-i", "pipe:0",
                    *codec, temporary,
                ],
                stdin=subprocess.PIPE,
                stderr=errors,
                creationflags=_NO_WINDOW,
            )
            try:
                for start in range(0, len(audio), 65536):
                    if cancelled and cancelled():
                        raise Cancelled()
                    process.stdin.write(audio[start : start + 65536].astype(np.float32).tobytes())
                process.stdin.close()
                process.wait()
            except OSError:
                process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if not process.stdin.closed:
                    try:
                        process.stdin.close()
                    except OSError:
                        pass
            if process.returncode != 0:
                errors.seek(0)
                detail = errors.read().decode("utf-8", "replace").strip()[-300:]
                raise MediaError(f"L'export a échoué. {detail}")
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
