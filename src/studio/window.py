import threading
from pathlib import Path

import sounddevice as sd
from PySide6.QtCore import QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from . import APP_NAME, media, web
from .dsp import BASS_MAX_DB, PRESETS, SPEED_MAX, SPEED_MIN, Cancelled, Settings, render
from .player import Player
from .widgets import DropZone, Waveform


class Task(QThread):
    succeeded = Signal(object)
    failed = Signal(str)
    progressed = Signal(int)

    def __init__(self, job, parent):
        super().__init__(parent)
        self._job = job
        self.cancel = threading.Event()

    def run(self):
        try:
            self.succeeded.emit(self._job(self))
        except Cancelled:
            self.failed.emit("")
        except MemoryError:
            self.failed.emit("Mémoire insuffisante pour traiter ce fichier.")
        except Exception as error:
            self.failed.emit(str(error))


def format_time(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes}:{seconds:02d}"


def card():
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)
    return frame, layout


def label(text, name):
    widget = QLabel(text)
    widget.setObjectName(name)
    return widget


def button(text, handler, name=None, checkable=False):
    widget = QPushButton(text)
    widget.setFocusPolicy(Qt.TabFocus)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setCheckable(checkable)
    if name:
        widget.setObjectName(name)
    widget.clicked.connect(handler)
    return widget


def slider(minimum, maximum, value):
    widget = QSlider(Qt.Horizontal)
    widget.setRange(minimum, maximum)
    widget.setValue(value)
    return widget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        self.setMinimumSize(720, 750)
        self.resize(820, 810)

        self.player = Player()
        self.audio = None
        self.sample_rate = 0
        self.source = None
        self.title = ""
        self.folder = None
        self.task = None

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        layout.addWidget(label(APP_NAME, "appTitle"))
        self.drop_zone = DropZone()
        self.drop_zone.browse.connect(self.browse)
        layout.addWidget(self.drop_zone)
        layout.addLayout(self._build_url_row())
        layout.addWidget(self._build_player())
        layout.addWidget(self._build_effects())
        layout.addStretch()
        layout.addLayout(self._build_export())

        QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play)
        QShortcut(QKeySequence.Open, self, self.browse)
        QShortcut(QKeySequence("Ctrl+E"), self, self.export)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(33)
        self.apply_settings()
        self.update_enabled()

    def _build_url_row(self):
        row = QHBoxLayout()
        self.url_field = QLineEdit()
        self.url_field.setPlaceholderText("Ou collez un lien (YouTube, SoundCloud…) pour l'envoyer au mixeur")
        self.url_field.setClearButtonEnabled(True)
        self.url_field.returnPressed.connect(self.load_url)
        self.url_field.textChanged.connect(lambda _: self.update_enabled())
        self.url_button = button("Convertir", self.load_url)
        row.addWidget(self.url_field, 1)
        row.addWidget(self.url_button)
        return row

    def _build_player(self):
        frame, layout = card()
        self.waveform = Waveform()
        self.waveform.seeked.connect(self.seek_ratio)
        layout.addWidget(self.waveform)
        row = QHBoxLayout()
        self.play_button = button("▶  Lecture", self.toggle_play, "play")
        self.stop_button = button("■  Stop", self.stop)
        self.time_label = label("0:00 / 0:00", "muted")
        self.volume = slider(0, 100, 90)
        self.volume.setFixedWidth(120)
        self.volume.valueChanged.connect(lambda value: setattr(self.player, "volume", value / 100))
        row.addWidget(self.play_button)
        row.addWidget(self.stop_button)
        row.addSpacing(8)
        row.addWidget(self.time_label)
        row.addStretch()
        row.addWidget(label("Volume", "muted"))
        row.addWidget(self.volume)
        layout.addLayout(row)
        return frame

    def _build_effects(self):
        frame, layout = card()
        layout.addWidget(label("Effets", "section"))

        presets = QHBoxLayout()
        self.preset_buttons = {}
        for name in PRESETS:
            widget = button(name, lambda _=False, n=name: self.choose_preset(n), checkable=True)
            self.preset_buttons[name] = widget
            presets.addWidget(widget)
        layout.addLayout(presets)

        self.speed = slider(round(SPEED_MIN * 100), round(SPEED_MAX * 100), 100)
        self.speed_value = label("", "value")
        speed_title = label("Vitesse / pitch", "section")
        speed_title.setMinimumWidth(130)
        layout.addLayout(self._slider_row(speed_title, self.speed, self.speed_value))

        self.reverb_check = QCheckBox("Réverb")
        self.reverb_slider = slider(0, 100, 35)
        self.reverb_value = label("", "value")
        layout.addLayout(self._slider_row(self.reverb_check, self.reverb_slider, self.reverb_value))

        self.bass_check = QCheckBox("Bass Boost")
        self.bass_slider = slider(0, round(BASS_MAX_DB * 2), 12)
        self.bass_value = label("", "value")
        layout.addLayout(self._slider_row(self.bass_check, self.bass_slider, self.bass_value))

        for widget in (self.speed, self.reverb_slider, self.bass_slider):
            widget.valueChanged.connect(self.apply_settings)
        for widget in (self.reverb_check, self.bass_check):
            widget.toggled.connect(self.apply_settings)
        return frame

    def _slider_row(self, title, control, value):
        title.setFixedWidth(140)
        row = QHBoxLayout()
        row.addWidget(title)
        row.addWidget(control, 1)
        value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(value)
        return row

    def _build_export(self):
        layout = QVBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        row = QHBoxLayout()
        self.status = label("Importez un fichier pour commencer.", "muted")
        self.status.setWordWrap(True)
        self.format = QComboBox()
        self.format.addItem("MP3 · 320 kbps", ".mp3")
        self.format.addItem("WAV · 24 bits", ".wav")
        self.cancel_button = button("Annuler", self.cancel_task)
        self.cancel_button.hide()
        self.export_button = button("Exporter la musique", self.export, "primary")
        row.addWidget(self.status, 1)
        row.addWidget(self.cancel_button)
        row.addWidget(self.format)
        row.addWidget(self.export_button)
        layout.addLayout(row)
        return layout

    def choose_preset(self, name):
        if name == "Normal":
            self.reverb_check.setChecked(False)
            self.bass_check.setChecked(False)
            self.reverb_slider.setValue(35)
            self.bass_slider.setValue(12)
        self.speed.setValue(round(PRESETS[name] * 100))
        self.apply_settings()

    def settings(self):
        return Settings(
            speed=self.speed.value() / 100,
            reverb_enabled=self.reverb_check.isChecked(),
            reverb_amount=self.reverb_slider.value() / 100,
            bass_enabled=self.bass_check.isChecked(),
            bass_db=self.bass_slider.value() / 2,
        )

    def apply_settings(self):
        settings = self.settings()
        self.player.settings = settings
        self.speed_value.setText(f"{settings.speed:.2f}×")
        self.reverb_value.setText(f"{round(settings.reverb_amount * 100)} %")
        self.bass_value.setText(f"+{settings.bass_db:.1f} dB")
        self.reverb_slider.setEnabled(settings.reverb_enabled)
        self.bass_slider.setEnabled(settings.bass_enabled)
        for name, widget in self.preset_buttons.items():
            matches = abs(PRESETS[name] - settings.speed) < 0.001
            if name == "Normal":
                matches = matches and not settings.reverb_enabled and not settings.bass_enabled
            widget.setChecked(matches)

    def browse(self):
        if self.task:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Importer un fichier", "", "Audio et vidéo (*.mp4 *.mp3 *.wav)"
        )
        if path:
            self.load(path)

    def load(self, path):
        if self.task:
            return
        self.player.pause()
        self.status.setText("Extraction de l'audio…")
        self.progress.setRange(0, 0)

        def job(task):
            source = Path(path)
            return (source, source.name, source.stem, source.parent, *media.decode(source))

        self.start_task(job, self.loaded)

    def load_url(self):
        text = self.url_field.text().strip()
        if self.task or not text:
            return
        self.player.pause()
        music = Path(QStandardPaths.writableLocation(QStandardPaths.MusicLocation))

        def job(task):
            name, audio, sample_rate = web.fetch(
                text,
                progress=lambda ratio: task.progressed.emit(int(ratio * 100)),
                cancelled=task.cancel.is_set,
            )
            return (None, name, name, music, audio, sample_rate)

        def done(result):
            self.url_field.clear()
            self.loaded(result)

        self.status.setText("Récupération de l'audio depuis le lien…")
        self.progress.setRange(0, 0)
        self.cancel_button.show()
        self.start_task(job, done)

    def show_progress(self, value):
        self.progress.setRange(0, 100)
        self.progress.setValue(value)

    def loaded(self, result):
        self.source, name, self.title, self.folder, self.audio, self.sample_rate = result
        self.player.load(self.audio, self.sample_rate)
        self.waveform.set_audio(self.audio)
        self.drop_zone.title.setTextFormat(Qt.PlainText)
        self.drop_zone.title.setText(name)
        duration = format_time(len(self.audio) / self.sample_rate)
        self.drop_zone.subtitle.setText(f"{duration} · {self.sample_rate / 1000:g} kHz · déposez un autre fichier pour remplacer")
        self.status.setText("Prêt. Espace pour lire ou mettre en pause.")

    def export(self):
        if self.audio is None or self.task:
            return
        extension = self.format.currentData()
        suggestion = self.folder / f"{self.title} (modifié){extension}"
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter la musique", str(suggestion), f"{extension[1:].upper()} (*{extension})"
        )
        if not path:
            return
        destination = Path(path)
        if destination.suffix.lower() != extension:
            destination = destination.with_name(destination.name + extension)
            if destination.exists() and QMessageBox.question(
                self, APP_NAME, f"Remplacer {destination.name} ?"
            ) != QMessageBox.Yes:
                return
        if self.source and destination.resolve() == self.source.resolve():
            QMessageBox.warning(self, APP_NAME, "Choisissez un autre nom que le fichier source.")
            return
        audio, sample_rate, settings = self.audio, self.sample_rate, self.settings()

        def job(task):
            output = render(
                audio, sample_rate, settings,
                progress=lambda ratio: task.progressed.emit(int(ratio * 80)),
                cancelled=task.cancel.is_set,
            )
            task.progressed.emit(85)
            media.encode(output, sample_rate, destination, task.cancel.is_set)
            return destination

        self.status.setText("Export en cours…")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.cancel_button.show()
        self.start_task(job, lambda saved: self.status.setText(f"Exporté : {saved}"))

    def cancel_task(self):
        if self.task:
            self.task.cancel.set()
            self.status.setText("Annulation…")

    def start_task(self, job, on_success):
        self.task = Task(job, self)
        self.task.progressed.connect(self.show_progress)
        self.task.succeeded.connect(on_success)
        self.task.failed.connect(self.task_failed)
        self.task.finished.connect(self.task_finished)
        self.progress.show()
        self.update_enabled()
        self.task.start()

    def task_failed(self, message):
        if not message:
            self.status.setText("Opération annulée.")
            return
        self.status.setText(message)
        QMessageBox.warning(self, APP_NAME, message)

    def task_finished(self):
        self.task.deleteLater()
        self.task = None
        self.progress.hide()
        self.cancel_button.hide()
        self.update_enabled()

    def update_enabled(self):
        ready = self.audio is not None
        idle = self.task is None
        for widget in (self.play_button, self.stop_button, self.waveform):
            widget.setEnabled(ready)
        self.export_button.setEnabled(ready and idle)
        self.format.setEnabled(idle)
        self.url_field.setEnabled(idle)
        self.url_button.setEnabled(idle and bool(self.url_field.text().strip()))

    def toggle_play(self):
        if self.audio is None:
            return
        if self.player.playing:
            self.player.pause()
            return
        try:
            self.player.play()
        except sd.PortAudioError as error:
            QMessageBox.warning(self, APP_NAME, f"Aucune sortie audio disponible.\n{error}")

    def stop(self):
        self.player.stop()

    def seek_ratio(self, ratio):
        if self.audio is not None:
            self.player.seek(ratio * len(self.audio))

    def refresh(self):
        self.player.check_device()
        self.play_button.setText("❚❚  Pause" if self.player.playing else "▶  Lecture")
        if self.audio is None:
            return
        position = self.player.position
        rate = self.sample_rate * self.player.settings.speed
        self.waveform.set_ratio(position / len(self.audio))
        self.time_label.setText(f"{format_time(position / rate)} / {format_time(len(self.audio) / rate)}")

    def _dropped_path(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile() and url.toLocalFile().lower().endswith(media.INPUT_EXTENSIONS):
                return url.toLocalFile()
        return None

    def dragEnterEvent(self, event):
        if not self.task and self._dropped_path(event):
            event.acceptProposedAction()
            self.drop_zone.set_active(True)

    def dragLeaveEvent(self, event):
        self.drop_zone.set_active(False)

    def dropEvent(self, event):
        self.drop_zone.set_active(False)
        path = self._dropped_path(event)
        if path:
            event.acceptProposedAction()
            self.load(path)

    def closeEvent(self, event):
        self.timer.stop()
        if self.task:
            self.task.cancel.set()
            self.task.wait()
        self.player.close()
        super().closeEvent(event)
