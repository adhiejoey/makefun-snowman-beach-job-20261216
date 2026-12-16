#!/usr/bin/env python3
"""Snowman on His First Beach Job: The Melting Ice Cream Seller.

Original procedural illustration, Python standard library only.
Drawn at 2x and box-downsampled to a square 1024x1024 PNG for smooth edges.
No text, no logos, no known characters.

The joke: the striped umbrella shades the ice cream, not the snowman.
He is standing in full summer sun, melting into his own puddle,
giving a brave thumbs-up anyway. First day, full sun, no complaints.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor (2x, then box-downsample)
W = H = 1024 * S
px = bytearray(W * H * 3)


def C(hexstr):
    """'#rrggbb' -> (r, g, b) tuple."""
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def put(x, y, col):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(col)


def blend_put(x, y, col, a):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i] = int(px[i] * (1 - a) + col[0] * a)
        px[i + 1] = int(px[i + 1] * (1 - a) + col[1] * a)
        px[i + 2] = int(px[i + 2] * (1 - a) + col[2] * a)


def vgradient(y0, y1, top, bot):
    y0, y1 = int(y0 * S), int(y1 * S)
    for y in range(max(0, y0), min(H, y1)):
        t = (y - y0) / max(1, y1 - y0)
        col = bytes(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        row = col * W
        px[y * W * 3:(y + 1) * W * 3] = row


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    x0, x1 = int(cx - rx), int(cx + rx + 1)
    y0, y1 = int(cy - ry), int(cy + ry + 1)
    for y in range(max(0, y0), min(H, y1)):
        dy = (y - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        xa, xb = max(0, int(cx - half)), min(W, int(cx + half + 1))
        if alpha >= 1.0:
            seg = bytes(col) * (xb - xa)
            i = (y * W + xa) * 3
            px[i:i + len(seg)] = seg
        else:
            for x in range(xa, xb):
                blend_put(x, y, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def rect(x0, y0, x1, y1, col, alpha=1.0):
    x0, y0, x1, y1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    for y in range(max(0, y0), min(H, y1)):
        xa, xb = max(0, x0), min(W, x1)
        if alpha >= 1.0:
            seg = bytes(col) * (xb - xa)
            i = (y * W + xa) * 3
            px[i:i + len(seg)] = seg
        else:
            for x in range(xa, xb):
                blend_put(x, y, col, alpha)


def rrect(x0, y0, x1, y1, r, col, alpha=1.0):
    # rounded rectangle via corner circles + rects
    rect(x0 + r, y0, x1 - r, y1, col, alpha)
    rect(x0, y0 + r, x1, y1 - r, col, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col, alpha)


def poly(points, col, alpha=1.0):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys) + 1)
    n = len(pts)
    for y in range(max(0, y0), min(H, y1)):
        nodes = []
        for i in range(n):
            xa, ya = pts[i]
            xb, yb = pts[(i + 1) % n]
            if (ya <= y < yb) or (yb <= y < ya):
                nodes.append(xa + (y - ya) / (yb - ya) * (xb - xa))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa = max(0, int(nodes[i]))
            xb = min(W, int(nodes[i + 1] + 1))
            if xb <= xa:
                continue
            if alpha >= 1.0:
                seg = bytes(col) * (xb - xa)
                j = (y * W + xa) * 3
                px[j:j + len(seg)] = seg
            else:
                for x in range(xa, xb):
                    blend_put(x, y, col, alpha)


def line(x0, y0, x1, y1, w, col, alpha=1.0):
    # thick line with round caps: stamp circles along the segment
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(dist * S / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col, alpha)


def arc(cx, cy, r, a0, a1, w, col, ry=None):
    # stroked arc, angles in degrees, 0 = east, positive = clockwise (y down)
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * r / 40))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + r * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def wedge(cx, cy, rx, ry, a0, a1, col):
    # filled pie slice of an ellipse (for umbrella / beach ball stripes)
    pts = [(cx, cy)]
    steps = max(4, int(abs(a1 - a0) / 4))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    poly(pts, col)


def drop(cx, cy, r, col, alpha=1.0):
    """Teardrop: circle with a point on top."""
    circle(cx, cy, r, col, alpha)
    poly([(cx - r * 0.72, cy - r * 0.35), (cx + r * 0.72, cy - r * 0.35),
          (cx, cy - r * 2.1)], col, alpha)


def cone_scoop(cx, top_y, scoop_col, r=34, cherry=True):
    """One ice-cream cone: waffle cone + scoop + drip + cherry."""
    # cone
    poly([(cx - r * 0.82, top_y + r * 0.55), (cx + r * 0.82, top_y + r * 0.55),
          (cx, top_y + r * 2.75)], C("#d99a4e"))
    poly([(cx - r * 0.82, top_y + r * 0.55), (cx, top_y + r * 0.55),
          (cx, top_y + r * 2.75)], C("#c9853d"))
    for t in (0.25, 0.5, 0.75):  # waffle cross-hatch hints
        yy = top_y + r * (0.55 + 2.2 * t)
        half = r * 0.82 * (1 - t)
        line(cx - half, yy, cx + half, yy - r * 0.28, 3, C("#b5762f"))
    # scoop with a melting skirt
    circle(cx, top_y, r, scoop_col)
    for dx in (-0.62, -0.2, 0.25, 0.66):
        circle(cx + dx * r, top_y + r * 0.78, r * 0.30, scoop_col)
    ellipse(cx - r * 0.35, top_y - r * 0.38, r * 0.34, r * 0.20, C("#ffffff"), 0.55)
    if cherry:
        circle(cx + r * 0.18, top_y - r * 0.92, r * 0.30, C("#e63b4e"))
        ellipse(cx + r * 0.08, top_y - r * 1.02, r * 0.10, r * 0.07, C("#ffffff"), 0.8)
        arc(cx + r * 0.2, top_y - r * 1.25, r * 0.28, -60, 40, 3.5, C("#5d8a3c"))


# ---------------------------------------------------------------- palette
SKY_T, SKY_B = C("#5ec8ee"), C("#c9f1fc")
SEA_T, SEA_B = C("#1fa8b8"), C("#57cfd4")
SAND_T, SAND_B = C("#ffe3a3"), C("#f7c873")
SNOW, SNOW_SH, SNOW_OL = C("#ffffff"), C("#d7ecf7"), C("#8fc3da")
INK = C("#2b3440")
RED, RED_D = C("#ef476f"), C("#d6335c")
TEAL, TEAL_D = C("#17a398"), C("#0e7c74")
CREAM = C("#fff6e5")
WOOD, WOOD_D = C("#a9744f"), C("#7d5233")
WATER = C("#7fd4f2")

# ---------------------------------------------------------------- sky / sun
vgradient(0, 470, SKY_T, SKY_B)

# sun, top right, with chunky rays
sun_cx, sun_cy = 858, 138
for k in range(12):
    a = math.radians(k * 30 + 8)
    x0 = sun_cx + 92 * math.cos(a)
    y0 = sun_cy + 92 * math.sin(a)
    x1 = sun_cx + (128 if k % 2 == 0 else 112) * math.cos(a)
    y1 = sun_cy + (128 if k % 2 == 0 else 112) * math.sin(a)
    line(x0, y0, x1, y1, 17, C("#ffb703"))
circle(sun_cx, sun_cy, 84, C("#ffd60a"))
circle(sun_cx, sun_cy, 72, C("#ffe45e"))
ellipse(sun_cx - 24, sun_cy - 28, 26, 16, C("#fff3b0"), 0.8)

# clouds (one small one is already giving up and drifting away)
for cx, cy, sc in ((150, 108, 1.0), (470, 74, 0.72), (660, 196, 0.55)):
    for dx, dy, r in ((-58, 10, 34), (-18, -12, 46), (30, -6, 40), (66, 12, 30)):
        circle(cx + dx * sc, cy + dy * sc, r * sc, C("#ffffff"), 0.95)
    ellipse(cx, cy + 20 * sc, 92 * sc, 24 * sc, C("#ffffff"), 0.95)

# seagulls
for cx, cy, sc in ((250, 215, 1.0), (345, 165, 0.75), (585, 130, 0.85)):
    arc(cx - 20 * sc, cy, 22 * sc, 195, 340, 5, C("#3d6e8c"))
    arc(cx + 20 * sc, cy, 22 * sc, 200, 345, 5, C("#3d6e8c"))

# ---------------------------------------------------------------- sea / sand
vgradient(452, 640, SEA_T, SEA_B)
rect(0, 446, 1024, 456, C("#e8fbff"))           # bright horizon line
# wave scallops
seed = 1234567


def rnd():
    global seed
    seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    return seed / 0x7FFFFFFF


for row, yy in enumerate((492, 540, 588)):
    for i in range(9):
        xx = 30 + i * 118 + (56 if row % 2 else 0) + rnd() * 22
        arc(xx, yy + rnd() * 8, 30, 185, 355, 6, C("#d9f7fb"))
# sparkles on the water under the sun
for _ in range(26):
    xx, yy = 700 + rnd() * 310, 465 + rnd() * 155
    line(xx - 13, yy, xx + 13, yy, 5, C("#fff7c2"))

vgradient(628, 1024, SAND_T, SAND_B)
# foamy shoreline
for i in range(12):
    ellipse(20 + i * 92, 640 + (10 if i % 2 else -4), 58, 17, C("#ffffff"), 0.9)
ellipse(512, 648, 560, 20, C("#fff3d6"), 0.55)
# sand speckles + a few shells
for _ in range(240):
    xx, yy = rnd() * 1024, 665 + rnd() * 350
    ellipse(xx, yy, 3 + rnd() * 4, 2 + rnd() * 2.5, C("#e8b25f"), 0.7)
for cx, cy, col in ((105, 700, C("#ffb3c6")), (945, 760, C("#ffc8dd")), (60, 905, C("#ffafcc"))):
    for k in range(5):
        a = math.radians(180 + k * 36)
        line(cx, cy, cx + 20 * math.cos(a), cy + 20 * math.sin(a), 6, col)
    circle(cx, cy, 7, col)

# ground shadows
ellipse(392, 908, 238, 40, C("#d99e4e"), 0.55)
ellipse(790, 900, 205, 34, C("#d99e4e"), 0.55)

# ---------------------------------------------------------------- the puddle
# He is already standing in himself.
ellipse(404, 892, 258, 46, C("#8fdcf7"))
ellipse(404, 886, 232, 38, C("#b5ebfd"))
ellipse(320, 880, 74, 15, C("#e3f7ff"), 0.9)
arc(300, 888, 52, 15, 165, 5, C("#5fb8dd"), ry=13)
arc(478, 894, 42, 15, 165, 5, C("#5fb8dd"), ry=11)

# ---------------------------------------------------------------- ice-cream cart
# gerobak-style cart on the right; umbrella shades the scoops, NOT him.
cart_x0, cart_x1 = 632, 946
# umbrella pole (behind everything of the cart)
line(788, 300, 788, 640, 11, WOOD_D)
# umbrella canopy: tall red/white dome, scallops hanging on the lower rim
umb_cx, umb_cy, umb_rx, umb_ry = 788, 356, 228, 148
for k in range(8):  # scalloped valance: drawn first, canopy covers the tops
    sx = umb_cx - umb_rx + (k + 0.5) * (2 * umb_rx / 8)
    circle(sx, umb_cy + 4, 27, RED_D if k % 2 == 0 else C("#f2e3c6"))
for k in range(8):
    a0 = 180 + k * 22.5
    wedge(umb_cx, umb_cy, umb_rx, umb_ry, a0, a0 + 22.5,
          RED if k % 2 == 0 else CREAM)
circle(umb_cx, umb_cy - umb_ry - 4, 13, RED_D)
line(umb_cx, umb_cy - umb_ry - 4, umb_cx, umb_cy - umb_ry - 30, 7, WOOD_D)
ellipse(umb_cx - 70, umb_cy - 62, 90, 26, C("#ffffff"), 0.28)

# scoops on display, safely in the shade
scoop_cols = [C("#ff8fab"), C("#95d5b2"), C("#b08968"), C("#ffe5a8")]
for i, col in enumerate(scoop_cols):
    cone_scoop(678 + i * 82, 566, col, r=33)
# counter the cones stand in
rrect(cart_x0 - 8, 648, cart_x1 + 8, 686, 14, WOOD)
rrect(cart_x0 - 8, 648, cart_x1 + 8, 664, 8, C("#c08a5c"))
# cart body
rrect(cart_x0, 686, cart_x1, 842, 16, TEAL)
rrect(cart_x0, 686, cart_x1, 716, 12, TEAL_D)
# front panel: cream board with a big painted cone emblem (no text)
rrect(672, 724, 906, 826, 14, CREAM)
cone_scoop(789, 758, C("#ff8fab"), r=27, cherry=True)
# side stripes + handle (gerobak push-handle on the right)
for i in range(3):
    rect(cart_x0 + 14, 730 + i * 34, cart_x0 + 34, 748 + i * 34, CREAM, 0.85)
line(cart_x1, 720, 992, 700, 13, WOOD_D)
line(992, 700, 992, 742, 13, WOOD_D)
# big spoked wheels + support leg
for wx in (690, 888):
    circle(wx, 862, 46, WOOD_D)
    circle(wx, 862, 37, C("#e9c46a"))
    for k in range(6):
        a = math.radians(k * 60 + 15)
        line(wx, 862, wx + 34 * math.cos(a), 862 + 34 * math.sin(a), 7, WOOD)
    circle(wx, 862, 11, WOOD_D)
line(789, 842, 789, 892, 13, WOOD_D)
ellipse(789, 896, 30, 8, WOOD_D)

# ---------------------------------------------------------------- snowman
# Big, centre-left, in FULL sun. Sagging, dripping, unbothered (allegedly).
# stick arms first (behind body edges where they attach)
BROWN = C("#6f4a2f")
# left arm raised: thumbs-up
line(300, 618, 168, 508, 17, BROWN)
line(214, 562, 176, 516, 11, BROWN)          # twig fingers hint
# right arm out toward the customer, holding a cone
line(492, 622, 574, 544, 17, BROWN)
line(532, 578, 566, 530, 11, BROWN)

# body: three sagging balls, outline + blue shade crescent + white top
for cx, cy, rx, ry in ((392, 792, 178, 128), (392, 612, 138, 116), (392, 438, 112, 104)):
    ellipse(cx, cy + 5, rx + 6, ry + 6, SNOW_OL)
    ellipse(cx, cy, rx, ry, SNOW_SH)
    ellipse(cx - rx * 0.10, cy - ry * 0.14, rx * 0.94, ry * 0.92, SNOW)
# melting skirt where base meets puddle
for dx, r in ((-150, 34), (-92, 42), (-30, 36), (38, 44), (104, 38), (156, 30)):
    circle(392 + dx, 884, r, SNOW)
ellipse(392, 872, 180, 40, SNOW)
# drips running down the belly
for dx, ln in ((-118, 66), (128, 84), (-52, 44)):
    line(392 + dx, 700, 392 + dx, 700 + ln, 15, C("#cdeffb"))
    drop(392 + dx, 716 + ln, 13, WATER)

# vendor apron on the middle/base (street-seller uniform)
poly([(322, 646), (462, 646), (492, 856), (292, 856)], CREAM)
poly([(322, 646), (462, 646), (470, 706), (314, 706)], C("#ffe9c9"))
for i in range(5):  # red stripes at the apron hem
    x = 316 + i * 38
    poly([(x, 812), (x + 19, 812), (x + 23, 856), (x + 2, 856)], RED)
rrect(356, 742, 428, 796, 10, C("#ffe9c9"))   # pocket
cone_scoop(392, 756, C("#95d5b2"), r=17, cherry=False)
line(322, 646, 356, 566, 10, RED)             # apron straps
line(462, 646, 428, 566, 10, RED)
# coal buttons above the apron
circle(392, 578, 11, INK)
circle(392, 618, 11, INK)
# bow tie at the neck, wilting in the heat
poly([(392, 540), (348, 518), (352, 566)], RED)
poly([(392, 540), (436, 518), (432, 566)], RED_D)
circle(392, 540, 12, RED_D)

# ---- head / face: brave grin, drooping carrot
# rosy melting cheeks
ellipse(318, 478, 30, 19, C("#ffb3c6"), 0.9)
ellipse(466, 478, 30, 19, C("#ffb3c6"), 0.9)
# eyes: one squeezed happy, one winking at the customer
arc(348, 436, 21, 195, 345, 9, INK, ry=16)
arc(438, 436, 21, 195, 345, 9, INK, ry=16)
# raised brave eyebrows
arc(348, 408, 24, 205, 330, 8, INK, ry=13)
arc(438, 404, 24, 210, 335, 8, INK, ry=13)
# drooping carrot nose: chain of shrinking circles along a sagging curve
for i in range(15):
    t = i / 14
    x = 392 + 96 * t
    y = 456 + 58 * t * t          # gravity wins
    r = 17 * (1 - t) + 3
    circle(x, y, r, C("#f4842c") if i % 2 == 0 else C("#e8731f"))
line(404, 448, 414, 466, 4, C("#c85a12"))
line(432, 458, 440, 476, 4, C("#c85a12"))
# big open grin with tongue, slightly lopsided (melting)
wedge(388, 486, 52, 42, 8, 172, C("#7c2d3e"))
ellipse(388, 512, 30, 15, C("#ff8fab"))
arc(388, 486, 52, 8, 172, 8, INK, ry=42)
rect(352, 478, 424, 492, SNOW)    # tidy the top lip line back to snow
arc(388, 486, 52, 20, 160, 7, INK, ry=42)
# chin drip, mid-fall
line(430, 528, 430, 552, 12, C("#cdeffb"))
drop(430, 566, 12, WATER)
drop(338, 596, 10, WATER, 0.9)

# vendor cap, tilted and sagging (he is NOT giving up the uniform)
wedge(392, 392, 104, 62, 180, 360, CREAM)
wedge(392, 392, 104, 62, 180, 360, CREAM)
for k in range(4):  # red cap stripes
    a0 = 180 + k * 45
    wedge(392, 392, 104, 62, a0 + 14, a0 + 30, RED)
ellipse(392, 394, 112, 20, RED_D)             # cap band
ellipse(392, 388, 112, 18, RED)
circle(392, 330, 15, RED)                     # cap button, sliding
# cap drip
drop(486, 420, 11, WATER)

# sweat drops flying off (the effort is real)
for cx, cy, r in ((252, 392, 15), (226, 462, 12), (532, 398, 14), (552, 472, 11), (292, 318, 11)):
    drop(cx, cy, r, WATER)
    ellipse(cx - r * 0.3, cy - r * 0.2, r * 0.32, r * 0.22, C("#ffffff"), 0.85)
# heat squiggles above his head
for cx in (318, 392, 466):
    pts = [(cx + 13 * math.sin(i / 3.2), 296 - i * 11) for i in range(7)]
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], 7, C("#ff9f1c"))

# ---- hands
# left mitten thumbs-up (the whole performance in one gesture)
line(172, 498, 190, 440, 40, SNOW_OL)         # thumb, outlined
line(172, 498, 190, 440, 31, SNOW)
circle(156, 500, 37, SNOW_OL)
circle(156, 498, 34, SNOW)
arc(146, 496, 20, 300, 60, 6, SNOW_OL, ry=17)  # curled fingers
arc(156, 512, 26, 25, 155, 6, SNOW_OL, ry=20)  # mitten cuff line
# right mitten holding the cone out to sell
cone_scoop(598, 452, C("#ff8fab"), r=38)
circle(578, 540, 28, SNOW_OL)
circle(578, 538, 25, SNOW)
# drip from the offered scoop onto his hand (even the product is melting)
drop(566, 522, 9, C("#ff8fab"))

# a brave little paper boat sailing on his puddle (ambush twist #2),
# drawn last so it sits in front of the melting skirt
poly([(566, 902), (656, 902), (630, 928), (590, 928)], C("#ff8fab"))
poly([(611, 902), (611, 852), (648, 902)], C("#ffffff"))
poly([(611, 902), (611, 862), (578, 902)], C("#ffd6e0"))
line(611, 852, 611, 902, 4, C("#d9a7b8"))

# ---------------------------------------------------------------- beach props
# beach ball, bottom left
bx, by, br = 118, 884, 66
circle(bx, by, br + 4, C("#e0a458"))
for k, col in enumerate((RED, CREAM, C("#ffd60a"), CREAM, TEAL, CREAM)):
    wedge(bx, by, br, br, k * 60 - 90, (k + 1) * 60 - 90, col)
circle(bx, by, 15, CREAM)
ellipse(bx - 24, by - 30, 20, 12, C("#ffffff"), 0.55)
# bucket + spade near the puddle
poly([(196, 920), (252, 920), (242, 972), (206, 972)], TEAL)
rect(192, 908, 256, 924, TEAL_D)
arc(224, 912, 30, 180, 360, 6, TEAL_D, ry=22)
line(268, 968, 292, 928, 9, RED)
ellipse(298, 920, 15, 20, RED)
# starfish on the sand, bottom right
sx, sy = 962, 952
for k in range(5):
    a = math.radians(-90 + k * 72)
    line(sx, sy, sx + 34 * math.cos(a), sy + 34 * math.sin(a), 17, C("#ff9f68"))
circle(sx, sy, 13, C("#ffb088"))

# ---------------------------------------------------------------- output
def downsample():
    """Box-downsample the 2x canvas to 1024x1024 RGB bytes."""
    out = bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i = x * 6
            j = o + x * 3
            out[j] = (px[r0 + i] + px[r0 + i + 3] + px[r1 + i] + px[r1 + i + 3]) >> 2
            out[j + 1] = (px[r0 + i + 1] + px[r0 + i + 4] + px[r1 + i + 1] + px[r1 + i + 4]) >> 2
            out[j + 2] = (px[r0 + i + 2] + px[r0 + i + 5] + px[r1 + i + 2] + px[r1 + i + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    row = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or (
        "/output" if os.path.isdir("/output") else "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    write_png(path, downsample())
    print(path)


if __name__ == "__main__":
    main()
