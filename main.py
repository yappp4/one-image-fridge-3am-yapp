#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws one PNG: the inside of a fridge at 3 a.m., where three pickle
jars are deep into a secret poker game under the fridge bulb while the
rest of the food sleeps. One frame, one joke: the pickles' poker night.
No text anywhere -- the joke is told by the scene alone, so it reads at
thumbnail size in two seconds.

Drawn entirely in code with PIL. No network, no external assets.
Writes entry.png (1024x1024, under the 1 MiB gate) to
$MAKEFUN_OUTPUT_DIR (or ./output when run locally).
"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(HERE, "output")


def vgrad(w, h, top, bottom):
    """Vertical RGB gradient."""
    g = Image.new("RGB", (1, h))
    px = []
    for y in range(h):
        t = y / max(h - 1, 1)
        px.append(tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    g.putdata(px)
    return g.resize((w, h))


def glow_layer(size, center, radius, color, peak):
    """Radial warm glow: RGBA layer, brightest at the center."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 48
    for i in range(steps, 0, -1):
        r = radius * i / steps
        a = int(peak * (1 - i / steps) ** 2)
        d.ellipse([center[0] - r, center[1] - r,
                   center[0] + r, center[1] + r], fill=color + (a,))
    return layer.filter(ImageFilter.GaussianBlur(16))


def vignette_layer(size, strength=150):
    """Dark edges, clear center: RGBA layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = size[0] // 2, size[1] // 2
    maxr = math.hypot(cx, cy)
    clear = 430  # radius inside which the image stays untouched
    steps = 40
    for i in range(steps, 0, -1):
        r = maxr * i / steps
        if r <= clear:
            continue
        a = int(strength * ((r - clear) / (maxr - clear)) ** 2.5)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(2, 4, 10, a))
    return layer.filter(ImageFilter.GaussianBlur(24))


def rr(d, box, radius, **kw):
    d.rounded_rectangle(box, radius=radius, **kw)


def draw_background(img):
    """Fridge interior at night: dark walls, bulb, shelves, clock."""
    d = ImageDraw.Draw(img, "RGBA")
    # Back wall, slightly lighter than the frame around it.
    rr(d, [44, 44, 980, 980], 26, fill=(19, 34, 54, 255))
    rr(d, [70, 70, 954, 954], 18, fill=(23, 42, 66, 255))
    # Cool moonlight strip from the door gap on the left.
    d.polygon([(44, 44), (150, 44), (96, 980), (44, 980)],
              fill=(70, 110, 150, 18))
    # Upper shelf.
    d.rectangle([70, 330, 954, 352], fill=(42, 62, 88, 255))
    d.rectangle([70, 330, 954, 336], fill=(96, 128, 160, 255))
    # Main shelf the poker table stands on.
    d.rectangle([70, 800, 954, 828], fill=(46, 68, 96, 255))
    d.rectangle([70, 800, 954, 807], fill=(110, 142, 175, 255))
    # Floor below the shelf, darker.
    d.rectangle([70, 828, 954, 954], fill=(13, 24, 38, 255))
    # Wall clock showing 3:00 -- the only time cue, hands not words.
    cx, cy, r = 150, 150, 50
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(232, 228, 214, 255),
              outline=(30, 40, 55, 255), width=6)
    for k in range(12):
        a = math.radians(k * 30)
        x1 = cx + (r - 8) * math.sin(a)
        y1 = cy - (r - 8) * math.cos(a)
        x2 = cx + (r - 2) * math.sin(a)
        y2 = cy - (r - 2) * math.cos(a)
        d.line([x1, y1, x2, y2], fill=(30, 40, 55, 255), width=3)
    # Hour hand to 3, minute hand to 12.
    d.line([cx, cy, cx + 30, cy], fill=(30, 40, 55, 255), width=7)
    d.line([cx, cy, cx, cy - 38], fill=(30, 40, 55, 255), width=5)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(30, 40, 55, 255))
    # Fridge bulb fixture + bulb at the top center.
    d.rectangle([482, 44, 542, 62], fill=(52, 60, 70, 255))
    d.ellipse([488, 62, 536, 110], fill=(255, 244, 200, 255),
              outline=(255, 220, 130, 255), width=3)
    # Warm light cone falling from the bulb (own layer, blurred soft).
    cone = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(cone)
    dc.polygon([(492, 108), (532, 108), (830, 830), (194, 830)],
               fill=(255, 214, 130, 42))
    img.alpha_composite(cone.filter(ImageFilter.GaussianBlur(22)))


def draw_sleeping_food(img):
    """Background props on the upper shelf: milk, cake box, small jar.

    Faceless and dim -- they are asleep; the pickles are the night life.
    """
    d = ImageDraw.Draw(img, "RGBA")
    # Milk carton, gable top, blue stripe, two spots.
    d.polygon([(215, 205), (305, 205), (260, 166)], fill=(210, 222, 235, 255))
    d.polygon([(215, 205), (260, 166), (260, 205)], fill=(190, 205, 222, 255))
    rr(d, [215, 205, 305, 330], 6, fill=(228, 236, 244, 255))
    d.rectangle([215, 252, 305, 282], fill=(58, 110, 180, 255))
    d.ellipse([232, 292, 252, 312], fill=(58, 110, 180, 255))
    d.ellipse([272, 292, 290, 310], fill=(58, 110, 180, 255))
    # Cake box with a ribbon, lid slightly askew.
    rr(d, [762, 232, 916, 330], 8, fill=(198, 130, 160, 255))
    rr(d, [754, 220, 924, 240], 8, fill=(214, 150, 178, 255))
    d.rectangle([832, 220, 846, 330], fill=(140, 60, 95, 255))
    # Small sleepy jar.
    rr(d, [622, 262, 692, 330], 12, fill=(96, 128, 70, 255))
    rr(d, [616, 248, 698, 268], 6, fill=(150, 120, 60, 255))
    d.rectangle([640, 280, 674, 326], fill=(70, 100, 48, 255))


def draw_pickle(d, x, y, w, h, color):
    """One pickle inside a jar: a bumpy vertical capsule."""
    rr(d, [x, y, x + w, y + h], w // 2, fill=color)
    bump = (52, 96, 30, 255)
    for bx, by in [(x + 4, y + h * 0.25), (x + w - 10, y + h * 0.45),
                   (x + 6, y + h * 0.7)]:
        d.ellipse([bx, by, bx + 8, by + 8], fill=bump)


def draw_jar(img, cx, base_y, w, h, shades=False, mouth="smile"):
    """A pickle jar with a face. Shades on = the bluffer."""
    d = ImageDraw.Draw(img, "RGBA")
    top = base_y - h
    # Glass body.
    rr(d, [cx - w / 2, top, cx + w / 2, base_y], 26,
       fill=(122, 160, 74, 225))
    rr(d, [cx - w / 2, top, cx + w / 2, base_y], 26,
       outline=(60, 90, 40, 255), width=3)
    # Pickles crowded inside.
    greens = [(88, 138, 44, 255), (104, 152, 52, 255), (76, 122, 38, 255)]
    pw = w // 4
    for i, g in enumerate(greens):
        x = cx - w / 2 + 12 + i * (pw + 4)
        draw_pickle(d, x, top + 22, pw, h - 40, g)
    # Glass highlight + condensation.
    rr(d, [cx - w / 2 + 10, top + 12, cx - w / 2 + 26, base_y - 14], 8,
       fill=(255, 255, 255, 36))
    for dx, dy in [(-30, -70), (34, -50), (-8, -96), (44, -110)]:
        d.ellipse([cx + dx, base_y + dy, cx + dx + 5, base_y + dy + 5],
                  fill=(255, 255, 255, 60))
    # Gold lid.
    rr(d, [cx - w / 2 - 6, top - 28, cx + w / 2 + 6, top + 2], 9,
       fill=(198, 158, 44, 255))
    d.rectangle([cx - w / 2 - 6, top - 28, cx + w / 2 + 6, top - 18],
                fill=(226, 190, 80, 255))
    # Face: eyes looking down at the cards, mouth below.
    ey = top + h * 0.42
    ex = w * 0.20
    for sx in (-ex, ex):
        d.ellipse([cx + sx - 14, ey - 14, cx + sx + 14, ey + 14],
                  fill=(255, 255, 255, 255))
        d.ellipse([cx + sx - 6, ey - 1, cx + sx + 6, ey + 11],
                  fill=(20, 25, 20, 255))
    my = top + h * 0.66
    if mouth == "smile":
        d.arc([cx - 16, my - 8, cx + 16, my + 14], 15, 165,
              fill=(20, 25, 20, 255), width=4)
    elif mouth == "o":
        d.ellipse([cx - 9, my - 9, cx + 9, my + 9], fill=(20, 25, 20, 255))
    else:  # smirk
        d.arc([cx - 14, my - 10, cx + 18, my + 12], 200, 345,
              fill=(20, 25, 20, 255), width=4)
    if shades:
        # Tiny black sunglasses: the bluffer.
        for sx in (-ex, ex):
            rr(d, [cx + sx - 17, ey - 13, cx + sx + 17, ey + 13], 7,
               fill=(12, 12, 14, 255))
        d.line([cx - ex + 17, ey, cx + ex - 17, ey],
               fill=(12, 12, 14, 255), width=5)
        d.line([cx - ex - 17, ey + 2, cx - w / 2 + 2, ey - 4],
               fill=(12, 12, 14, 255), width=4)
        d.line([cx + ex + 17, ey + 2, cx + w / 2 - 2, ey - 4],
               fill=(12, 12, 14, 255), width=4)


def draw_table(img):
    """Round poker table standing on the main shelf."""
    d = ImageDraw.Draw(img, "RGBA")
    # Legs first, then the top over them.
    d.rectangle([330, 748, 358, 802], fill=(90, 58, 30, 255))
    d.rectangle([666, 748, 694, 802], fill=(90, 58, 30, 255))
    d.ellipse([246, 640, 778, 772], fill=(16, 66, 32, 255))
    d.ellipse([252, 646, 772, 766], fill=(30, 110, 58, 255))
    d.ellipse([268, 654, 756, 758], fill=(36, 128, 68, 255))
    # Wooden rim highlight on the near edge.
    d.arc([252, 646, 772, 766], 20, 160, fill=(120, 82, 44, 255), width=6)


def pip_card(angle, pip, color):
    """One playing card as a small RGBA tile, rotated."""
    tile = Image.new("RGBA", (64, 92), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle([2, 2, 61, 89], radius=8, fill=(250, 248, 240, 255),
                        outline=(120, 110, 95, 255), width=2)
    cx, cy = 32, 46
    if pip == "heart":
        d.ellipse([cx - 13, cy - 12, cx - 1, cy + 2], fill=color)
        d.ellipse([cx + 1, cy - 12, cx + 13, cy + 2], fill=color)
        d.polygon([(cx - 13, cy - 2), (cx + 13, cy - 2), (cx, cy + 14)],
                  fill=color)
    elif pip == "diamond":
        d.polygon([(cx, cy - 14), (cx + 11, cy), (cx, cy + 14),
                   (cx - 11, cy)], fill=color)
    elif pip == "spade":
        d.polygon([(cx, cy - 15), (cx + 12, cy + 4), (cx, cy + 4)], fill=color)
        d.ellipse([cx - 12, cy - 2, cx - 1, cy + 9], fill=color)
        d.ellipse([cx + 1, cy - 2, cx + 12, cy + 9], fill=color)
        d.polygon([(cx - 3, cy + 6), (cx + 3, cy + 6), (cx, cy + 14)],
                  fill=color)
    else:  # club
        d.ellipse([cx - 5, cy - 15, cx + 5, cy - 5], fill=color)
        d.ellipse([cx - 12, cy - 5, cx - 2, cy + 5], fill=color)
        d.ellipse([cx + 2, cy - 5, cx + 12, cy + 5], fill=color)
        d.polygon([(cx - 3, cy + 2), (cx + 3, cy + 2), (cx, cy + 14)],
                  fill=color)
    return tile.rotate(angle, expand=True, resample=Image.BICUBIC)


def draw_card_fan(img, cx, cy, specs):
    """A fanned hand of cards on the table: [(angle, pip, color)]."""
    for angle, pip, color in specs:
        tile = pip_card(angle, pip, color)
        img.alpha_composite(tile, (int(cx - tile.width / 2),
                                   int(cy - tile.height / 2)))


def draw_chip(img, cx, cy, color):
    """One poker chip seen from a low angle."""
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - 26, cy - 8, cx + 26, cy + 8], fill=color)
    d.ellipse([cx - 12, cy - 4, cx + 12, cy + 4], fill=(250, 248, 240, 255))
    d.rectangle([cx - 26, cy - 2, cx + 26, cy + 6], fill=color)
    d.ellipse([cx - 26, cy - 2, cx + 26, cy + 10], fill=color)
    d.ellipse([cx - 12, cy + 1, cx + 12, cy + 8], fill=(250, 248, 240, 255))


def draw_chip_stack(img, cx, cy, colors):
    for i, c in enumerate(colors):
        draw_chip(img, cx, cy - i * 9, c)


def main():
    img = vgrad(W, H, (13, 27, 46), (4, 7, 13)).convert("RGBA")
    draw_background(img)
    draw_sleeping_food(img)
    # Jars first: the back dealer, then the two side players, so the
    # table drawn over them seats them behind it.
    draw_jar(img, 512, 700, 170, 210, mouth="o")
    draw_jar(img, 250, 800, 160, 220, mouth="smile")
    draw_jar(img, 774, 800, 160, 220, shades=True, mouth="smirk")
    draw_table(img)
    # Hands of cards fanned on the felt in front of each jar.
    red = (200, 40, 40, 255)
    black = (25, 25, 30, 255)
    draw_card_fan(img, 512, 668, [(-16, "heart", red), (0, "spade", black),
                                   (16, "diamond", red)])
    draw_card_fan(img, 360, 705, [(-16, "club", black), (0, "heart", red),
                                   (16, "spade", black)])
    draw_card_fan(img, 664, 705, [(-16, "diamond", red), (0, "club", black),
                                   (16, "heart", red)])
    # The pot: three chip stacks in the middle of the table.
    draw_chip_stack(img, 470, 742, [(200, 60, 60, 255), (240, 240, 235, 255),
                                     (60, 90, 200, 255)])
    draw_chip_stack(img, 512, 750, [(60, 90, 200, 255), (200, 60, 60, 255),
                                     (240, 240, 235, 255), (200, 60, 60, 255)])
    draw_chip_stack(img, 554, 742, [(240, 240, 235, 255), (60, 90, 200, 255)])
    # Side stacks: winnings piling up by each jar.
    draw_chip_stack(img, 410, 730, [(200, 60, 60, 255), (240, 240, 235, 255)])
    draw_chip_stack(img, 614, 730, [(60, 90, 200, 255), (200, 60, 60, 255),
                                     (240, 240, 235, 255)])
    # Warm bulb glow, then darkness closing in at the edges.
    img.alpha_composite(glow_layer((W, H), (512, 90), 380,
                                   (255, 220, 140), 110))
    img.alpha_composite(vignette_layer((W, H), 150))
    out = img.convert("RGB")
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "entry.png")
    out.save(path, "PNG", optimize=True)
    os.chmod(path, 0o644)
    size = os.path.getsize(path)
    print(f"wrote {path} {out.size[0]}x{out.size[1]} {size} bytes")
    assert size <= 1048576, "entry.png exceeds the 1 MiB gate"


if __name__ == "__main__":
    main()
