from __future__ import annotations

from pathlib import Path
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QPointF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPen

ROOT_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"

ICO_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def build_ico_from_png(png_path: Path, ico_path: Path) -> None:
    source = QImage(str(png_path))
    if source.isNull():
        raise RuntimeError(f"Failed to load source icon image: {png_path}")

    frames: list[tuple[int, bytes]] = []
    for size in ICO_SIZES:
        scaled = source.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        canvas = QImage(size, size, QImage.Format.Format_ARGB32)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        x = (size - scaled.width()) // 2
        y = (size - scaled.height()) // 2
        painter.drawImage(x, y, scaled)
        painter.end()

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        canvas.save(buf, "PNG")
        frames.append((size, bytes(buf.data())))

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()

    for size, png_bytes in frames:
        dim = 0 if size >= 256 else size
        entry = struct.pack(
            "<BBBBHHII",
            dim,            # bWidth
            dim,            # bHeight
            0,              # bColorCount
            0,              # bReserved
            1,              # wPlanes
            32,             # wBitCount
            len(png_bytes), # dwBytesInRes
            offset,         # dwImageOffset
        )
        entries.extend(entry)
        payload.extend(png_bytes)
        offset += len(png_bytes)

    ico_path.parent.mkdir(parents=True, exist_ok=True)
    ico_path.write_bytes(header + bytes(entries) + bytes(payload))


def build_arrow_icon(output_path: Path, direction: str) -> None:
    size = 24
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor("#334155"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    path = QPainterPath()
    if direction == "up":
        path.moveTo(QPointF(6.5, 14.5))
        path.lineTo(QPointF(12.0, 8.5))
        path.lineTo(QPointF(17.5, 14.5))
    else:
        path.moveTo(QPointF(6.5, 9.5))
        path.lineTo(QPointF(12.0, 15.5))
        path.lineTo(QPointF(17.5, 9.5))

    painter.drawPath(path)
    painter.end()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), "PNG")


def main() -> int:
    app = QGuiApplication.instance()
    if app is None:
        app = QGuiApplication([])

    png_icon = ASSETS_DIR / "app-icon.png"
    ico_icon = ASSETS_DIR / "app-icon.ico"
    build_ico_from_png(png_icon, ico_icon)
    build_arrow_icon(ICONS_DIR / "arrow-up.png", "up")
    build_arrow_icon(ICONS_DIR / "arrow-down.png", "down")
    print(f"Generated {ico_icon} and spinbox chevron icons in {ICONS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())