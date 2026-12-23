#!/usr/bin/env python3
"""Generate the StudyTracker academic application icon.

Draws a dark charcoal plaque with a double antique-brass hairline and a
classic serif monogram, then writes a multi-resolution .ico and a 256 px .png.
"""

from __future__ import annotations

import io
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter, QPainterPath, QPen

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "studytracker" / "assets"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)

COLOR_BG = QColor("#111317")
COLOR_BRASS = QColor("#B8924A")
COLOR_IVORY = QColor("#E8E4DC")

SERIF_CANDIDATES = (
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
    "C:/Windows/Fonts/times.ttf",
    "C:/Windows/Fonts/timesbd.ttf",
    "/Library/Fonts/Times New Roman.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
)


def _ensure_app() -> QGuiApplication:
    app = QGuiApplication.instance()
    if app is None:
        app = QGuiApplication(sys.argv[:1])
    return app


def _serif_family() -> str:
    for path in SERIF_CANDIDATES:
        if Path(path).is_file():
            font_id = QFontDatabase.addApplicationFont(path)
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                return families[0]
    for family in ("Times New Roman", "Liberation Serif", "Tinos", "Nimbus Roman", "FreeSerif"):
        if family in QFontDatabase.families():
            return family
    return "serif"


def _stroke_width(size: int) -> float:
    if size <= 32:
        return 1.0
    if size <= 48:
        return 1.15
    if size <= 128:
        return 1.5
    return 2.0


def render_icon(size: int, family: str) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    radius = max(1.5, size * (0.12 if size <= 24 else 0.145))
    plaque = QPainterPath()
    plaque.addRoundedRect(QRectF(0.5, 0.5, size - 1.0, size - 1.0), radius, radius)
    painter.fillPath(plaque, COLOR_BG)

    stroke = _stroke_width(size)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(COLOR_BRASS)
    pen.setWidthF(stroke)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    pen.setCapStyle(Qt.PenCapStyle.SquareCap)
    painter.setPen(pen)

    # At 16–24 px a double hairline collapses; keep one crisp brass rule so the
    # monogram stays readable on the taskbar and in the Start Menu.
    if size <= 24:
        inset = 1.5 if size <= 16 else 2.0
        frame_radius = max(1.0, radius - inset * 0.45)
        frame = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
        painter.drawRoundedRect(frame, frame_radius, frame_radius)
        letter_scale = 0.75 if size <= 16 else 0.62
    else:
        outer_inset = max(2.0, size * 0.078)
        inner_gap = max(2.0, size * 0.038)
        outer_radius = max(1.2, radius - outer_inset * 0.55)
        inner_radius = max(1.0, outer_radius - inner_gap * 0.7)
        outer = QRectF(
            outer_inset,
            outer_inset,
            size - 2 * outer_inset,
            size - 2 * outer_inset,
        )
        inner_inset = outer_inset + inner_gap
        inner = QRectF(
            inner_inset,
            inner_inset,
            size - 2 * inner_inset,
            size - 2 * inner_inset,
        )
        painter.drawRoundedRect(outer, outer_radius, outer_radius)
        painter.drawRoundedRect(inner, inner_radius, inner_radius)
        letter_scale = 0.54 if size <= 32 else 0.56

    font = QFont(family)
    font.setStyleHint(QFont.StyleHint.Serif)
    font.setWeight(QFont.Weight.Normal)
    font.setPixelSize(max(10, int(round(size * letter_scale))))
    painter.setFont(font)
    painter.setPen(COLOR_IVORY)

    # Optical centering: a capital S sits slightly high in a square plaque.
    text_rect = QRectF(0, size * 0.03, size, size)
    painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignCenter), "S")
    painter.end()
    return image


def qimage_to_pil(image: QImage) -> Image.Image:
    converted = image.convertToFormat(QImage.Format.Format_RGBA8888)
    buffer = QByteArray()
    device = QBuffer(buffer)
    device.open(QIODevice.OpenModeFlag.WriteOnly)
    converted.save(device, "PNG")
    device.close()
    return Image.open(io.BytesIO(bytes(buffer))).convert("RGBA")


def _png_bytes(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _bmp_icon_bytes(image: Image.Image) -> bytes:
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.tobytes()

    xor = bytearray()
    for y in range(height - 1, -1, -1):
        row = y * width * 4
        for x in range(width):
            i = row + x * 4
            r, g, b, a = pixels[i : i + 4]
            xor += bytes((b, g, r, a))

    and_stride = ((width + 31) // 32) * 4
    mask = bytearray()
    for y in range(height - 1, -1, -1):
        row_mask = bytearray(and_stride)
        row = y * width * 4
        for x in range(width):
            alpha = pixels[row + x * 4 + 3]
            if alpha < 128:
                row_mask[x // 8] |= 0x80 >> (x % 8)
        mask += row_mask

    header = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        height * 2,
        1,
        32,
        0,
        len(xor) + len(mask),
        0,
        0,
        0,
        0,
    )
    return header + xor + mask


def write_ico(path: Path, images: dict[int, Image.Image]) -> None:
    entries: list[tuple[int, bytes]] = []
    for size in ICO_SIZES:
        payload = _png_bytes(images[size]) if size >= 256 else _bmp_icon_bytes(images[size])
        entries.append((size, payload))

    count = len(entries)
    offset = 6 + 16 * count
    directory = bytearray(struct.pack("<HHH", 0, 1, count))
    blobs = bytearray()
    for size, payload in entries:
        stored = 0 if size >= 256 else size
        directory += struct.pack(
            "<BBBBHHII",
            stored,
            stored,
            0,
            0,
            1,
            32,
            len(payload),
            offset,
        )
        blobs += payload
        offset += len(payload)

    path.write_bytes(bytes(directory) + bytes(blobs))


def main() -> None:
    _ensure_app()
    family = _serif_family()
    ASSETS.mkdir(parents=True, exist_ok=True)

    rendered: dict[int, Image.Image] = {}
    for size in ICO_SIZES:
        rendered[size] = qimage_to_pil(render_icon(size, family))

    png_path = ASSETS / "studytracker.png"
    ico_path = ASSETS / "studytracker.ico"
    rendered[256].save(png_path, format="PNG")
    write_ico(ico_path, rendered)
    print(f"wrote {png_path} ({png_path.stat().st_size} bytes)")
    print(f"wrote {ico_path} ({ico_path.stat().st_size} bytes)")
    print(f"serif family: {family}")


if __name__ == "__main__":
    main()
