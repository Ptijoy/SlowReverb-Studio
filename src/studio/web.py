import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import media
from .dsp import Cancelled

_RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.IGNORECASE)


class _SilentLogger:
    def debug(self, message):
        pass

    info = warning = error = debug


def deno_path():
    if getattr(sys, "frozen", False):
        return str(Path(sys._MEIPASS) / "deno.exe")
    import deno

    return deno.find_deno_bin()


def normalize_url(text):
    url = text.strip()
    if url and "://" not in url:
        url = "https://" + url
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc or any(c.isspace() for c in url):
        raise media.MediaError("Collez un lien web valide (http ou https).")
    return url


def safe_name(title):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title or "")
    name = " ".join(name.split())[:120].rstrip(" .")
    if not name:
        return "audio"
    return f"_{name}" if _RESERVED.match(name) else name


def _explain(error):
    detail = re.sub(r"\x1b\[[0-9;]*m", "", str(error)).replace("ERROR: ", "").strip()
    return f"Impossible de récupérer ce lien. {detail[:300]}"


def fetch(text, progress=None, cancelled=None):
    import yt_dlp

    url = normalize_url(text)
    rejected = []

    def check_cancel():
        if cancelled and cancelled():
            raise yt_dlp.utils.DownloadCancelled()

    def on_progress(status):
        check_cancel()
        total = status.get("total_bytes") or status.get("total_bytes_estimate")
        if progress and total:
            progress(min(status.get("downloaded_bytes", 0) / total, 1.0))

    def accept(info, *, incomplete=False):
        check_cancel()
        if info.get("is_live"):
            rejected.append("Les diffusions en direct ne sont pas prises en charge.")
        elif (info.get("duration") or 0) > media.MAX_MINUTES * 60:
            rejected.append(f"Audio trop long (maximum {media.MAX_MINUTES} minutes).")
        else:
            return None
        return rejected[-1]

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        options = {
            "format": "bestaudio/best",
            "outtmpl": str(Path(folder) / "source.%(ext)s"),
            "noplaylist": True,
            "playlist_items": "1",
            "quiet": True,
            "noprogress": True,
            "logger": _SilentLogger(),
            "cachedir": False,
            "socket_timeout": 20,
            "max_filesize": 1024**3,
            "match_filter": accept,
            "progress_hooks": [on_progress],
            "ffmpeg_location": media.ffmpeg_path(),
            "js_runtimes": {"deno": {"path": deno_path()}},
        }
        try:
            with yt_dlp.YoutubeDL(options) as downloader:
                info = downloader.extract_info(url, download=True)
        except yt_dlp.utils.DownloadCancelled:
            raise Cancelled()
        except yt_dlp.utils.YoutubeDLError as error:
            raise media.MediaError(_explain(error))
        if cancelled and cancelled():
            raise Cancelled()

        files = [f for f in Path(folder).iterdir() if f.is_file() and f.suffix not in (".part", ".ytdl")]
        if not files:
            raise media.MediaError(rejected[-1] if rejected else "Aucun audio téléchargeable à cette adresse.")
        if info.get("entries") is not None:
            info = next((entry for entry in info["entries"] if entry), info)
        audio, sample_rate = media.decode(max(files, key=lambda f: f.stat().st_size), any_format=True)
    return safe_name(info.get("title")), audio, sample_rate
