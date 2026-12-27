"""Draw the mod's title logo: `python tools/bc_title_art.py [out folder]` (needs Pillow, numpy and scipy).

"BEYOND CHAOS" with the moogle at its end, as Beyond Chaos's own SNES title has it, drawn anew as curves so that it is
sharp at the remaster's size, over an emblem of the port's own: a split crystal with a feathered and a leather wing.

  title_letters.png   what the title's demo burns its flames through: black, with holes for the letters
  title_emblem.png    the red emblem that the demo fades in behind them, on the same 2048x1024 sheet
  title_logo.png      the title screen's picture, all of it at once (1728x530, as the game's)

Shapes are SVG path strings (M L C Z, absolute) in units of one SNES pixel, y down; a glyph is a list of (+, path) to
fill and (-, path) to cut, in order.
"""
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "plugin", "BcPlugin", "art")
OVER = 3                                    # drawn this many times larger, then scaled down

CAP, BASE = 14.0, 51.6                      # the small capitals' top and foot; the big B and C reach 3 to 67


NUMBER = r"-?(?:\d+(?:\.\d+)?|\.\d+)"


def points(args):
    v = [float(x) for x in re.findall(NUMBER, args)]
    return list(zip(v[::2], v[1::2]))


def shift(shapes, dx):
    return [(s, re.sub(f"({NUMBER}),({NUMBER})", lambda m: f"{float(m[1]) + dx:.3f},{m[2]}", p)) for s, p in shapes]


def flat(path, steps=24):
    """The path's closed outlines as point lists."""
    out, now = [], []
    for op, args in re.findall(r"([MLCZ])([^MLCZ]*)", path):
        p = points(args)
        if op == "M":
            now = [p[0]]
            out.append(now)
            now.extend(p[1:])
        elif op == "L":
            now.extend(p)
        elif op == "C":
            for i in range(0, len(p), 3):
                a, (b, c, d) = now[-1], p[i:i + 3]
                for k in range(1, steps + 1):
                    t = k / steps
                    u = 1 - t
                    now.append(tuple(u * u * u * a[j] + 3 * u * u * t * b[j] + 3 * u * t * t * c[j] + t * t * t * d[j]
                                     for j in (0, 1)))
    return [o for o in out if len(o) > 2]


def stem(x0, x1, top=CAP, foot=BASE, left=2.2, right=2.2, tops=True, feet=True):
    """An upright stroke with bracketed serifs."""
    def end(y, d):                          # d: +1 the serif opens downward (a top), -1 a foot
        return (f"M{x0 - left},{y} L{x1 + right},{y} L{x1 + right},{y + d * .8} "
                f"C{x1 + right * .5},{y + d * 1.1} {x1},{y + d * 1.8} {x1},{y + d * 4.5} L{x0},{y + d * 4.5} "
                f"C{x0},{y + d * 1.8} {x0 - left * .5},{y + d * 1.1} {x0 - left},{y + d * .8} Z")
    g = [("+", f"M{x0},{top} L{x1},{top} L{x1},{foot} L{x0},{foot} Z")]
    if tops:
        g.append(("+", end(top, 1)))
    if feet:
        g.append(("+", end(foot, -1)))
    return g


def cap(x0, x1, a, b, y=CAP):
    """The thin serif x0..x1 over a slanted stroke that runs from a to b at the serif's foot."""
    return ("+", f"M{x0},{y} L{x1},{y} L{x1},{y + .8} C{(x1 + b) / 2},{y + 1.1} {b},{y + 1.8} {b},{y + 4.5} "
                 f"L{a},{y + 4.5} C{a},{y + 1.8} {(x0 + a) / 2},{y + 1.1} {x0},{y + .8} Z")


O = [("+", "M8.6,13.5 C14.2,13.5 17.2,17.6 17.2,24.5 L17.2,41 C17.2,48 14.2,52.1 8.6,52.1 C3,52.1 0,48 0,41 L0,24.5 "
           "C0,17.6 3,13.5 8.6,13.5 Z"),
     ("-", "M8.6,14.9 C11.6,14.9 12.3,18.6 12.3,23.6 L12.3,42 C12.3,47 11.6,50.7 8.6,50.7 C5.6,50.7 4.9,47 4.9,42 "
           "L4.9,23.6 C4.9,18.6 5.6,14.9 8.6,14.9 Z")]

GLYPHS = {
    # letter: (width, shapes)
    "B*": (26.5, [
        ("+", "M0,2.6 C5,3.2 11,2.8 16.4,2.8 C22.4,2.8 24.2,7.4 24.2,14.4 C24.2,20.8 22,24.8 17.6,27.3 "
              "C23.8,29 27,33.8 27,41.4 C27,52 20.4,56.6 13,60.2 C8.6,62.4 5,64.4 2.6,67.4 C3.4,64 3.6,60.6 3.6,56 "
              "L3.6,9.4 C3.6,6 2.6,4 0,2.6 Z"),
        ("-", "M8.8,6.2 C10,5.2 11.6,4.8 13.4,4.8 C17.6,4.8 19,8.2 19,14 C19,20 17,23.4 12.4,23.8 C11,23.9 9.8,24.2 8.8,25 Z"),
        ("-", "M8.8,30.4 C10.2,29 11.8,28.6 13.6,28.6 C19.6,28.6 21.8,33.6 21.8,41 C21.8,50 17,53.4 12.4,55.8 "
              "C10.8,56.6 9.6,57.2 8.8,58 Z"),
    ]),
    "E": (14.5, stem(2.2, 6.6, right=0) + [
        ("+", "M5,14 L13,14 L13.7,22 C12.7,18 11,15.7 6.6,15.7 L5,15.7 Z"),
        ("+", "M6,28.9 C9.6,28.9 10.7,27.4 11.3,24.6 L11.8,24.6 L11.8,35.2 L11.3,35.2 C10.7,32.4 9.6,30.9 6,30.9 Z"),
        ("+", "M5,51.6 L13.6,51.6 L14.7,41.6 C13.3,47 11.2,49.8 6.6,49.8 L5,49.8 Z"),
    ]),
    "Y": (17.5, [
        cap(0, 8.8, 2.7, 7.8), cap(11.2, 17.2, 12.5, 14.8),
        ("+", "M1.8,14.4 L6.9,14.4 L11.2,33.6 L11.2,41 L6.8,41 L6.8,37.4 Z"),
        ("+", "M13.3,14.4 L15.5,14.4 L11.2,38.4 L9.6,34.2 Z"),
        ("+", "M6.8,38 L11.2,38 L11.2,66 C9.6,63.2 8.2,61.6 5.4,60.4 C6.4,59.6 6.8,58.4 6.8,56 Z"),
    ]),
    "O": (17.2, O),
    "N": (18, [
        ("+", "M-.6,14 L6.3,14 L7.7,18.5 L2.6,18.5 C2.6,16 1.6,15.1 -.6,14.8 Z"),
        ("+", "M2.6,17 L4.5,17 L4.5,50 L2.6,50 Z"),
        ("+", "M-.4,51.6 L7.4,51.6 L7.4,50.8 C5.4,50.5 4.5,49.6 4.5,47 L2.6,47 C2.6,49.6 1.6,50.5 -.4,50.8 Z"),
        ("+", "M1.2,14.4 L6.4,14.4 L15.6,43 L15.6,52.2 L14.2,52.2 L2.6,19 Z"),
        ("+", "M13.7,15 L15.6,15 L15.6,50 L13.7,46 Z"),
        ("+", "M10.8,14 L18.4,14 L18.4,14.8 C16.4,15.1 15.6,16 15.6,18.6 L13.7,18.6 C13.7,16 12.8,15.1 10.8,14.8 Z"),
    ]),
    "D": (18, stem(2.2, 6.6, right=0) + [
        ("+", "M5,14 L8.4,14 C14.8,14 18,19.4 18,32.4 C18,46 14.8,51.6 8.4,51.6 L5,51.6 Z"),
        ("-", "M6.6,15.6 L8,15.6 C11.8,15.6 13,20.4 13,32.6 C13,45.2 11.8,50 8,50 L6.6,50 Z"),
    ]),
    "C*": (21.5, [
        ("+", "M20.9,2.4 L20.2,14.6 C18.4,8 15.8,4.8 12.2,4.8 C7,4.8 5.4,10.4 5.4,20 L5.4,50 C5.4,59.4 7,65 12,65 "
              "C16.6,65 19,60.4 20.6,51.4 L21.4,51.8 C20.8,62.6 17.4,67.4 11.6,67.4 C3.8,67.4 0,61 0,49.4 L0,20.6 "
              "C0,9 3.8,2.6 11.6,2.6 C14.6,2.6 17,3.8 18.6,5.8 C19.4,4.8 19.9,3.8 20.2,2.4 Z"),
    ]),
    "H": (18, stem(2.2, 6.4) + stem(11.6, 15.8) + [("+", "M6,34 L12,29.6 L12,31.6 L6,36 Z")]),
    "A": (18.6, [
        ("+", "M8.4,11.8 L10.4,13.6 L4.2,49 L2.2,49 Z"),
        ("+", "M8.4,11.8 C10,12.6 11,13.8 11.4,16 L17.2,49 L12.2,49 L7.6,20.4 Z"),
        ("+", "M5,37.6 L12.4,37.6 L12.6,39.4 L4.8,39.4 Z"),
        ("+", "M-.2,51.6 L6.4,51.6 L6.4,50.8 C4.8,50.5 4,49.4 4.3,46.8 L2.6,46.8 C2.1,49.4 1.3,50.5 -.2,50.8 Z"),
        ("+", "M10.2,51.6 L19.2,51.6 L19.2,50.8 C17.8,50.5 17,49.4 16.6,46.8 L11.9,46.8 C12.3,49.4 11.6,50.5 10.2,50.8 Z"),
    ]),
    "S": (15, [
        ("+", "M13,13.6 L13.3,24 L12.7,24 C11.9,18.4 10.2,15.3 7.4,15.3 C5.2,15.3 4.3,17 4.3,19.6 C4.3,24 7,27.4 9.8,31.4 "
              "C12.8,35.6 14.9,38.6 14.9,43 C14.9,48.8 12.2,52.1 8,52.1 C5.6,52.1 4,51.2 2.9,49.8 C2,50.4 1.5,51 1.2,52 "
              "L.6,52 L.2,40.6 L.8,40.6 C1.8,47 4,50.4 7,50.4 C9.4,50.4 10.4,48.6 10.4,45.8 C10.4,41.4 7.8,37.8 5,33.8 "
              "C2.2,29.8 0,26.8 0,22.4 C0,16.8 2.9,13.5 7,13.5 C9.2,13.5 10.6,14.4 11.6,15.8 C12.1,15.2 12.4,14.6 12.5,13.6 Z"),
    ]),
}


def moogle():
    """The moogle at the end: a silhouette with its face and seams cut out of it."""
    def oval(x, y, rx, ry):
        k = .5523
        return (f"M{x - rx},{y} C{x - rx},{y - ry * k} {x - rx * k},{y - ry} {x},{y - ry} C{x + rx * k},{y - ry} {x + rx},{y - ry * k} "
                f"{x + rx},{y} C{x + rx},{y + ry * k} {x + rx * k},{y + ry} {x},{y + ry} C{x - rx * k},{y + ry} {x - rx},{y + ry * k} {x - rx},{y} Z")
    return [
        # the wings, behind
        ("+", "M16,41.5 C19,36.4 22.6,34.2 27.4,34 C26.2,35.6 26,36.8 26.4,38.4 C24.6,38.4 23.8,39.2 23.8,41 C22,41 21.2,41.8 21,43.4 C19.4,43 17.6,43.4 16.4,45 Z"),
        ("+", "M7,41.5 C4,36.4 .4,34.2 -4.4,34 C-3.2,35.6 -3,36.8 -3.4,38.4 C-1.6,38.4 -.8,39.2 -.8,41 C1,41 1.8,41.8 2,43.4 C3.6,43 5.4,43.4 6.6,45 Z"),
        ("-", oval(11.5, 45.6, 7.1, 8.6)),
        # the body, the feet and the arms
        ("+", "M11.5,38 C15.4,38 17.6,42 17.6,46 C17.6,50.4 15,52.4 11.5,52.4 C8,52.4 5.4,50.4 5.4,46 C5.4,42 7.6,38 11.5,38 Z"),
        ("+", oval(7.7, 52.6, 3.3, 2.1)), ("+", oval(15.3, 52.6, 3.3, 2.1)),
        ("-", "M11.5,49.6 C10.9,50.6 10.7,51.6 10.7,55 L12.3,55 C12.3,51.6 12.1,50.6 11.5,49.6 Z"),
        ("-", "M8.4,43 C8.6,45 8,46.6 6.6,47.8 L6.1,47.2 C7.3,46.2 7.8,44.8 7.7,43 Z"),
        ("-", "M14.6,43 C14.4,45 15,46.6 16.4,47.8 L16.9,47.2 C15.7,46.2 15.2,44.8 15.3,43 Z"),
        # the ears, the head
        ("-", oval(11.5, 31, 10, 8.9)),
        ("+", "M3.2,30 C1.8,25.8 1.8,22.6 3,19 C6,20.2 8.2,21.8 9.8,24.4 Z"),
        ("+", "M19.8,30 C21.2,25.8 21.2,22.6 20,19 C17,20.2 14.8,21.8 13.2,24.4 Z"),
        ("+", oval(11.5, 31, 9.2, 8.1)),
        ("-", "M4.1,25.2 C3.6,23.6 3.6,22.4 3.9,21 C5.2,21.6 6.2,22.4 7,23.4 C5.8,23.8 4.8,24.4 4.1,25.2 Z"),
        ("-", "M18.9,25.2 C19.4,23.6 19.4,22.4 19.1,21 C17.8,21.6 16.8,22.4 16,23.4 C17.2,23.8 18.2,24.4 18.9,25.2 Z"),
        # the pompom on its stalk
        ("+", "M11,24 C10.8,21 11.4,18.4 13.2,16.2 L14,16.8 C12.4,18.8 11.9,21 12,24 Z"),
        ("+", oval(14.6, 13.6, 3.6, 3.5)),
        # the face: smiling eyes, the nose, the mouth
        ("-", "M4.8,30.4 C5.2,27.9 8.4,27.9 8.8,30.4 L8,30.6 C7.6,29.1 6,29.1 5.6,30.6 Z"),
        ("-", "M14.2,30.4 C14.6,27.9 17.8,27.9 18.2,30.4 L17.4,30.6 C17,29.1 15.4,29.1 15,30.6 Z"),
        ("-", oval(11.5, 32.2, 2.5, 2)), ("+", oval(11.5, 32.2, 1.8, 1.35)),
        ("-", "M8.4,34.8 C9.2,36.9 13.8,36.9 14.6,34.8 L15.2,35.2 C14,37.9 9,37.9 7.8,35.2 Z"),
    ]


GLYPHS["@"] = (32, shift(moogle(), 4.4))

# what the logo says: the glyph, and the gap before it
LINE = [("B*", 0), ("E", 1.6), ("Y", .6), ("O", -.6), ("N", 2.2), ("D", 1.6), ("C*", 19), ("H", 1.4), ("A", .6), ("O", 1.2), ("S", 2.2), ("@", 4)]


def start(glyph):
    """Where the glyph begins in the line; the line's whole width for None."""
    x = 0
    for g, gap in LINE:
        x += gap
        if g == glyph:
            break
        x += GLYPHS[g][0]
    return x


def paint(size, shapes, at, scale):
    """0..1 coverage of the shapes; at: where the origin goes, scale: pixels per unit in x and y."""
    w, h = size
    im = Image.new("L", (w * OVER, h * OVER), 0)
    d = ImageDraw.Draw(im)
    for sign, path in shapes:
        for o in flat(path):
            d.polygon([((at[0] + x * scale[0]) * OVER, (at[1] + y * scale[1]) * OVER) for x, y in o], fill=255 if sign == "+" else 0)
    return np.asarray(im.resize(size, Image.LANCZOS), dtype=np.float32) / 255


def letters(size, at, scale):
    shapes, x = [], 0
    for g, gap in LINE:
        x += gap
        shapes += shift(GLYPHS[g][1], x)
        x += GLYPHS[g][0]
    return paint(size, shapes, at, scale)


def feather(x, y, angle, length, broad, bend=.18):
    """One feather from its root at x, y: a blade that bends and ends in a point."""
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def at(u, v):
        v += bend * length * u * u
        return f"{x + ca * u * length - sa * v:.3f},{y + sa * u * length + ca * v:.3f}"
    b = broad
    return (f"M{at(0, -b * .25)} C{at(.25, -b)} {at(.7, -b * .9)} {at(1, 0)} C{at(.75, b * .55)} {at(.35, b * .7)} {at(0, b * .25)} Z")


def emblem():
    """The crystal, split down its middle, with a feathered wing on its left and a leather one on its right."""
    g = []
    # the feathered wing: three rows, the long ones first, each cut free of the row under it
    for n, spread, root, long, broad in ((9, (188, 262), (-9, -4), (88, 60), 8.5), (8, (186, 268), (-8, -7), (60, 42), 7.5), (6, (192, 276), (-7, -10), (35, 26), 6.5)):
        for i in range(n):
            t = i / (n - 1)
            a = spread[0] + (spread[1] - spread[0]) * t
            l = long[0] + (long[1] - long[0]) * t
            x, y = root[0] - 5 * (1 - t), root[1] - 12 * t
            g.append(("-", feather(x, y, a, l + 2.6, broad + 2.6)))
            g.append(("+", feather(x, y, a, l, broad)))
    # the leather wing: an arm, three fingers and the skin hung between them
    g += [
        ("+", "M8,-8 C18,-24 28,-46 34,-72 C38,-64 40,-58 41,-52 C56,-58 74,-60 92,-54 C84,-50 79,-45 77,-38 C87,-34 94,-27 98,-16 "
              "C89,-18 82,-16 77,-11 C80,-4 80,4 76,14 C70,6 62,2 53,3 C51,9 47,15 40,20 C38,11 32,5 24,4 C20,2 13,0 8,2 Z"),
        ("-", "M12,-10 C21,-26 30,-46 34.4,-62 C36,-56 37,-50 37.4,-46 C30,-32 22,-20 13,-8 Z"),
        ("-", "M16,-8 C26,-22 34,-34 41,-46 C54,-51 68,-53 80,-52 C74,-47 71,-42 70,-37 C52,-32 34,-22 17,-6 Z"),
        ("-", "M20,-5 C36,-18 54,-28 71,-33 C79,-30 85,-26 89,-20 C82,-20 76,-17 71.5,-13 C54,-14 36,-11 20,-3.6 Z"),
        ("-", "M22,-2 C38,-8 54,-10.4 70,-9.6 C73,-4 74,1 73,6 C67,1 60,-1.4 51,-1 C41,-2.4 31,-2.2 22,-.8 Z"),
        ("-", "M24,.6 C33,.2 41,.4 48.4,2.4 C47,7 45,10.6 42,13.4 C39,7 33,2.4 24,1.4 Z"),
    ]
    # the crystal: two halves drifting apart, cut into faces, and the splinters it throws
    g += [("-", "M0,-52 L17,-26 L15,30 L-1,62 L-17,28 L-16,-24 Z"),
          ("+", "M-3.4,-45 L-3.4,-20 L-13,-23 Z"), ("+", "M-13.4,-20.4 L-4,-17.6 L-6.4,2 L-13.8,-1 Z"),
          ("+", "M-13.8,2 L-6.2,5 L-3.6,24 L-13.6,26 Z"), ("+", "M-12.8,28.8 L-3.6,27 L-3.2,53 Z"),
          ("+", "M2.6,-47 L14,-24.4 L2.6,-20.6 Z"), ("+", "M2.6,-17.8 L14.2,-21.6 L13.4,2 L.4,-1.4 Z"),
          ("+", "M.6,1.6 L13.2,4.8 L12.4,27 L3.4,23.4 Z"), ("+", "M3.4,26.6 L11.6,29.8 L2,57 Z"),
          ("+", "M-22,40 L-16.6,36.6 L-18,49 Z"), ("+", "M18,42 L22.6,33 L24.6,43.4 Z"), ("+", "M-9.6,54 L-6.6,51 L-6,60.6 Z"),
          ("+", "M10,58 L14.4,49 L13.8,62.4 Z"), ("+", "M26,30 L30.4,25 L30,34.6 Z"), ("+", "M-29,30 L-25,27.4 L-25.6,37 Z")]
    return g


def fall(h, w, top, foot, stops):
    """A column of colour from top to foot (rows), as h x w x 3."""
    t = np.clip((np.arange(h) - top) / max(1, foot - top), 0, 1)
    xs = [s[0] for s in stops]
    return np.stack([np.interp(t, xs, [s[1][c] for s in stops]) for c in range(3)], -1)[:, None, :].repeat(w, 1)


RED = [(0, (92, 4, 8)), (.35, (168, 8, 14)), (.62, (238, 14, 18)), (.8, (214, 34, 12)), (1, (130, 16, 12))]       # the demo's
INK = [(0, (14, 4, 6)), (.3, (40, 4, 8)), (.55, (190, 8, 14)), (.75, (236, 16, 20)), (1, (110, 8, 14))]            # the title's


def over(dst, rgb, a):
    """rgb with coverage a over a float RGBA picture (straight alpha)."""
    a = a[..., None]
    out = a + dst[..., 3:] * (1 - a)
    dst[..., :3] = np.where(out > 1e-6, (rgb * a + dst[..., :3] * dst[..., 3:] * (1 - a)) / np.maximum(out, 1e-6), dst[..., :3])
    dst[..., 3:] = out


def grow(a, r):
    """The shape a, r pixels larger all round."""
    return np.clip(r + .5 - ndimage.distance_transform_edt(a < .5), 0, 1)


def save(rgba, path):
    a = np.clip(rgba, 0, 255).round().astype(np.uint8)
    Image.fromarray(a, "RGBA").save(path, optimize=True)
    print(f"{os.path.basename(path)}: {a.shape[1]}x{a.shape[0]}, {os.path.getsize(path) // 1024} KB")


# One layout for all three, in the demo's screen units (1920x1080 around 0,0, y up), in the place of the game's logo:
# its letters are 1367 wide, and it reaches from 424 down to -19
LETTER = (5.1, 4.72)                        # of one SNES pixel
WING = 2.7                                  # of one of the emblem's units
LEFT, TOP = -start(None) * LETTER[0] / 2, 296
HEART = (LEFT + (start("C*") - 9.5) * LETTER[0], 160)          # the crystal, between the two words


class Sheet:
    """A picture of size w x h: px per screen unit, and the screen point at its top left corner."""
    def __init__(self, w, h, px, left, top):
        self.size, self.px, self.left, self.top = (w, h), px, left, top

    def at(self, x, y):
        return (x - self.left) * self.px, (self.top - y) * self.px

    def letters(self):
        return letters(self.size, self.at(LEFT, TOP), (LETTER[0] * self.px, LETTER[1] * self.px))

    def emblem(self):
        return paint(self.size, emblem(), self.at(*HEART), (WING * self.px, WING * self.px))

    def fall(self, top, foot, stops):
        return fall(self.size[1], self.size[0], self.at(0, top)[1], self.at(0, foot)[1], stops)

    def flat(self, value):
        return np.full((self.size[1], self.size[0], 3), value, np.float32)


DEMO = Sheet(2048, 1024, 2048 / 1440, 30 - 720, 276 + 360)     # the quad of the game's emblem: 1440x720 around 30,276
TITLE = Sheet(1728 * 3, 530 * 3, 3 * 986 / 1367, -865 * 1367 / 986, 424 + 99 * 1367 / 986)     # drawn 3 times larger


def draw(out):
    os.makedirs(out, exist_ok=True)
    top, foot = HEART[1] + 98 * WING, HEART[1] - 62 * WING
    a, e = DEMO.letters(), DEMO.emblem()
    save(np.concatenate([DEMO.flat(0), 255 * (1 - a[..., None])], -1), os.path.join(out, "title_letters.png"))
    save(np.concatenate([DEMO.fall(top, foot, RED), 255 * e[..., None]], -1), os.path.join(out, "title_emblem.png"))
    a, e = TITLE.letters(), TITLE.emblem()                      # black letters edged in white, over the emblem
    logo = np.zeros((TITLE.size[1], TITLE.size[0], 4), np.float32)
    over(logo, TITLE.flat(255), grow(e, 3 * 1.5))
    over(logo, TITLE.fall(top, foot, INK), e)
    over(logo, TITLE.flat(255), grow(a, 3 * 2.4))
    over(logo, TITLE.flat(0), a)
    logo[..., :3] *= logo[..., 3:]                              # a clear pixel's colour has no part in the smaller one's
    small = logo.reshape(530, 3, 1728, 3, 4).mean((1, 3))
    small[..., :3] /= np.maximum(small[..., 3:], 1e-6)
    small[..., 3] *= 255
    save(small, os.path.join(out, "title_logo.png"))


if __name__ == "__main__":
    draw(sys.argv[1] if len(sys.argv) > 1 else OUT)
