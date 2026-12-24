import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget


class Waveform(QWidget):
    seeked = Signal(float)

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(96)
        self.setCursor(Qt.PointingHandCursor)
        self._peaks = None
        self._ratio = 0.0

    def set_audio(self, audio):
        count = 1200
        mono = np.abs(audio).max(axis=1)
        if len(mono) < count:
            mono = np.pad(mono, (0, count - len(mono)))
        edges = np.linspace(0, len(mono), count + 1).astype(int)
        peaks = np.maximum.reduceat(mono, edges[:-1])
        self._peaks = peaks / max(float(peaks.max()), 1e-6)
        self._ratio = 0.0
        self.update()

    def set_ratio(self, ratio):
        ratio = min(max(ratio, 0.0), 1.0)
        if ratio != self._ratio:
            self._ratio = ratio
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        width, height = self.width(), self.height()
        if self._peaks is None:
            painter.setBrush(QColor("#2a2d3a"))
            painter.drawRoundedRect(QRectF(0, height / 2 - 1, width, 2), 1, 1)
            return
        played = QLinearGradient(0, 0, width, 0)
        played.setColorAt(0, QColor("#8b5cf6"))
        played.setColorAt(1, QColor("#22d3ee"))
        step, bar = 5, 3
        total = max(width // step, 1)
        for index in range(total):
            low = index * len(self._peaks) // total
            high = max((index + 1) * len(self._peaks) // total, low + 1)
            size = max(float(self._peaks[low:high].max()) * (height - 8), 3.0)
            x = index * step
            painter.setBrush(played if x / width < self._ratio else QColor("#343849"))
            painter.drawRoundedRect(QRectF(x, (height - size) / 2, bar, size), 1.5, 1.5)
        painter.setBrush(QColor("#f4f4f8"))
        painter.drawRoundedRect(QRectF(self._ratio * (width - 2), 0, 2, height), 1, 1)

    def _seek(self, event):
        if self._peaks is not None and self.width():
            ratio = min(max(event.position().x() / self.width(), 0.0), 1.0)
            self.set_ratio(ratio)
            self.seeked.emit(ratio)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._seek(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._seek(event)


class DropZone(QFrame):
    browse = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("dropZone")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(6)
        self.title = QLabel("Glissez-déposez un fichier ici")
        self.title.setObjectName("dropTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.subtitle = QLabel(".mp4 · .mp3 · .wav")
        self.subtitle.setObjectName("muted")
        self.subtitle.setAlignment(Qt.AlignCenter)
        button = QPushButton("Parcourir…")
        button.setFocusPolicy(Qt.TabFocus)
        button.clicked.connect(self.browse)
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)
        layout.addWidget(button, alignment=Qt.AlignCenter)

    def set_active(self, active):
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)
