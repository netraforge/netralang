import math
import struct
import zlib
from pathlib import Path

SIZE = 256
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "netraforge.ico"


def _inside_rounded_square(x, y, radius):
    nearest_x = min(max(x, radius), SIZE - radius)
    nearest_y = min(max(y, radius), SIZE - radius)
    return (x - nearest_x) ** 2 + (y - nearest_y) ** 2 <= radius**2


def _distance_to_segment(px, py, start, end):
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_squared = dx * dx + dy * dy
    ratio = ((px - start[0]) * dx + (py - start[1]) * dy) / length_squared
    ratio = min(1.0, max(0.0, ratio))
    nearest_x = start[0] + ratio * dx
    nearest_y = start[1] + ratio * dy
    return math.hypot(px - nearest_x, py - nearest_y)


def _png_chunk(kind, data):
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload))


def make_icon():
    pixels = bytearray()
    strokes = (
        ((69, 190), (69, 66)),
        ((69, 66), (187, 190)),
        ((187, 190), (187, 66)),
    )
    for y in range(SIZE):
        pixels.append(0)
        for x in range(SIZE):
            if not _inside_rounded_square(x, y, 48):
                pixels.extend((0, 0, 0, 0))
                continue

            blend = (x + y) / (2 * SIZE)
            red = round(24 + (40 - 24) * blend)
            green = round(78 + (109 - 78) * blend)
            blue = round(214 + (248 - 214) * blend)

            if any(_distance_to_segment(x, y, start, end) <= 16 for start, end in strokes):
                red, green, blue = 255, 255, 255

            if 114 <= x <= 143 and 204 <= y <= 233 and abs(x - 128) + abs(y - 218) <= 19:
                red, green, blue = 116, 231, 173

            pixels.extend((red, green, blue, 255))

    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0),
        )
        + _png_chunk(b"IDAT", zlib.compress(bytes(pixels), level=9))
        + _png_chunk(b"IEND", b"")
    )
    icon_header = struct.pack("<HHH", 0, 1, 1)
    image_entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(icon_header + image_entry + png)


if __name__ == "__main__":
    make_icon()
