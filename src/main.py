import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from studio import APP_NAME, media, web
from studio.dsp import Settings, render
from studio.style import STYLE
from studio.window import MainWindow


def resource(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent / "assets"))
    return str(base / name)


def self_test(source, destination):
    if "://" in source:
        _, audio, sample_rate = web.fetch(source)
        subprocess.run([web.deno_path(), "--version"], check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        audio, sample_rate = media.decode(source)
    settings = Settings(speed=0.85, reverb_enabled=True, bass_enabled=True)
    media.encode(render(audio, sample_rate, settings), sample_rate, destination)
    return 0


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--selftest":
        try:
            return self_test(sys.argv[2], sys.argv[3])
        except Exception:
            return 1
    application = QApplication(sys.argv)
    application.setApplicationName(APP_NAME)
    application.setStyle("Fusion")
    application.setStyleSheet(STYLE)
    application.setWindowIcon(QIcon(resource("icon.ico")))
    window = MainWindow()
    window.show()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        window.load(sys.argv[1])
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
