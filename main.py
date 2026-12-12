#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Inside the fridge, the leftovers are mid-poker-game around a cheese wheel
while the milk stands guard with a flashlight and the cake sneaks away
leaving a crumb trail. Pure stdlib: a tiny rasteriser + PNG encoder,
fully deterministic. Writes /output/entry.png (1024x1024).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2                      # supersample, then box-downscale for clean edges
SW, SH = W * SS, H * SS
px = bytearray(SW * SH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def blend(x, y, col, a=1.0):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        if a >= 1.0:
            px[i], px[i + 1], px[i + 2] = col
        elif a > 0:
            px[i] = int(px[i] + (col[0] - px[i]) * a)
            px[i + 1] = int(px[i + 1] + (col[1] - px[i + 1]) * a)
            px[i + 2] = int(px[i + 2] + (col[2] - px[i + 2]) * a)


def rect(x0, y0, x1, y1, col, a=1.0):
    x0, y0, x1, y1 = [int(v * SS) for v in (x0, y0, x1, y1)]
    for y in range(max(0, y0), min(SH, y1)):
        base = y * SW * 3
        for x in range(max(0, x0), min(SW, x1)):
            i = base + x * 3
            if a >= 1.0:
                px[i], px[i + 1], px[i + 2] = col
            else:
                px[i] = int(px[i] + (col[0] - px[i]) * a)
                px[i + 1] = int(px[i + 1] + (col[1] - px[i + 1]) * a)
                px[i + 2] = int(px[i + 2] + (col[2] - px[i + 2]) * a)


def ellipse(cx, cy, rx, ry, col, a=1.0):
    x0, x1 = int((cx - rx) * SS), int((cx + rx) * SS)
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for y in range(max(0, y0), min(SH, y1 + 1)):
        dy = (y / SS - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        xa, xb = int((cx - half) * SS), int((cx + half) * SS)
        for x in range(max(0, xa), min(SW, xb + 1)):
            blend(x, y, col, a)


def rrect(x0, y0, x1, y1, r, col, a=1.0):
    rect(x0 + r, y0, x1 - r, y1, col, a)
    rect(x0, y0 + r, x1, y1 - r, col, a)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, col, a)


def poly(pts, col, a=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for xx in range(int(xs[i] * SS), int(xs[i + 1] * SS) + 1):
                blend(xx, yy, col, a)


def line(x1, y1, x2, y2, w, col, a=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for s in range(steps + 1):
        t = s / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, col, a)


def arc(cx, cy, r, a0, a1, w, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * r))
    prev = None
    for s in range(steps + 1):
        t = a0 + (a1 - a0) * s / steps
        p = (cx + r * math.cos(t), cy + r * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col, alpha)
        prev = p


def eyes(cx, cy, gap, r, look=(0, 0), lid=False):
    for s in (-1, 1):
        ex = cx + s * gap
        ellipse(ex, cy, r, r * 1.15, C("#ffffff"))
        ellipse(ex + look[0], cy + look[1], r * 0.45, r * 0.5, C("#17202b"))
        ellipse(ex + look[0] + r * 0.18, cy + look[1] - r * 0.2,
                r * 0.16, r * 0.16, C("#ffffff"))
        if lid:
            rect(ex - r, cy - r * 1.2, ex + r, cy - r * 0.25, C("#000000"), 0.0)


def smile(cx, cy, r, col=None, flip=False):
    col = col or C("#17202b")
    if flip:
        arc(cx, cy + r * 0.7, r, math.pi * 1.15, math.pi * 1.85, 5, col)
    else:
        arc(cx, cy, r, math.pi * 0.15, math.pi * 0.85, 5, col)


def card(cx, cy, ang, pip):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-26, -38), (26, -38), (26, 38), (-26, 38)):
        pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
    poly([(x + 3, y + 4) for x, y in pts], C("#000000"), 0.18)
    poly(pts, C("#fffdf4"))
    ellipse(cx, cy, 9, 9, pip)
    ellipse(cx - 14 * ca + 24 * sa, cy - 14 * sa - 24 * ca, 5, 5, pip)


def draw():
    # ---- dark kitchen -------------------------------------------------
    for y in range(H):
        t = y / H
        col = tuple(int(a + (b - a) * t) for a, b in
                    zip(C("#0a1024"), C("#1b2440")))
        rect(0, y, W, y + 1, col)
    rect(0, 905, W, H, C("#11182e"))                    # floor
    line(0, 905, W, 905, 3, C("#2a3860"))
    for x in range(-200, 1200, 150):                    # floor boards
        line(x, H, x + 90, 905, 3, C("#0c1226"))
    # moon window, left
    rrect(38, 300, 158, 470, 10, C("#24335c"))
    rrect(50, 312, 146, 458, 8, C("#101d3d"))
    ellipse(112, 352, 24, 24, C("#f4ecd2"))
    ellipse(102, 344, 21, 21, C("#101d3d"))
    line(98, 312, 98, 458, 6, C("#24335c"))
    line(50, 385, 146, 385, 6, C("#24335c"))
    rng = random.Random(3)
    for _ in range(26):
        ellipse(rng.uniform(56, 140), rng.uniform(318, 452), 2, 2,
                C("#cdd9ff"), 0.8)
    # wall clock: exactly 3:00
    ellipse(100, 168, 62, 62, C("#0d152e"))
    ellipse(100, 168, 56, 56, C("#e8e2cf"))
    for k in range(12):
        a = k * math.pi / 6
        line(100 + 44 * math.cos(a), 168 + 44 * math.sin(a),
             100 + 51 * math.cos(a), 168 + 51 * math.sin(a), 4, C("#33415e"))
    line(100, 168, 100, 128, 8, C("#17202b"))           # minute hand up
    line(100, 168, 136, 168, 10, C("#17202b"))          # hour hand at 3
    ellipse(100, 168, 7, 7, C("#c9403d"))

    # ---- fridge body + open door --------------------------------------
    poly([(858, 92), (968, 140), (968, 880), (858, 938)], C("#274b5c"))
    poly([(858, 92), (968, 140), (968, 880), (858, 938)], C("#000000"), 0.12)
    for i, yy in enumerate((250, 470, 690)):            # door shelves
        poly([(872, yy + i * 6), (954, yy + 34 + i * 6),
              (954, yy + 52 + i * 6), (872, yy + 24 + i * 6)], C("#9fd8d2"), 0.55)
    for bx, by, bc in ((900, 205, "#c9403d"), (930, 425, "#e8a13a"),
                       (905, 645, "#7fb069")):          # sauce bottles
        poly([(bx, by), (bx + 22, by + 8), (bx + 22, by + 62),
              (bx, by + 52)], C(bc))
    line(884, 430, 884, 590, 10, C("#c7d6dd"))          # handle
    poly([(858, 938), (968, 880), (1024, 1024), (700, 1024)],
         C("#ffe9a8"), 0.10)                            # light spill
    rrect(178, 52, 862, 952, 26, C("#31566b"))
    rrect(196, 70, 844, 934, 20, C("#1d3a4a"))
    # interior, cool gradient
    for y in range(88, 918):
        t = (y - 88) / 830
        col = tuple(int(a + (b - a) * t) for a, b in
                    zip(C("#eafaf4"), C("#a8dcd6")))
        rect(214, y, 826, y + 1, col)
    # bulb glow
    for r, a in ((300, 0.10), (210, 0.12), (130, 0.16), (70, 0.22)):
        ellipse(520, 120, r, r * 0.72, C("#fff3b0"), a)
    ellipse(520, 112, 26, 18, C("#fff8d6"))
    ellipse(520, 112, 13, 9, C("#ffffff"))
    # back-wall vent slits
    for i in range(5):
        rect(455 + i * 26, 150, 470 + i * 26, 156, C("#7fb8b2"), 0.6)

    def shelf(y):
        rect(214, y, 826, y + 10, C("#ffffff"), 0.75)
        rect(214, y + 10, 826, y + 16, C("#6fa8a2"), 0.55)
        ellipse(520, y + 26, 290, 14, C("#5d8f96"), 0.18)

    # ---- top shelf: the sleepers --------------------------------------
    # jam jar, snoring
    rrect(268, 252, 348, 356, 16, C("#b23a48"))
    rect(262, 236, 354, 256, C("#e8c15a"))
    ellipse(308, 308, 30, 34, C("#d95d6a"), 0.8)
    arc(292, 300, 10, math.pi * 0.1, math.pi * 0.9, 5, C("#3a1420"))
    arc(326, 300, 10, math.pi * 0.1, math.pi * 0.9, 5, C("#3a1420"))
    ellipse(309, 330, 8, 10, C("#3a1420"))
    for i, (zx, zy, s) in enumerate(((368, 238, 16), (398, 206, 22),
                                     (436, 166, 30))):  # Zzz
        line(zx, zy, zx + s, zy, 6, C("#5b7fa6"))
        line(zx + s, zy, zx, zy + s, 6, C("#5b7fa6"))
        line(zx, zy + s, zx + s, zy + s, 6, C("#5b7fa6"))
    # egg carton with one egg peeking over the edge
    poly([(540, 356), (560, 292), (760, 292), (780, 356)], C("#d9c39a"))
    poly([(540, 356), (560, 292), (780, 356)], C("#c8ab7c"))
    for ex in (600, 660, 720):
        ellipse(ex, 292, 26, 30, C("#fff6e3"))
    eyes(660, 288, 11, 7, look=(-3, 2))
    ellipse(660, 306, 5, 4, C("#17202b"))
    # yogurt pot with a nightcap
    poly([(790 - 44, 356), (790 - 34, 282), (790 + 34, 282),
          (790 + 44, 356)], C("#f2f0e6"))
    rect(756, 306, 824, 330, C("#7fb069"))
    poly([(758, 284), (790, 226), (812, 262), (846, 246), (824, 284)],
         C("#5b7fa6"))
    ellipse(848, 244, 11, 11, C("#ffffff"))
    arc(776, 296, 8, math.pi * 0.1, math.pi * 0.9, 4, C("#33415e"))
    arc(802, 296, 8, math.pi * 0.1, math.pi * 0.9, 4, C("#33415e"))
    shelf(356)

    # ---- middle shelf: poker night ------------------------------------
    # pickle (left, sunglasses, smug)
    ellipse(300, 512, 52, 118, C("#4e9b47"))
    ellipse(282, 512, 20, 104, C("#67b95c"))
    for bx, by in ((276, 452), (322, 486), (288, 556), (326, 596)):
        ellipse(bx, by, 7, 10, C("#3c7d38"))
    rrect(252, 452, 348, 484, 14, C("#141a24"))         # shades
    line(252, 462, 236, 448, 7, C("#141a24"))
    line(268, 476, 292, 458, 6, C("#ffffff"), 0.55)
    arc(300, 512, 20, math.pi * 0.25, math.pi * 0.75, 6, C("#173d16"))
    line(338, 556, 404, 596, 15, C("#4e9b47"))          # arm to cards
    # egg (centre-left, nervous)
    ellipse(448, 520, 56, 72, C("#fff6e3"))
    ellipse(430, 500, 20, 34, C("#ffffff"), 0.8)
    eyes(448, 506, 18, 12, look=(5, -2))
    line(424, 478, 442, 486, 6, C("#8a6d3b"))           # worried brows
    line(472, 478, 454, 486, 6, C("#8a6d3b"))
    arc(448, 552, 13, math.pi * 1.15, math.pi * 1.85, 5, C("#8a6d3b"))
    ellipse(412, 536, 10, 7, C("#f4a9a0"), 0.8)
    ellipse(484, 536, 10, 7, C("#f4a9a0"), 0.8)
    line(492, 560, 540, 592, 13, C("#f0dfbc"))
    # sausage (centre-right, bluffing big)
    rrect(560, 448, 636, 612, 38, C("#b3543f"))
    rrect(574, 462, 598, 598, 12, C("#c96a50"))
    eyes(598, 506, 17, 12, look=(-5, 0))
    smile(598, 528, 17)
    for ty in (560, 580):                               # grill marks
        line(572, ty, 624, ty - 8, 6, C("#8a3b2a"), 0.7)
    line(566, 566, 522, 596, 14, C("#b3543f"))
    # carrot (right, all-in)
    poly([(716, 440), (776, 440), (746, 632)], C("#ef7d31"))
    poly([(716, 440), (746, 440), (746, 632)], C("#f79a4e"))
    for ang in (-0.7, -0.25, 0.25, 0.7):                # leafy hair
        line(746, 442, 746 + 52 * math.sin(ang), 442 - 62 * math.cos(ang),
             11, C("#4e9b47"))
    eyes(746, 492, 16, 11, look=(-4, 3))
    ellipse(746, 524, 12, 9, C("#7a3410"))              # open mouth
    line(724, 540, 760, 548, 6, C("#c65a1e"))
    line(726, 570, 762, 580, 6, C("#c65a1e"))
    line(722, 556, 664, 596, 13, C("#ef7d31"))
    # cheese-wheel poker table
    ellipse(520, 648, 238, 34, C("#5d8f96"), 0.25)
    rect(292, 612, 748, 646, C("#e0a83c"))
    ellipse(520, 646, 228, 30, C("#e0a83c"))
    ellipse(520, 612, 228, 34, C("#f6c453"))
    for hx, hy, hr in ((392, 606, 20), (640, 620, 15), (520, 628, 12),
                       (452, 624, 10), (700, 604, 11)):
        ellipse(hx, hy, hr, hr * 0.45, C("#dfa63a"))
    # cards in hands / on table
    card(414, 588, -0.35, C("#c9403d"))
    card(448, 600, 0.15, C("#17202b"))
    card(548, 600, -0.12, C("#c9403d"))
    card(668, 592, 0.4, C("#17202b"))
    card(512, 610, 0.05, C("#c9403d"))
    # chip stacks (peas & berries)
    for cx, col in ((470, "#c9403d"), (586, "#3a6ea5"), (632, "#7fb069")):
        for i in range(4):
            ellipse(cx, 622 - i * 7, 17, 7, C(col))
            ellipse(cx, 620 - i * 7, 17, 7, C("#ffffff"), 0.18)
    shelf(648)

    # ---- bottom shelf: the guard & the getaway ------------------------
    # milk carton on guard duty
    poly([(300, 706), (344, 668), (388, 706)], C("#d7dee6"))   # gable roof
    line(300, 706, 344, 668, 5, C("#aebfcc"))
    line(388, 706, 344, 668, 5, C("#aebfcc"))
    rrect(300, 700, 388, 884, 8, C("#fdfdfd"))
    rect(300, 756, 388, 812, C("#3a6ea5"))
    ellipse(344, 784, 24, 20, C("#ffffff"), 0.9)        # cow patch spot
    ellipse(336, 778, 9, 7, C("#33415e"))
    eyes(344, 728, 16, 11, look=(6, 1))
    line(318, 706, 340, 712, 6, C("#33415e"))           # stern brows
    line(370, 706, 348, 712, 6, C("#33415e"))
    line(332, 750, 356, 750, 5, C("#33415e"))
    poly([(322, 676), (344, 646), (366, 676)], C("#33415e"))  # guard cap
    rect(318, 672, 370, 680, C("#17202b"))
    line(384, 796, 446, 822, 15, C("#d7dee6"))          # arm + torch
    poly([(438, 806), (472, 816), (468, 842), (436, 834)], C("#e8c15a"))
    poly([(470, 812), (700, 748), (716, 884), (470, 844)],
         C("#fff3b0"), 0.30)                            # flashlight beam
    # cake slice making its escape, caught in the beam
    poly([(640, 884), (640, 782), (792, 836), (792, 884)], C("#f7dcc0"))
    poly([(640, 782), (792, 836), (792, 858), (640, 806)], C("#f2a7bb"))
    poly([(640, 782), (700, 760), (792, 836)], C("#f9c6d4"))   # frosting top
    ellipse(700, 764, 17, 17, C("#c9403d"))             # cherry
    line(700, 750, 714, 728, 5, C("#5d3a1a"))
    ellipse(648, 794, 19, 19, C("#bde3dc"))             # the bite taken out
    ellipse(634, 816, 14, 14, C("#bde3dc"))
    eyes(724, 822, 15, 10, look=(-6, -1))               # guilty glance back
    ellipse(724, 848, 7, 6, C("#7a3b4d"))
    line(668, 884, 652, 902, 9, C("#7a3b4d"))           # tiptoe legs
    line(756, 884, 772, 902, 9, C("#7a3b4d"))
    rng2 = random.Random(11)                            # crumb trail
    for i in range(9):
        cx = 628 - i * 20 + rng2.uniform(-5, 5)
        cy = 892 + rng2.uniform(-4, 6)
        ellipse(cx, cy, rng2.uniform(3, 6), rng2.uniform(2, 4), C("#e0b98a"))
    shelf(884)

    # cold mist spilling out + vignette + grain
    for i in range(7):
        ellipse(300 + i * 78, 928 + (i % 2) * 10, 74, 20, C("#dff6f2"), 0.16)
    rng3 = random.Random(42)
    for _ in range(2600):
        x, y = rng3.randrange(SW), rng3.randrange(SH)
        v = rng3.choice((-14, 14))
        i = (y * SW + x) * 3
        for k in range(3):
            px[i + k] = max(0, min(255, px[i + k] + v))
    cx, cy = SW / 2, SH / 2
    maxd = math.hypot(cx, cy)
    for y in range(SH):
        for x in range(SW):
            d = math.hypot(x - cx, y - cy) / maxd
            if d > 0.62:
                f = 1 - 0.38 * (d - 0.62) / 0.38
                i = (y * SW + x) * 3
                px[i] = int(px[i] * f)
                px[i + 1] = int(px[i + 1] * f)
                px[i + 2] = int(px[i + 2] * f)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            o = (y * W + x) * 3
            for k in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * SW + x * SS) * 3 + k
                    for dx in range(SS):
                        s += px[base + dx * 3]
                out[o + k] = s // (SS * SS)
    return out


def write_png(path, data):
    raw = b"".join(b"\x00" + bytes(data[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body +
                struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    data = downscale()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = write_png(path, data)
    except OSError:
        path = "entry.png"
        size = write_png(path, data)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
