#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Deterministic, stdlib-only procedural illustration: a wide-eyed orange
tabby sitting bolt upright beside a toppled red mug and a glossy coffee
spill, one paw still hovering suspiciously over the evidence.
Writes $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png), 1024x1024.
"""
import math
import os
import random
import struct
import zlib

SS = 2                      # supersample factor for antialiasing
W = 1024 * SS
H = 1024 * SS
rng = random.Random(20261223)
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, f):
    return tuple(clamp(v * f) for v in c)


def row_span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def blend_span(y, x0, x1, color, alpha):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    ia = 1.0 - alpha
    for x in range(x0, x1 + 1):
        i = (y * W + x) * 3
        buf[i] = clamp(buf[i] * ia + color[0] * alpha)
        buf[i + 1] = clamp(buf[i + 1] * ia + color[1] * alpha)
        buf[i + 2] = clamp(buf[i + 2] * ia + color[2] * alpha)


def vgrad(y0, y1, top, bottom, x0=0, x1=None):
    if x1 is None:
        x1 = W - 1
    for y in range(int(y0), int(y1) + 1):
        t = (y - y0) / max(1.0, y1 - y0)
        row_span(y, x0, x1, mix(top, bottom, t))


def ellipse(cx, cy, rx, ry, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        d = (y - cy) / ry
        if abs(d) > 1:
            continue
        half = rx * math.sqrt(1 - d * d)
        c = mix(top, bottom, (d + 1) / 2)
        if alpha >= 1.0:
            row_span(y, cx - half, cx + half, c)
        else:
            blend_span(y, cx - half, cx + half, c, alpha)


def polygon(points, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        c = mix(top, bottom, (y - y0) / max(1, y1 - y0))
        for i in range(0, len(xs) - 1, 2):
            if alpha >= 1.0:
                row_span(y, xs[i], xs[i + 1], c)
            else:
                blend_span(y, xs[i], xs[i + 1], c, alpha)


def blob(cx, cy, rx, ry, wobble, seed, top, bottom=None, alpha=1.0):
    r = random.Random(seed)
    pts = []
    phases = [r.uniform(0, 6.28) for _ in range(3)]
    for i in range(72):
        a = i / 72 * math.tau
        k = 1 + wobble * (0.55 * math.sin(3 * a + phases[0])
                          + 0.3 * math.sin(5 * a + phases[1])
                          + 0.15 * math.sin(8 * a + phases[2]))
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    polygon(pts, top, bottom, alpha)


def thick_line(points, width, color, alpha=1.0):
    r = width / 2
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, r * 0.55)))
        for s in range(steps + 1):
            t = s / steps
            ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color,
                    alpha=alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
    pts = []
    steps = max(8, int(abs(a1 - a0) * 40))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    thick_line(pts, width, color, alpha)


def rounded_rect(x0, y0, x1, y1, rad, top, bottom=None):
    if bottom is None:
        bottom = top
    for y in range(int(y0), int(y1) + 1):
        t = (y - y0) / max(1.0, y1 - y0)
        inset = 0
        if y < y0 + rad:
            d = (y0 + rad - y) / rad
            inset = rad * (1 - math.sqrt(max(0.0, 1 - d * d)))
        elif y > y1 - rad:
            d = (y - (y1 - rad)) / rad
            inset = rad * (1 - math.sqrt(max(0.0, 1 - d * d)))
        row_span(y * SS, (x0 + inset) * SS, (x1 - inset) * SS,
                  mix(top, bottom, t))
        row_span(y * SS + 1, (x0 + inset) * SS, (x1 - inset) * SS,
                 mix(top, bottom, t))


# ---------------------------------------------------------------- palette
WALL_T, WALL_B = (246, 214, 168), (222, 168, 116)
WOOD_T, WOOD_B = (166, 106, 62), (116, 66, 36)
FUR_T, FUR_B = (244, 164, 84), (214, 118, 48)
FUR_DARK = (178, 88, 34)
CREAM = (255, 238, 214)
CREAM_B = (246, 214, 178)
PINK = (240, 140, 140)
RED_T, RED_B = (214, 64, 52), (150, 32, 30)
COFFEE_T, COFFEE_B = (96, 52, 28), (52, 26, 14)

# ---------------------------------------------------------------- room
vgrad(0, 660 * SS, WALL_T, WALL_B)
# window with warm daylight, left
rounded_rect(56, 64, 330, 470, 26, (255, 244, 205), (250, 214, 150))
rounded_rect(76, 84, 310, 450, 18, (255, 250, 226), (255, 226, 170))
row_span(0, 0, 0, (0, 0, 0))  # no-op keeps helpers honest
for x in (186, 192):
    for y in range(84 * SS, 450 * SS):
        row_span(y, x * SS, (x + 4) * SS, (214, 164, 104))
for y in range(258 * SS, 268 * SS):
    row_span(y, 76 * SS, 310 * SS, (214, 164, 104))
# sun glow + soft light wedge across the wall
ellipse(193, 210, 300, 270, (255, 252, 235), alpha=0.18)
polygon([(330, 120), (1024, 330), (1024, 660), (330, 470)],
        (255, 238, 196), alpha=0.08)
# shelf with blurred jars, right (background storytelling, kept quiet)
rounded_rect(700, 150, 972, 172, 8, (150, 96, 58), (120, 72, 42))
for jx, jw, jh, jc in [(724, 52, 92, (196, 120, 84)),
                       (792, 44, 74, (140, 168, 150)),
                       (850, 58, 104, (214, 176, 110)),
                       (922, 40, 66, (170, 110, 96))]:
    rounded_rect(jx, 150 - jh, jx + jw, 150, 12, shade(jc, 1.12), shade(jc, 0.82))
    rounded_rect(jx + 6, 150 - jh - 12, jx + jw - 6, 150 - jh + 4, 6,
                 shade(jc, 0.7), shade(jc, 0.55))
# small potted herb on the shelf end
polygon([(940, 150), (986, 150), (978, 104), (948, 104)],
        (178, 96, 64), (140, 70, 46))
for i in range(7):
    a = -2.6 + i * 0.32
    ex, ey = 963 + 52 * math.cos(a), 104 + 58 * math.sin(a)
    thick_line([(963, 106), (ex, ey)], 5, (96, 128, 84), alpha=0.85)
    ellipse(ex, ey, 17, 9, (110, 146, 94), (84, 116, 72), alpha=0.9)

# ---------------------------------------------------------------- table
vgrad(650 * SS, H - 1, WOOD_T, WOOD_B)
for y in range(650 * SS, 662 * SS):
    row_span(y, 0, W - 1, (196, 134, 82))
for py in (742, 838, 934):                       # plank seams
    for y in range(py * SS, (py + 5) * SS):
        row_span(y, 0, W - 1, (96, 54, 30))
for _ in range(130):                             # wood grain
    gy = rng.uniform(668, 1010)
    gx = rng.uniform(-40, 900)
    gl = rng.uniform(90, 320)
    thick_line([(gx, gy), (gx + gl * 0.5, gy + rng.uniform(-4, 4)),
                (gx + gl, gy + rng.uniform(-6, 6))],
               rng.uniform(1.6, 3.2), (132, 80, 44), alpha=0.35)

# soft contact shadows
ellipse(420, 905, 300, 62, (70, 38, 20), alpha=0.38)
ellipse(790, 885, 240, 52, (70, 38, 20), alpha=0.34)

# ---------------------------------------------------------------- spill
# glossy coffee pool spreading from the mug mouth toward bottom-right
blob(815, 888, 215, 72, 0.16, 7, COFFEE_T, COFFEE_B)
blob(690, 862, 120, 44, 0.2, 11, COFFEE_T, COFFEE_B)
blob(925, 930, 120, 40, 0.22, 13, shade(COFFEE_T, 0.92), COFFEE_B)
blob(815, 880, 175, 52, 0.14, 17, (122, 70, 38), COFFEE_T, alpha=0.55)
# splash droplets + a guilty trail of coffee paw prints
for dx, dy, dr in [(610, 920, 13), (655, 950, 9), (985, 862, 11),
                   (955, 812, 8), (585, 878, 8), (700, 975, 10),
                   (1010, 905, 9), (640, 845, 6)]:
    ellipse(dx, dy, dr, dr * 0.55, COFFEE_T, COFFEE_B)
for px, py, ps in [(612, 936, 1.0), (560, 962, 0.9), (508, 982, 0.8)]:
    ellipse(px, py, 15 * ps, 11 * ps, (74, 40, 22), alpha=0.85)
    for ox, oy in [(-17, -13), (-6, -19), (6, -19), (17, -13)]:
        ellipse(px + ox * ps, py + oy * ps, 6 * ps, 7.5 * ps,
                (74, 40, 22), alpha=0.85)
# specular streaks on the pool
arc(800, 878, 150, 40, 3.5, 5.6, 7, (255, 226, 180), alpha=0.5)
arc(880, 905, 95, 26, 3.7, 5.4, 5, (255, 226, 180), alpha=0.4)
ellipse(712, 852, 42, 9, (255, 232, 190), alpha=0.45)

# ---------------------------------------------------------------- tail
# curled around the base, striped, tip flicking up at the left
tail_pts = []
for i in range(41):
    t = i / 40
    a = math.pi * (0.95 - 1.15 * t)
    tail_pts.append((420 + 315 * math.cos(a), 872 + 66 * math.sin(a) - 60 * t * t))
thick_line(tail_pts, 58, shade(FUR_B, 0.94))
thick_line([(x, y - 8) for x, y in tail_pts], 40, FUR_T, alpha=0.55)
for i in range(4, 40, 6):
    x, y = tail_pts[i]
    thick_line([(x - 6, y - 26), (x + 4, y + 24)], 15, FUR_DARK, alpha=0.75)
ellipse(tail_pts[-1][0], tail_pts[-1][1], 30, 30, CREAM, CREAM_B)

# ---------------------------------------------------------------- cat body
# sitting haunches + tapered torso (parametric silhouette)
body = []
for i in range(65):
    t = i / 64
    a = t * math.tau
    # widen at the base, narrow at the shoulders
    rx = 215 - 62 * max(0.0, -math.sin(a))
    ry = 272
    body.append((425 + rx * math.cos(a), 618 + ry * math.sin(a)))
polygon(body, FUR_T, FUR_B)
ellipse(300, 800, 118, 108, shade(FUR_T, 0.97), FUR_B)   # left haunch
ellipse(552, 800, 112, 104, shade(FUR_T, 0.97), FUR_B)   # right haunch
ellipse(425, 700, 128, 190, CREAM, CREAM_B)              # chest bib
ellipse(425, 655, 92, 140, (255, 246, 228), CREAM, alpha=0.8)
# body tabby stripes on the flanks
for sx, sy, ln, ang in [(262, 640, 74, 0.5), (252, 712, 84, 0.35),
                        (268, 782, 78, 0.2), (588, 640, 74, -0.5),
                        (598, 712, 84, -0.35), (582, 782, 78, -0.2)]:
    thick_line([(sx, sy), (sx + ln * math.cos(ang), sy + ln * math.sin(ang))],
               17, FUR_DARK, alpha=0.55)
# planted front leg (left) + neat innocent paw
thick_line([(372, 700), (366, 852)], 64, shade(FUR_T, 0.99))
thick_line([(360, 710), (356, 845)], 30, shade(FUR_T, 1.08), alpha=0.6)
ellipse(364, 880, 52, 30, CREAM, CREAM_B)
for tx in (338, 364, 390):
    thick_line([(tx, 862), (tx, 892)], 5, (196, 150, 110), alpha=0.8)
# hind paws peeking out
ellipse(258, 888, 62, 30, CREAM, CREAM_B)
ellipse(592, 888, 60, 30, CREAM, CREAM_B)
for tx in (232, 258, 284, 566, 592, 618):
    thick_line([(tx, 870), (tx, 900)], 5, (196, 150, 110), alpha=0.8)

# ---------------------------------------------------------------- head
# ears first, tall and alert (the picture of innocence)
polygon([(268, 300), (300, 108), (408, 226)], shade(FUR_T, 0.96), FUR_B)
polygon([(582, 300), (550, 108), (442, 226)], shade(FUR_T, 0.96), FUR_B)
polygon([(300, 272), (316, 158), (378, 228)], (248, 178, 168), (236, 140, 140))
polygon([(550, 272), (534, 158), (472, 228)], (248, 178, 168), (236, 140, 140))
thick_line([(300, 108), (268, 300)], 10, FUR_DARK, alpha=0.5)
thick_line([(550, 108), (582, 300)], 10, FUR_DARK, alpha=0.5)
# broad round head with cheek fluff
ellipse(425, 392, 212, 186, (248, 176, 96), (224, 130, 58))
ellipse(252, 470, 62, 84, shade(FUR_T, 0.98), FUR_B)
ellipse(598, 470, 62, 84, shade(FUR_T, 0.98), FUR_B)
ellipse(425, 330, 168, 120, (252, 190, 116), alpha=0.55)  # forehead light
# forehead tabby 'M' stripes
for sx, ex in [(348, 360), (392, 398), (425, 425), (458, 452), (502, 490)]:
    thick_line([(sx, 232), (ex, 300)], 15, FUR_DARK, alpha=0.6)
# cheek stripes
for sx, sy, ex, ey in [(238, 420, 312, 436), (244, 472, 314, 478),
                       (612, 420, 538, 436), (606, 472, 536, 478)]:
    thick_line([(sx, sy), (ex, ey)], 13, FUR_DARK, alpha=0.5)
# muzzle
ellipse(425, 502, 118, 76, CREAM, CREAM_B)
ellipse(425, 478, 86, 52, (255, 248, 232), alpha=0.85)

# huge wide innocent eyes, staring straight at the viewer
for ex in (338, 512):
    ellipse(ex, 398, 62, 68, (255, 252, 246))                    # sclera hint
    ellipse(ex, 398, 56, 62, (116, 190, 96), (52, 122, 58))      # iris
    ellipse(ex, 398, 56, 30, (168, 224, 132), alpha=0.55)        # iris light
    ellipse(ex, 402, 34, 42, (24, 18, 16))                       # dilated pupil
    ellipse(ex - 16, 372, 15, 15, (255, 255, 255))               # catchlight
    ellipse(ex + 18, 426, 8, 8, (255, 255, 255), alpha=0.85)
    arc(ex, 398, 60, 66, math.pi * 1.08, math.pi * 1.92, 9, (90, 48, 26))
# raised 'who, me?' brows
arc(338, 330, 58, 34, math.pi * 1.12, math.pi * 1.88, 11, FUR_DARK, alpha=0.75)
arc(512, 330, 58, 34, math.pi * 1.12, math.pi * 1.88, 11, FUR_DARK, alpha=0.75)
# nose + tiny flat unbothered mouth
polygon([(404, 478), (446, 478), (425, 502)], (238, 122, 128), (216, 92, 104))
thick_line([(425, 502), (425, 518)], 6, (150, 84, 70))
arc(406, 518, 20, 13, 0.15, math.pi * 0.92, 6, (150, 84, 70))
arc(444, 518, 20, 13, math.pi * 0.08, math.pi * 0.85, 6, (150, 84, 70))
# whiskers, fanned and calm
for side in (-1, 1):
    for i, (dy, ln, lift) in enumerate([(-16, 190, -26), (2, 205, -4),
                                        (20, 188, 20), (38, 160, 42)]):
        x0 = 425 + side * 78
        thick_line([(x0, 492 + dy),
                    (x0 + side * ln * 0.55, 492 + dy + lift * 0.5),
                    (x0 + side * ln, 492 + dy + lift)],
                   4.5, (255, 250, 240), alpha=0.9)

# ---------------------------------------------------------------- mug
# toppled red mug on its side, mouth toward the spill (right)
ellipse(790, 852, 168, 40, (70, 38, 20), alpha=0.3)      # mug shadow
# handle arc poking up behind the body
arc(742, 742, 74, 66, math.pi * 0.95, math.pi * 2.05, 30, shade(RED_B, 0.9))
arc(742, 742, 74, 66, math.pi * 1.05, math.pi * 1.95, 16, RED_T, alpha=0.7)
# body: tapered cylinder lying down (bottom left, mouth right)
polygon([(648, 742), (848, 712), (872, 838), (660, 862)], RED_T, RED_B)
ellipse(654, 802, 34, 62, shade(RED_T, 1.02), shade(RED_B, 1.15))  # base
ellipse(654, 802, 21, 45, shade(RED_T, 0.82), RED_B)
# glossy highlight band along the body
polygon([(668, 756), (846, 728), (852, 758), (672, 788)],
        (255, 170, 150), alpha=0.55)
polygon([(676, 764), (840, 738), (844, 752), (680, 780)],
        (255, 226, 210), alpha=0.65)
# white stripe + heart-ish badge on the mug (family kitchenware)
polygon([(700, 736), (736, 732), (748, 852), (706, 856)],
        (255, 244, 230), alpha=0.92)
ellipse(790, 786, 30, 27, (255, 244, 230), alpha=0.95)
ellipse(778, 776, 15, 14, (255, 244, 230), alpha=0.95)
ellipse(802, 776, 15, 14, (255, 244, 230), alpha=0.95)
polygon([(764, 786), (816, 786), (790, 822)], (255, 244, 230), alpha=0.95)
# mouth rim + dark coffee still inside, dripping out
ellipse(858, 775, 40, 66, (255, 238, 224), (226, 196, 176))
ellipse(860, 775, 31, 56, (70, 38, 22), (40, 20, 12))
ellipse(852, 748, 14, 26, (150, 96, 58), alpha=0.8)
thick_line([(876, 828), (892, 866), (905, 884)], 13, COFFEE_T, alpha=0.95)
ellipse(908, 890, 16, 8, COFFEE_T, COFFEE_B)
# steam wisp curling from the spill (freshly knocked, seconds ago)
for sx, ph in [(868, 0.0), (918, 1.7)]:
    pts = [(sx + 16 * math.sin(ph + t * 4.2), 800 - t * 118)
           for t in [i / 24 for i in range(25)]]
    thick_line(pts, 6, (255, 250, 242), alpha=0.22)

# ------------------------------------------------- the incriminating paw
# right foreleg stretched out, paw hovering right over the mug handle
thick_line([(498, 706), (596, 724), (676, 716)], 60, shade(FUR_T, 0.99))
thick_line([(506, 690), (600, 706), (668, 700)], 28, shade(FUR_T, 1.09),
           alpha=0.65)
for sx in (556, 606):
    thick_line([(sx, 694), (sx + 8, 748)], 14, FUR_DARK, alpha=0.5)
ellipse(706, 714, 54, 40, CREAM, CREAM_B)                # hovering paw
ellipse(706, 700, 44, 28, (255, 248, 232), alpha=0.8)
for tx in (676, 706, 736):                               # toe beans lines
    thick_line([(tx, 726), (tx, 748)], 5, (196, 150, 110), alpha=0.85)
ellipse(706, 742, 17, 11, PINK, alpha=0.9)               # main pad, exposed
for tx in (672, 694, 718, 740):
    ellipse(tx, 726, 8, 7, PINK, alpha=0.85)
# one drop of coffee on the paw pad — the smoking gun
ellipse(722, 748, 7, 9, COFFEE_T, COFFEE_B)

# ---------------------------------------------------------------- fur
# seeded short strokes hugging head/body silhouettes for a soft coat
def fur_strokes(cx, cy, rx, ry, count, colors, avoid=None):
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(0.55, 0.99)
        x, y = cx + rx * rr * math.cos(a), cy + ry * rr * math.sin(a)
        if avoid and avoid(x, y):
            continue
        ln = rng.uniform(10, 24)
        dx, dy = math.cos(a + 1.35), math.sin(a + 1.35)
        thick_line([(x, y), (x + dx * ln, y + dy * ln)],
                   rng.uniform(2.2, 3.6), rng.choice(colors), alpha=0.2)


fur_strokes(425, 392, 205, 180, 650,
            [(255, 204, 140), (238, 158, 86), (214, 120, 58)],
            avoid=lambda x, y: (abs(x - 338) < 92 and abs(y - 398) < 98)
            or (abs(x - 512) < 92 and abs(y - 398) < 98)
            or (abs(x - 425) < 140 and y > 428))
fur_strokes(425, 618, 208, 265, 800,
            [(255, 204, 140), (238, 158, 86), (214, 120, 58)],
            avoid=lambda x, y: y < 575 or (abs(x - 425) < 120 and y > 520))

# warm vignette to seat the frame
for i in range(26):
    inset = i * 7
    alpha = 0.028
    for y in range(inset * SS, (inset + 7) * SS):
        blend_span(y, inset * SS, (1024 - inset) * SS, (90, 44, 20), alpha)
        blend_span(H - 1 - y, inset * SS, (1024 - inset) * SS,
                   (90, 44, 20), alpha)
    for y in range(inset * SS, H - inset * SS):
        blend_span(y, inset * SS, (inset + 7) * SS, (90, 44, 20), alpha)
        blend_span(y, (1024 - inset - 7) * SS, (1024 - inset) * SS,
                   (90, 44, 20), alpha)

# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1]
                          + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2]
                          + buf[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
