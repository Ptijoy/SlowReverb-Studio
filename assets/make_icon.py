import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

SIZES = (16, 24, 32, 48, 64, 128, 256)


def draw(size):
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 256, size / 256)
    painter.setPen(Qt.NoPen)
    gradient = QLinearGradient(0, 0, 256, 256)
    gradient.setColorAt(0, QColor("#7c4dff"))
    gradient.setColorAt(1, QColor("#22d3ee"))
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(8, 8, 240, 240), 56, 56)
    painter.setBrush(QColor("white"))
    for index, height in enumerate((64, 124, 172, 100, 56)):
        painter.drawRoundedRect(QRectF(48 + index * 35, 128 - height / 2, 20, height), 10, 10)
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data.data())


def main():
    images = [(size, draw(size)) for size in SIZES]
    offset = 6 + 16 * len(images)
    header = struct.pack("<HHH", 0, 1, len(images))
    for size, data in images:
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    Path(__file__).with_name("icon.ico").write_bytes(header + b"".join(data for _, data in images))


if __name__ == "__main__":
    main()
