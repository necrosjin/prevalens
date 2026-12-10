"""Draws the Prevalens icon (the severity x system grid, centre cell lit) and writes icon.ico.

Pure Python, no image libraries:  python make_icon.py
"""
import struct
import zlib
from pathlib import Path

INK = (28, 27, 25)
PAPER = (245, 242, 234)
ACCENT = (124, 192, 181)
SIZES = (16, 24, 32, 48, 64, 128, 256)
SUPER = 4  # supersampling for smooth edges


def inside_round_rect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def mix(a, b, t):
    return tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3))


def shapes():
    """(rect in a 32-unit space, colour) list: background, then the 3x3 cells."""
    out = [((0, 0, 32, 32, 7.5), INK)]
    for r in range(3):
        for c in range(3):
            x, y = 6.5 + c * 7, 6.5 + r * 7
            colour = ACCENT if (r, c) == (1, 1) else mix(INK, PAPER, 0.5)
            out.append(((x, y, x + 5, y + 5, 1.3), colour))
    return out


def render(size):
    scale = 32 / size
    rows = []
    items = shapes()
    for py in range(size):
        row = bytearray([0])  # PNG filter type 0
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(SUPER):
                for sx in range(SUPER):
                    x = (px + (sx + 0.5) / SUPER) * scale
                    y = (py + (sy + 0.5) / SUPER) * scale
                    colour = None
                    for (x0, y0, x1, y1, rad), col in items:
                        if inside_round_rect(x, y, x0, y0, x1, y1, rad):
                            colour = col
                    if colour is not None:
                        acc[0] += colour[0]; acc[1] += colour[1]; acc[2] += colour[2]; acc[3] += 1
            n = SUPER * SUPER
            if acc[3]:
                row += bytes((acc[0] // acc[3], acc[1] // acc[3], acc[2] // acc[3], round(255 * acc[3] / n)))
            else:
                row += b"\x00\x00\x00\x00"
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    images = [render(s) for s in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, png in zip(SIZES, images):
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    out = Path(__file__).with_name("icon.ico")
    out.write_bytes(header + entries + blobs)
    Path(__file__).with_name("icon.png").write_bytes(images[-1])
    print("Wrote", out)


if __name__ == "__main__":
    main()
