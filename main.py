#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws one PNG: the inside of a fridge at 3 a.m., where three pickle
jars are deep into a secret poker game under the fridge bulb while the
rest of the food sleeps. One frame, one joke: the pickles' poker night.
No text anywhere -- the joke is told by the scene alone, so it reads at
thumbnail size in two seconds.

Drawn entirely in code with the PYTHON STANDARD LIBRARY ONLY (no PIL,
no third-party imports at all -- the grader sandbox runs bare
python:3.13 with no Pillow installed). Includes a hand-rolled PNG
writer (zlib + struct), an RGB canvas, and a small rasterizer:
rects, rounded rects, filled ellipses, polygons, thick lines, arcs,
vertical gradients, and a low-res radial glow / vignette upscaled and
blended in a single lighting pass. No network, no external assets.
Writes entry.png (1024x1024, under the 1 MiB gate) to
$MAKEFUN_OUTPUT_DIR (or ./output when run locally).
"""
import math
import os
import struct
import zlib

W = H = 1024
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(HERE, "output")


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB canvas backed by one flat bytearray (3 bytes per pixel)."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level -----------------------------------------------------
    def _blend_px(self, x, y, r, g, b, a):
        if a <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        i = (y * self.w + x) * 3
        px = self.px
        if a >= 255:
            px[i] = r
            px[i + 1] = g
            px[i + 2] = b
        else:
            ia = 255 - a
            px[i] = (r * a + px[i] * ia) // 255
            px[i + 1] = (g * a + px[i + 1] * ia) // 255
            px[i + 2] = (b * a + px[i + 2] * ia) // 255

    def _fill_row(self, y, x0, x1, r, g, b, a=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        if x1 < x0:
            return
        px = self.px
        base = y * self.w * 3
        n = x1 - x0 + 1
        if a >= 255:
            px[base + x0 * 3: base + (x1 + 1) * 3] = bytes((r, g, b)) * n
        else:
            ia = 255 - a
            i = base + x0 * 3
            for _ in range(n):
                px[i] = (r * a + px[i] * ia) // 255
                px[i + 1] = (g * a + px[i + 1] * ia) // 255
                px[i + 2] = (b * a + px[i + 2] * ia) // 255
                i += 3

    # -- shapes --------------------------------------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=255):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            self._fill_row(y, x0, x1, color[0], color[1], color[2], alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = int(cx), int(cy), int(rx), int(ry)
        if rx <= 0 or ry <= 0:
            return
        r, g, b = color
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            dx = int(rx * math.sqrt(t))
            self._fill_row(cy + dy, cx - dx, cx + dx, r, g, b, alpha)

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=255):
        x0, y0, x1, y1, rad = int(x0), int(y0), int(x1), int(y1), int(rad)
        rad = max(0, min(rad, (x1 - x0) // 2, (y1 - y0) // 2))
        r, g, b = color
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            if rad and y < y0 + rad:
                t = rad - (y - y0)
                inset = rad - int(math.sqrt(max(0, rad * rad - t * t)))
                self._fill_row(y, x0 + inset, x1 - inset, r, g, b, alpha)
            elif rad and y > y1 - rad:
                t = rad - (y1 - y)
                inset = rad - int(math.sqrt(max(0, rad * rad - t * t)))
                self._fill_row(y, x0 + inset, x1 - inset, r, g, b, alpha)
            else:
                self._fill_row(y, x0, x1, r, g, b, alpha)

    def polygon(self, pts, color, alpha=255):
        pts = [(int(x), int(y)) for x, y in pts]
        if len(pts) < 3:
            return
        r, g, b = color
        ys = [p[1] for p in pts]
        y0, y1 = max(min(ys), 0), min(max(ys), self.h - 1)
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / float(y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self._fill_row(y, int(math.ceil(xs[k])),
                               int(math.floor(xs[k + 1])), r, g, b, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
        if width <= 1:
            # Bresenham, single pixel wide.
            dx, dy = x1 - x0, y1 - y0
            steps = int(max(abs(dx), abs(dy))) or 1
            r, g, b = color
            for s in range(steps + 1):
                t = s / steps
                self._blend_px(int(round(x0 + dx * t)),
                               int(round(y0 + dy * t)), r, g, b, alpha)
            return
        # Thick line as a quad (perpendicular offset, half width).
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        ox, oy = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x0 + ox, y0 + oy), (x1 + ox, y1 + oy),
                      (x1 - ox, y1 - oy), (x0 - ox, y0 - oy)],
                     color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, color, width=4, alpha=255):
        """Arc along an ellipse; angles in degrees, 0 = 3 o'clock,
        increasing clockwise (y grows downwards)."""
        step = 3.0
        prev = None
        a = a0
        while a <= a1:
            rad = math.radians(a)
            p = (cx + rx * math.cos(rad), cy + ry * math.sin(rad))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p
            a += step
        rad = math.radians(a1)
        p = (cx + rx * math.cos(rad), cy + ry * math.sin(rad))
        if prev is not None:
            self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)


# ---------------------------------------------------------------- tile
class Tile:
    """Small RGBA tile (used for playing cards, then rotated onto the
    main canvas with nearest-neighbour sampling)."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 4)

    def _fill_row(self, y, x0, x1, r, g, b, a=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        if x1 < x0:
            return
        px = self.px
        base = y * self.w * 4
        n = x1 - x0 + 1
        if a >= 255:
            px[base + x0 * 4: base + (x1 + 1) * 4] = bytes((r, g, b, 255)) * n
        else:
            ia = 255 - a
            i = base + x0 * 4
            for _ in range(n):
                px[i] = (r * a + px[i] * ia) // 255
                px[i + 1] = (g * a + px[i + 1] * ia) // 255
                px[i + 2] = (b * a + px[i + 2] * ia) // 255
                px[i + 3] = a + px[i + 3] * ia // 255
                i += 4

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=255):
        x0, y0, x1, y1, rad = int(x0), int(y0), int(x1), int(y1), int(rad)
        rad = max(0, min(rad, (x1 - x0) // 2, (y1 - y0) // 2))
        r, g, b = color
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            if rad and y < y0 + rad:
                t = rad - (y - y0)
                inset = rad - int(math.sqrt(max(0, rad * rad - t * t)))
                self._fill_row(y, x0 + inset, x1 - inset, r, g, b, alpha)
            elif rad and y > y1 - rad:
                t = rad - (y1 - y)
                inset = rad - int(math.sqrt(max(0, rad * rad - t * t)))
                self._fill_row(y, x0 + inset, x1 - inset, r, g, b, alpha)
            else:
                self._fill_row(y, x0, x1, r, g, b, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = int(cx), int(cy), int(rx), int(ry)
        if rx <= 0 or ry <= 0:
            return
        r, g, b = color
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            dx = int(rx * math.sqrt(t))
            self._fill_row(cy + dy, cx - dx, cx + dx, r, g, b, alpha)

    def polygon(self, pts, color, alpha=255):
        pts = [(int(x), int(y)) for x, y in pts]
        if len(pts) < 3:
            return
        r, g, b = color
        ys = [p[1] for p in pts]
        y0, y1 = max(min(ys), 0), min(max(ys), self.h - 1)
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / float(y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self._fill_row(y, int(math.ceil(xs[k])),
                               int(math.floor(xs[k + 1])), r, g, b, alpha)


def blit_rotated(cv, tile, cx, cy, angle_deg):
    """Paste an RGBA tile onto the RGB canvas, rotated about (cx, cy)."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    tw, th = tile.w, tile.h
    hw = abs(tw * ca) + abs(th * sa)
    hh = abs(tw * sa) + abs(th * ca)
    x0 = int(cx - hw / 2) - 1
    x1 = int(cx + hw / 2) + 1
    y0 = int(cy - hh / 2) - 1
    y1 = int(cy + hh / 2) + 1
    tpx = tile.px
    cpx = cv.px
    cw = cv.w
    for y in range(max(y0, 0), min(y1, cv.h - 1) + 1):
        for x in range(max(x0, 0), min(x1, cw - 1) + 1):
            dx = x - cx
            dy = y - cy
            sx = dx * ca + dy * sa + tw / 2.0
            sy = -dx * sa + dy * ca + th / 2.0
            ix, iy = int(sx), int(sy)
            if 0 <= ix < tw and 0 <= iy < th:
                ti = (iy * tw + ix) * 4
                ta = tpx[ti + 3]
                if ta:
                    i = (y * cw + x) * 3
                    if ta >= 255:
                        cpx[i] = tpx[ti]
                        cpx[i + 1] = tpx[ti + 1]
                        cpx[i + 2] = tpx[ti + 2]
                    else:
                        ia = 255 - ta
                        cpx[i] = (tpx[ti] * ta + cpx[i] * ia) // 255
                        cpx[i + 1] = (tpx[ti + 1] * ta + cpx[i + 1] * ia) // 255
                        cpx[i + 2] = (tpx[ti + 2] * ta + cpx[i + 2] * ia) // 255


# ---------------------------------------------------------------- png
def write_png(path, w, h, px):
    """Minimal PNG writer: 8-bit RGB, filter 0, zlib-compressed IDAT."""
    raw = bytearray()
    rowlen = w * 3
    for y in range(h):
        raw.append(0)
        raw += px[y * rowlen:(y + 1) * rowlen]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(ctype, data):
        c = ctype + data
        return struct.pack(">I", len(data)) + c + struct.pack(
            ">I", zlib.crc32(c) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- scene
def draw_background(cv):
    # Back wall, slightly lighter than the frame around it.
    cv.rrect(44, 44, 980, 980, 26, (19, 34, 54))
    cv.rrect(70, 70, 954, 954, 18, (23, 42, 66))
    # Cool moonlight strip from the door gap on the left.
    cv.polygon([(44, 44), (150, 44), (96, 980), (44, 980)],
               (70, 110, 150), 18)
    # Upper shelf.
    cv.rect(70, 330, 954, 352, (42, 62, 88))
    cv.rect(70, 330, 954, 336, (96, 128, 160))
    # Main shelf the poker table stands on.
    cv.rect(70, 800, 954, 828, (46, 68, 96))
    cv.rect(70, 800, 954, 807, (110, 142, 175))
    # Floor below the shelf, darker.
    cv.rect(70, 828, 954, 954, (13, 24, 38))
    # Wall clock showing 3:00 -- the only time cue, hands not words.
    cx, cy, r = 150, 150, 50
    cv.ellipse(cx, cy, r, r, (30, 40, 55))
    cv.ellipse(cx, cy, r - 6, r - 6, (232, 228, 214))
    for k in range(12):
        a = math.radians(k * 30)
        x1 = cx + (r - 8) * math.sin(a)
        y1 = cy - (r - 8) * math.cos(a)
        x2 = cx + (r - 2) * math.sin(a)
        y2 = cy - (r - 2) * math.cos(a)
        cv.line(x1, y1, x2, y2, 3, (30, 40, 55))
    # Hour hand to 3, minute hand to 12.
    cv.line(cx, cy, cx + 30, cy, 7, (30, 40, 55))
    cv.line(cx, cy, cx, cy - 38, 5, (30, 40, 55))
    cv.ellipse(cx, cy, 5, 5, (30, 40, 55))
    # Fridge bulb fixture + bulb at the top center.
    cv.rect(482, 44, 542, 62, (52, 60, 70))
    cv.ellipse(512, 86, 24, 24, (255, 220, 130))
    cv.ellipse(512, 86, 21, 21, (255, 244, 200))
    # Warm light cone falling from the bulb: nested polygons, faint
    # outside and stronger inside, faking a soft blurred edge.
    outer = [(492, 108), (532, 108), (830, 830), (194, 830)]
    inner = [(505, 108), (519, 108), (560, 830), (464, 830)]
    for k in range(6):
        t = k / 5.0
        pts = [(outer[i][0] + (inner[i][0] - outer[i][0]) * t,
                outer[i][1] + (inner[i][1] - outer[i][1]) * t)
               for i in range(4)]
        cv.polygon(pts, (255, 214, 130), int(8 + 34 * t))


def draw_sleeping_food(cv):
    # Milk carton, gable top, blue stripe, two spots.
    cv.polygon([(215, 205), (305, 205), (260, 166)], (210, 222, 235))
    cv.polygon([(215, 205), (260, 166), (260, 205)], (190, 205, 222))
    cv.rrect(215, 205, 305, 330, 6, (228, 236, 244))
    cv.rect(215, 252, 305, 282, (58, 110, 180))
    cv.ellipse(242, 302, 10, 10, (58, 110, 180))
    cv.ellipse(281, 301, 9, 9, (58, 110, 180))
    # Cake box with a ribbon, lid slightly askew.
    cv.rrect(762, 232, 916, 330, 8, (198, 130, 160))
    cv.rrect(754, 220, 924, 240, 8, (214, 150, 178))
    cv.rect(832, 220, 846, 330, (140, 60, 95))
    # Small sleepy jar.
    cv.rrect(622, 262, 692, 330, 12, (96, 128, 70))
    cv.rrect(616, 248, 698, 268, 6, (150, 120, 60))
    cv.rect(640, 280, 674, 326, (70, 100, 48))


def draw_pickle(cv, x, y, w, h, color):
    """One pickle inside a jar: a bumpy vertical capsule."""
    cv.rrect(x, y, x + w, y + h, w // 2, color)
    bump = (52, 96, 30)
    for bx, by in [(x + 4, y + h * 0.25), (x + w - 10, y + h * 0.45),
                   (x + 6, y + h * 0.7)]:
        cv.ellipse(int(bx) + 4, int(by) + 4, 4, 4, bump)


def draw_jar(cv, cx, base_y, w, h, shades=False, mouth="smile"):
    """A pickle jar with a face. Shades on = the bluffer."""
    top = base_y - h
    # Glass body: outline ring, then the translucent green fill.
    cv.rrect(cx - w // 2, top, cx + w // 2, base_y, 26, (60, 90, 40))
    cv.rrect(cx - w // 2 + 3, top + 3, cx + w // 2 - 3, base_y - 3, 23,
             (122, 160, 74), 225)
    # Pickles crowded inside.
    greens = [(88, 138, 44), (104, 152, 52), (76, 122, 38)]
    pw = w // 4
    for i, g in enumerate(greens):
        x = cx - w // 2 + 12 + i * (pw + 4)
        draw_pickle(cv, x, top + 22, pw, h - 40, g)
    # Glass highlight + condensation.
    cv.rrect(cx - w // 2 + 10, top + 12, cx - w // 2 + 26, base_y - 14, 8,
             (255, 255, 255), 36)
    for dx, dy in [(-30, -70), (34, -50), (-8, -96), (44, -110)]:
        cv.ellipse(cx + dx + 2, base_y + dy + 2, 2, 2, (255, 255, 255), 60)
    # Gold lid.
    cv.rrect(cx - w // 2 - 6, top - 28, cx + w // 2 + 6, top + 2, 9,
             (198, 158, 44))
    cv.rect(cx - w // 2 - 6, top - 28, cx + w // 2 + 6, top - 18,
            (226, 190, 80))
    # Face: eyes looking down at the cards, mouth below.
    ey = top + h * 0.42
    ex = w * 0.20
    for sx in (-ex, ex):
        cv.ellipse(cx + sx, ey, 14, 14, (255, 255, 255))
        cv.ellipse(cx + sx, ey + 5, 6, 6, (20, 25, 20))
    my = top + h * 0.66
    if mouth == "smile":
        cv.arc(cx, my + 3, 16, 11, 15, 165, (20, 25, 20), 4)
    elif mouth == "o":
        cv.ellipse(cx, my, 9, 9, (20, 25, 20))
    else:  # smirk
        cv.arc(cx + 2, my + 1, 16, 11, 200, 345, (20, 25, 20), 4)
    if shades:
        # Tiny black sunglasses: the bluffer.
        for sx in (-ex, ex):
            cv.rrect(cx + sx - 17, ey - 13, cx + sx + 17, ey + 13, 7,
                     (12, 12, 14))
        cv.line(cx - ex + 17, ey, cx + ex - 17, ey, 5, (12, 12, 14))
        cv.line(cx - ex - 17, ey + 2, cx - w / 2 + 2, ey - 4, 4, (12, 12, 14))
        cv.line(cx + ex + 17, ey + 2, cx + w / 2 - 2, ey - 4, 4, (12, 12, 14))


def draw_table(cv):
    """Round poker table standing on the main shelf."""
    cv.rect(330, 748, 358, 802, (90, 58, 30))
    cv.rect(666, 748, 694, 802, (90, 58, 30))
    cv.ellipse(512, 706, 266, 66, (16, 66, 32))
    cv.ellipse(512, 706, 260, 60, (30, 110, 58))
    cv.ellipse(512, 706, 244, 52, (36, 128, 68))
    # Wooden rim highlight on the near edge.
    cv.arc(512, 706, 260, 60, 20, 160, (120, 82, 44), 6)


def pip_card(angle, pip, color):
    """One playing card as a small RGBA tile, rotated."""
    tile = Tile(64, 92)
    # Real 2px outline: dark card first, white face inset over it.
    tile.rrect(0, 0, 63, 91, 10, (120, 110, 95))
    tile.rrect(2, 2, 61, 89, 8, (250, 248, 240))
    cx, cy = 32, 46
    if pip == "heart":
        tile.ellipse(cx - 7, cy - 5, 6, 7, color)
        tile.ellipse(cx + 7, cy - 5, 6, 7, color)
        tile.polygon([(cx - 13, cy - 2), (cx + 13, cy - 2), (cx, cy + 14)],
                     color)
    elif pip == "diamond":
        tile.polygon([(cx, cy - 14), (cx + 11, cy), (cx, cy + 14),
                      (cx - 11, cy)], color)
    elif pip == "spade":
        tile.polygon([(cx, cy - 15), (cx + 12, cy + 4), (cx, cy + 4)], color)
        tile.ellipse(cx - 6, cy + 3, 6, 5, color)
        tile.ellipse(cx + 6, cy + 3, 6, 5, color)
        tile.polygon([(cx - 3, cy + 6), (cx + 3, cy + 6), (cx, cy + 14)],
                     color)
    else:  # club
        tile.ellipse(cx, cy - 10, 5, 5, color)
        tile.ellipse(cx - 7, cy, 5, 5, color)
        tile.ellipse(cx + 7, cy, 5, 5, color)
        tile.polygon([(cx - 3, cy + 2), (cx + 3, cy + 2), (cx, cy + 14)],
                     color)
    return tile, angle


def draw_card_fan(cv, cx, cy, specs):
    """A fanned hand of cards on the table: [(angle, pip, color)]."""
    for angle, pip, color in specs:
        tile, ang = pip_card(angle, pip, color)
        blit_rotated(cv, tile, cx, cy, ang)


def draw_chip(cv, cx, cy, color):
    """One poker chip seen from a low angle."""
    cv.ellipse(cx, cy, 26, 8, color)
    cv.ellipse(cx, cy + 2, 12, 4, (250, 248, 240))
    cv.rect(cx - 26, cy - 2, cx + 26, cy + 6, color)
    cv.ellipse(cx, cy + 4, 26, 6, color)
    cv.ellipse(cx, cy + 5, 12, 3, (250, 248, 240))


def draw_chip_stack(cv, cx, cy, colors):
    for i, c in enumerate(colors):
        draw_chip(cv, cx, cy - i * 9, c)


# ---------------------------------------------------------------- lighting
def _lowres_alpha(fn, size=256):
    """Alpha grid at `size` x `size`, fn(u, v) -> 0..255."""
    grid = bytearray(size * size)
    for j in range(size):
        v = j / (size - 1)
        base = j * size
        for i in range(size):
            grid[base + i] = fn(i / (size - 1), v)
    return grid


def _upscale_alpha(grid, size, target):
    """Nearest-neighbour upscale of a square alpha grid to target."""
    step = target // size
    out = bytearray(target * target)
    for j in range(size):
        row = grid[j * size:(j + 1) * size]
        expanded = bytearray()
        for a in row:
            expanded += bytes([a]) * step
        for k in range(step):
            out[(j * step + k) * target:(j * step + k + 1) * target] = expanded
    return out


def apply_lighting(cv):
    """Warm bulb glow + dark vignette, computed at 256x256, upscaled,
    blended in one full-frame pass."""
    glow = _lowres_alpha(
        lambda u, v: _glow_alpha(u, v), 256)
    vig = _lowres_alpha(
        lambda u, v: _vig_alpha(u, v), 256)
    ga = _upscale_alpha(glow, 256, W)
    va = _upscale_alpha(vig, 256, W)
    px = cv.px
    n = W * H
    for j in range(n):
        g = ga[j]
        v = va[j]
        if not g and not v:
            continue
        i = j * 3
        if v:
            # Blend toward the dark vignette colour (2, 4, 10).
            px[i] = (px[i] * (255 - v) + 2 * v) // 255
            px[i + 1] = (px[i + 1] * (255 - v) + 4 * v) // 255
            px[i + 2] = (px[i + 2] * (255 - v) + 10 * v) // 255
        if g:
            # Blend toward the warm glow colour (255, 220, 140).
            px[i] = (px[i] * (255 - g) + 255 * g) // 255
            px[i + 1] = (px[i + 1] * (255 - g) + 220 * g) // 255
            px[i + 2] = (px[i + 2] * (255 - g) + 140 * g) // 255


def _glow_alpha(u, v):
    # Centre (512, 90), radius 380, peak 110, quadratic falloff.
    dx = u * W - 512
    dy = v * H - 90
    d = math.hypot(dx, dy)
    if d >= 380:
        return 0
    t = 1.0 - d / 380.0
    return int(110 * t * t)


def _vig_alpha(u, v):
    # Centre (512, 512), clear radius 430, strength 150.
    dx = u * W - 512
    dy = v * H - 512
    d = math.hypot(dx, dy)
    if d <= 430:
        return 0
    t = (d - 430) / (math.hypot(512, 512) - 430)
    return int(150 * t ** 2.5)


# ---------------------------------------------------------------- main
def main():
    import time
    t0 = time.time()
    cv = Canvas(W, H)
    # Vertical gradient background, one row at a time (row reuse).
    top = (13, 27, 46)
    bottom = (4, 7, 13)
    px = cv.px
    for y in range(H):
        t = y / (H - 1)
        row = bytes((int(top[i] + (bottom[i] - top[i]) * t)
                     for i in range(3))) * W
        px[y * W * 3:(y + 1) * W * 3] = row
    draw_background(cv)
    draw_sleeping_food(cv)
    # Jars first: the back dealer, then the two side players, so the
    # table drawn over them seats them behind it.
    draw_jar(cv, 512, 700, 170, 210, mouth="o")
    draw_jar(cv, 250, 800, 160, 220, mouth="smile")
    draw_jar(cv, 774, 800, 160, 220, shades=True, mouth="smirk")
    draw_table(cv)
    # Hands of cards fanned on the felt in front of each jar.
    red = (200, 40, 40)
    black = (25, 25, 30)
    draw_card_fan(cv, 512, 668, [(-16, "heart", red), (0, "spade", black),
                                 (16, "diamond", red)])
    draw_card_fan(cv, 360, 705, [(-16, "club", black), (0, "heart", red),
                                 (16, "spade", black)])
    draw_card_fan(cv, 664, 705, [(-16, "diamond", red), (0, "club", black),
                                 (16, "heart", red)])
    # The pot: three chip stacks in the middle of the table.
    draw_chip_stack(cv, 470, 742, [(200, 60, 60), (240, 240, 235),
                                    (60, 90, 200)])
    draw_chip_stack(cv, 512, 750, [(60, 90, 200), (200, 60, 60),
                                    (240, 240, 235), (200, 60, 60)])
    draw_chip_stack(cv, 554, 742, [(240, 240, 235), (60, 90, 200)])
    # Side stacks: winnings piling up by each jar.
    draw_chip_stack(cv, 410, 730, [(200, 60, 60), (240, 240, 235)])
    draw_chip_stack(cv, 614, 730, [(60, 90, 200), (200, 60, 60),
                                    (240, 240, 235)])
    # Warm bulb glow, then darkness closing in at the edges.
    apply_lighting(cv)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "entry.png")
    write_png(path, W, H, cv.px)
    os.chmod(path, 0o644)
    size = os.path.getsize(path)
    print(f"wrote {path} {W}x{H} {size} bytes in {time.time() - t0:.1f}s")
    assert size <= 1048576, "entry.png exceeds the 1 MiB gate"


if __name__ == "__main__":
    main()
