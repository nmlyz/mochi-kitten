#!/usr/bin/env python3
"""Mochi Kitten — a portrait of a kitten, drawn by a program.

Draws one 1024x1024 PNG portrait of a kitten (Mochi, 8 weeks old) and
writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Standard library only: no Pillow, no network, no fonts on disk. The
picture is drawn on a supersampled canvas with plain vector shapes
(ellipses, polygons, arcs), the caption is set with a small bitmap
face defined below, and the PNG file is encoded by hand (zlib).

Running the program twice writes byte-identical output.
"""

import hashlib
import math
import os
import struct
import zlib

W, H = 1024, 1024
SS = 2                      # supersampling factor
IW, IH = W * SS, H * SS     # internal canvas size

# --------------------------------------------------------------------------
# 5x7 bitmap face (only the glyphs the caption needs)
# --------------------------------------------------------------------------
FONT = {
    'm': (".....",
          ".....",
          "##.##",
          "#.#.#",
          "#.#.#",
          "#.#.#",
          "#.#.#"),
    'o': (".....",
          ".....",
          ".###.",
          "#...#",
          "#...#",
          "#...#",
          ".###."),
    'c': (".....",
          ".....",
          ".###.",
          "#....",
          "#....",
          "#....",
          ".###."),
    'h': ("#....",
          "#....",
          "####.",
          "#...#",
          "#...#",
          "#...#",
          "#...#"),
    'i': (".....",
          "..#..",
          ".....",
          "..#..",
          "..#..",
          "..#..",
          ".###."),
    '8': (".###.",
          "#...#",
          "#...#",
          ".###.",
          "#...#",
          "#...#",
          ".###."),
    'w': (".....",
          ".....",
          "#...#",
          "#...#",
          "#.#.#",
          "#.#.#",
          ".#.#."),
    'e': (".....",
          ".....",
          ".###.",
          "#...#",
          "#####",
          "#....",
          ".###."),
    'k': ("#...#",
          "#..#.",
          "#.#..",
          "##...",
          "#.#..",
          "#..#.",
          "#...#"),
    's': (".....",
          ".....",
          ".####",
          "#....",
          ".###.",
          "....#",
          "####."),
    'l': ("..#..",
          "..#..",
          "..#..",
          "..#..",
          "..#..",
          "..#..",
          ".###."),
    'd': ("....#",
          "....#",
          ".####",
          "#...#",
          "#...#",
          "#...#",
          ".####"),
    '.': (".....",
          ".....",
          ".....",
          ".....",
          ".....",
          ".##..",
          ".##.."),
    ' ': (".....",
          ".....",
          ".....",
          ".....",
          ".....",
          ".....",
          "....."),
}

CAPTION = "mochi . 8 weeks old"


def text_w(s, scale):
    """Width of s in 1024-space units at the given glyph scale."""
    return len(s) * (5 * scale + scale) - scale


# --------------------------------------------------------------------------
# Canvas: RGB bytearray, all coordinates in 1024-space, drawn at SSx
# --------------------------------------------------------------------------
class Canvas:
    def __init__(self, bg=None):
        self.buf = bytearray(IW * IH * 3)

    def _run(self, y, x0, x1, rgb):
        """Opaque horizontal run on internal row y (clamped)."""
        if y < 0 or y >= IH or x1 <= x0:
            return
        x0 = max(0, x0)
        x1 = min(IW, x1)
        if x1 <= x0:
            return
        i = (y * IW + x0) * 3
        n = x1 - x0
        self.buf[i:i + n * 3] = bytes(rgb) * n

    def _blend_run(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= IH or x1 <= x0:
            return
        x0 = max(0, x0)
        x1 = min(IW, x1)
        if x1 <= x0:
            return
        buf = self.buf
        ia = 1.0 - alpha
        r, g, b = rgb
        for x in range(x0, x1):
            i = (y * IW + x) * 3
            buf[i] = int(r * alpha + buf[i] * ia)
            buf[i + 1] = int(g * alpha + buf[i + 1] * ia)
            buf[i + 2] = int(b * alpha + buf[i + 2] * ia)

    def vgrad(self, top, bottom):
        """Vertical gradient over the whole canvas (opaque)."""
        buf = self.buf
        for y in range(IH):
            t = y / (IH - 1)
            rgb = (int(top[0] + (bottom[0] - top[0]) * t),
                   int(top[1] + (bottom[1] - top[1]) * t),
                   int(top[2] + (bottom[2] - top[2]) * t))
            i = y * IW * 3
            buf[i:i + IW * 3] = bytes(rgb) * IW

    def rect(self, x, y, w, h, rgb):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            self._run(yy, x0, x1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for yy in range(max(0, y0), min(IH, y1)):
            dy = (yy + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._run(yy, int(cx - dx), int(cx + dx), rgb)

    def ellipse_a(self, cx, cy, rx, ry, rgb, alpha):
        """Soft (alpha-blended) ellipse; use sparingly, it is per-pixel."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for yy in range(max(0, y0), min(IH, y1)):
            dy = (yy + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._blend_run(yy, int(cx - dx), int(cx + dx), rgb, alpha)

    def disc(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def disc_a(self, cx, cy, r, rgb, alpha):
        self.ellipse_a(cx, cy, r, r, rgb, alpha)

    def poly(self, pts, rgb):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(pts)
        for yy in range(max(0, y0), min(IH, y1)):
            xs = []
            for i in range(n):
                x0, yp0 = pts[i]
                x1, yp1 = pts[(i + 1) % n]
                if (yp0 <= yy < yp1) or (yp1 <= yy < yp0):
                    t = (yy - yp0) / (yp1 - yp0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._run(yy, int(xs[i]), int(xs[i + 1]), rgb)

    def line(self, x0, y0, x1, y1, rgb, w=2):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L == 0:
            self.disc(x0, y0, w / 2, rgb)
            return
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, rgb, w=3):
        """Arc from angle a0 to a1 (degrees, 0=east, positive clockwise
        in screen space) drawn as short line segments."""
        steps = max(2, int(abs(a1 - a0) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], rgb, w)
            prev = p

    def text(self, x, y, s, scale, rgb):
        for ch in s:
            g = FONT.get(ch, FONT[' '])
            for r, row in enumerate(g):
                for c, bit in enumerate(row):
                    if bit == '#':
                        self.rect(x + c * scale, y + r * scale,
                                  scale, scale, rgb)
            x += 6 * scale

    def downsample(self):
        """2x2 box average to 1024x1024 bytes."""
        out = bytearray(W * H * 3)
        buf = self.buf
        for oy in range(H):
            y0 = oy * SS
            orow = oy * W * 3
            for ox in range(W):
                x0 = ox * SS * 3
                i0 = (y0 * IW) * 3 + x0
                i1 = i0 + 3
                i2 = i0 + IW * 3
                i3 = i2 + 3
                o = orow + ox * 3
                out[o] = (buf[i0] + buf[i1] + buf[i2] + buf[i3] + 2) // 4
                out[o + 1] = (buf[i0 + 1] + buf[i1 + 1] +
                              buf[i2 + 1] + buf[i3 + 1] + 2) // 4
                out[o + 2] = (buf[i0 + 2] + buf[i1 + 2] +
                              buf[i2 + 2] + buf[i3 + 2] + 2) // 4
        return bytes(out)


def save_png(cv, path):
    raw = bytearray()
    px = cv.downsample()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


# --------------------------------------------------------------------------
# Palettes and scene
# --------------------------------------------------------------------------
PALETTES = {
    # 1: ginger tabby, butterfly on the nose
    1: dict(name="ginger butterfly", fur=(242, 193, 132), fur_light=(251, 227, 192),
            fur_dark=(214, 150, 79), stripe=(198, 128, 58), ear_inner=(240, 165, 165),
            iris1=(176, 110, 20), iris2=(232, 161, 60), iris3=(248, 205, 110),
            pupil=(58, 36, 20), eye_line=(122, 74, 32), nose=(242, 160, 168),
            bg_top=(255, 238, 210), bg_bot=(255, 214, 170),
            bokeh=((255, 255, 255), (255, 205, 120), (255, 180, 180))),
}

BOKEH_SPOTS = [(150, 180, 46), (880, 140, 60), (920, 420, 38), (90, 480, 30),
               (860, 700, 52), (140, 760, 40), (700, 110, 28), (330, 90, 24),
               (950, 880, 44), (60, 920, 36)]


def background(cv, pal):
    cv.vgrad(pal["bg_top"], pal["bg_bot"])
    # soft sunbeam, upper left to lower right
    cv.poly([(0, 0), (620, 0), (240, 1024), (0, 1024)], (255, 246, 226))
    cv.poly([(0, 0), (330, 0), (0, 560)], (255, 250, 238))
    for i, (x, y, r) in enumerate(BOKEH_SPOTS):
        col = pal["bokeh"][i % len(pal["bokeh"])]
        cv.disc_a(x, y, r, col, 0.16)
        cv.disc_a(x, y, int(r * 0.55), col, 0.10)


def ears(cv, pal):
    fur, inner = pal["fur"], pal["ear_inner"]
    # left ear
    cv.poly([(255, 335), (318, 148), (448, 298)], fur)
    cv.poly([(297, 302), (326, 205), (402, 286)], inner)
    # right ear
    cv.poly([(769, 335), (706, 148), (576, 298)], fur)
    cv.poly([(727, 302), (698, 205), (622, 286)], inner)


def head(cv, pal):
    fur, light = pal["fur"], pal["fur_light"]
    # fluffy tufts around the lower rim of the head (screen coords:
    # angle 90 is straight down, so the chin is 30..150 degrees)
    cx, cy, rx, ry = 512, 500, 305, 275
    for deg in range(30, 151, 12):
        a = math.radians(deg)
        tx = cx + (rx + 6) * math.cos(a)
        ty = cy + (ry + 6) * math.sin(a)
        cv.disc(tx, ty, 26, fur)
    for deg in (160, 175, 190, 350, 5, 20):
        a = math.radians(deg)
        tx = cx + (rx + 2) * math.cos(a)
        ty = cy + (ry + 2) * math.sin(a)
        cv.disc(tx, ty, 24, fur)
    cv.ellipse(cx, cy, rx, ry, fur)
    # lighter muzzle / cheeks
    cv.ellipse(512, 575, 215, 175, light)
    # forehead tabby stripes
    st = pal["stripe"]
    cv.poly([(498, 238), (526, 238), (520, 306), (504, 306)], st)
    cv.poly([(452, 246), (472, 252), (462, 312), (444, 304)], st)
    cv.poly([(552, 252), (572, 246), (580, 304), (562, 312)], st)
    cv.disc(512, 240, 9, st)
    cv.disc(462, 250, 8, st)
    cv.disc(562, 250, 8, st)


def open_eye(cv, pal, cx, cy, rx=64, ry=80):
    cv.ellipse(cx, cy, rx, ry, (255, 253, 248))
    cv.ellipse(cx, cy, rx - 12, ry - 12, pal["iris1"])
    cv.ellipse(cx, cy, rx - 20, ry - 20, pal["iris2"])
    cv.ellipse(cx, cy - 6, rx - 30, ry - 30, pal["iris3"])
    cv.ellipse(cx, cy + 2, 20, 52, pal["pupil"])
    cv.disc(cx - 20, cy - 34, 14, (255, 255, 255))
    cv.disc(cx + 18, cy + 26, 6, (255, 255, 255))
    # upper lid + lashes
    cv.arc(cx, cy - 6, rx - 2, ry - 2, 200, 340, pal["eye_line"], 5)
    cv.line(cx - rx + 6, cy - ry + 26, cx - rx - 12, cy - ry + 10,
            pal["eye_line"], 4)
    cv.line(cx - rx + 14, cy - ry + 14, cx - rx - 2, cy - ry - 6,
            pal["eye_line"], 4)


def nose_mouth(cv, pal):
    nose = pal["nose"]
    cv.poly([(488, 576), (536, 576), (512, 610)], nose)
    cv.disc(488, 578, 8, nose)
    cv.disc(536, 578, 8, nose)
    cv.disc(512, 608, 8, nose)
    cv.disc(503, 584, 5, (255, 214, 218))
    line_c = pal["eye_line"]
    cv.line(512, 610, 512, 628, line_c, 3)
    cv.arc(493, 624, 20, 14, 10, 170, line_c, 3)
    cv.arc(531, 624, 20, 14, 10, 170, line_c, 3)


def whiskers(cv, pal):
    c = (250, 244, 235)
    for (x0, y0, x1, y1) in [(335, 560, 178, 528), (332, 586, 182, 590),
                             (336, 612, 196, 652)]:
        cv.line(x0, y0, x1, y1, c, 3)
    for (x0, y0, x1, y1) in [(689, 560, 846, 528), (692, 586, 842, 590),
                             (688, 612, 828, 652)]:
        cv.line(x0, y0, x1, y1, c, 3)


def blush(cv, pal):
    cv.ellipse_a(352, 602, 44, 24, (244, 150, 150), 0.30)
    cv.ellipse_a(672, 602, 44, 24, (244, 150, 150), 0.30)


def body(cv, pal):
    fur, light = pal["fur"], pal["fur_light"]
    cv.ellipse(512, 1075, 305, 215, fur)
    cv.ellipse(512, 985, 175, 125, light)
    # front paws
    cv.ellipse(400, 1005, 72, 44, fur)
    cv.ellipse(624, 1005, 72, 44, fur)
    cv.ellipse(400, 1005, 56, 32, light)
    cv.ellipse(624, 1005, 56, 32, light)
    for px in (400, 624):
        cv.line(px - 18, 990, px - 18, 1018, pal["fur_dark"], 3)
        cv.line(px + 18, 990, px + 18, 1018, pal["fur_dark"], 3)


def butterfly(cv, cx, cy):
    # tiny butterfly resting on the bridge of the nose
    cv.ellipse(cx - 30, cy - 14, 32, 20, (124, 147, 212))
    cv.ellipse(cx + 30, cy - 14, 32, 20, (124, 147, 212))
    cv.ellipse(cx - 24, cy + 12, 18, 13, (124, 147, 212))
    cv.ellipse(cx + 24, cy + 12, 18, 13, (124, 147, 212))
    cv.ellipse(cx - 28, cy - 12, 26, 15, (159, 180, 232))
    cv.ellipse(cx + 28, cy - 12, 26, 15, (159, 180, 232))
    cv.ellipse(cx - 22, cy + 12, 13, 9, (159, 180, 232))
    cv.ellipse(cx + 22, cy + 12, 13, 9, (159, 180, 232))
    cv.ellipse(cx, cy, 5, 15, (70, 66, 80))
    cv.line(cx - 3, cy - 14, cx - 16, cy - 32, (70, 66, 80), 2)
    cv.line(cx + 3, cy - 14, cx + 16, cy - 32, (70, 66, 80), 2)


def caption(cv):
    # small caption across the clear sky at the top of the picture
    s = CAPTION
    w = text_w(s, 3)
    x = (W - w) // 2
    cv.text(x + 2, 36, s, 3, (255, 248, 232))
    cv.text(x, 34, s, 3, (138, 90, 51))


def build():
    """The winning scene: a ginger kitten, Mochi, with a butterfly
    resting on the bridge of her nose."""
    pal = PALETTES[1]
    cv = Canvas()
    background(cv, pal)
    body(cv, pal)
    ears(cv, pal)
    head(cv, pal)
    open_eye(cv, pal, 395, 470)
    open_eye(cv, pal, 629, 470)
    butterfly(cv, 512, 532)
    nose_mouth(cv, pal)
    whiskers(cv, pal)
    blush(cv, pal)
    caption(cv)
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    cv = build()
    size = save_png(cv, path)
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print("wrote %s (%d bytes) sha256=%s" % (path, size, digest))


if __name__ == "__main__":
    main()
