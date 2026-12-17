#!/usr/bin/env python3
"""Always Awake - a retro-futuristic night-shift operator mission patch.

Pure standard library. Draws one flat four-colour emblem (deep navy, cream,
orange, teal) with a small procedural rasterizer at 2x supersampling, then
writes a deterministic 1024x1024 PNG.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor for anti-aliasing
W = SIZE * SS

NAVY = (13, 27, 56)
CREAM = (245, 233, 201)
ORANGE = (240, 116, 43)
TEAL = (23, 151, 145)

buf = bytearray(W * W * 3)


# ---------------------------------------------------------------- rasterizer
def _span(y, x0, x1, color):
    """Fill a horizontal span on supersampled row y (1024-space coords)."""
    yy = int(round(y * SS))
    if yy < 0 or yy >= W:
        return
    xa = max(0, int(round(x0 * SS)))
    xb = min(W - 1, int(round(x1 * SS)))
    if xb < xa:
        return
    start = (yy * W + xa) * 3
    buf[start:start + (xb - xa + 1) * 3] = bytes(color) * (xb - xa + 1)


def fill_rect(x0, y0, x1, y1, color):
    y = y0
    while y <= y1:
        _span(y, x0, x1, color)
        y += 1.0 / SS


def fill_circle(cx, cy, r, color):
    y = cy - r
    while y <= cy + r:
        dy = y - cy
        half = math.sqrt(max(0.0, r * r - dy * dy))
        _span(y, cx - half, cx + half, color)
        y += 1.0 / SS


def fill_ellipse(cx, cy, rx, ry, color):
    y = cy - ry
    while y <= cy + ry:
        t = (y - cy) / ry
        half = rx * math.sqrt(max(0.0, 1.0 - t * t))
        _span(y, cx - half, cx + half, color)
        y += 1.0 / SS


def fill_polygon(points, color):
    ys = [p[1] for p in points]
    y = min(ys)
    n = len(points)
    while y <= max(ys):
        xs = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], color)
        y += 1.0 / SS


def thick_line(p1, p2, width, color):
    """Round-capped thick segment, stamped along its length."""
    dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    steps = max(1, int(dist / max(2.0, width * 0.32)))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        fill_circle(p1[0] + (p2[0] - p1[0]) * t,
                    p1[1] + (p2[1] - p1[1]) * t, r, color)


def polyline(points, width, color):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, color)


def arc_points(cx, cy, rx, ry, a0, a1, rot=0.0, steps=90):
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def rounded_rect_points(x0, y0, x1, y1, r, steps=10):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0.0),
                       (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi)):
        for i in range(steps + 1):
            a = a0 + (math.pi / 2) * i / steps
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def star4(cx, cy, r_out, r_in, color):
    pts = []
    for i in range(8):
        a = -math.pi / 2 + i * math.pi / 4
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    fill_polygon(pts, color)


# ------------------------------------------------------------------- glyphs
# Hand-built stroke font. Each glyph is a list of polylines in a unit box
# (x: 0..1 left to right, y: 0..1 top to bottom).
def _ellipse_glyph(rx=0.46, ry=0.5, cx=0.5, cy=0.5, n=18):
    return [[(cx + rx * math.cos(2 * math.pi * i / n),
              cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]]


GLYPHS = {
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.64), (0.76, 0.64)]],
    "E": [[(0.88, 0), (0.08, 0), (0.08, 1), (0.88, 1)],
          [(0.08, 0.5), (0.72, 0.5)]],
    "G": [[(0.92, 0.28), (0.68, 0.02), (0.32, 0.02), (0.08, 0.26),
           (0.08, 0.74), (0.32, 0.98), (0.68, 0.98), (0.94, 0.8),
           (0.94, 0.56), (0.56, 0.56)]],
    "H": [[(0.08, 0), (0.08, 1)], [(0.92, 0), (0.92, 1)],
          [(0.08, 0.5), (0.92, 0.5)]],
    "I": [[(0.12, 0), (0.88, 0)], [(0.5, 0), (0.5, 1)],
          [(0.12, 1), (0.88, 1)]],
    "K": [[(0.1, 0), (0.1, 1)], [(0.9, 0), (0.16, 0.52), (0.92, 1)]],
    "L": [[(0.1, 0), (0.1, 1), (0.9, 1)]],
    "N": [[(0.08, 1), (0.08, 0), (0.92, 1), (0.92, 0)]],
    "O": _ellipse_glyph(),
    "P": [[(0.1, 1), (0.1, 0), (0.66, 0), (0.92, 0.18), (0.92, 0.42),
           (0.66, 0.6), (0.1, 0.6)]],
    "R": [[(0.1, 1), (0.1, 0), (0.66, 0), (0.92, 0.18), (0.92, 0.42),
           (0.66, 0.6), (0.1, 0.6)], [(0.52, 0.6), (0.94, 1)]],
    "S": [[(0.88, 0.22), (0.64, 0.02), (0.34, 0.02), (0.12, 0.2),
           (0.14, 0.4), (0.36, 0.52), (0.66, 0.6), (0.88, 0.74),
           (0.86, 0.9), (0.62, 1.0), (0.32, 1.0), (0.1, 0.82)]],
    "T": [[(0.04, 0), (0.96, 0)], [(0.5, 0), (0.5, 1)]],
    "W": [[(0, 0), (0.24, 1), (0.5, 0.34), (0.76, 1), (1, 0)]],
    "Y": [[(0.04, 0), (0.5, 0.46), (0.96, 0)], [(0.5, 0.46), (0.5, 1)]],
    "0": _ellipse_glyph(rx=0.4),
    "3": [[(0.16, 0.14), (0.44, 0.0), (0.76, 0.08), (0.84, 0.3),
           (0.66, 0.48), (0.4, 0.5)],
          [(0.4, 0.5), (0.68, 0.54), (0.86, 0.72), (0.78, 0.94),
           (0.46, 1.0), (0.14, 0.88)]],
    ":": [],  # drawn as two dots by the caller
    " ": [],
}


def draw_glyph(ch, origin, right, down, gw, gh, width, color):
    if ch == ":":
        for fy in (0.28, 0.72):
            cx = origin[0] + right[0] * gw * 0.5 + down[0] * gh * fy
            cy = origin[1] + right[1] * gw * 0.5 + down[1] * gh * fy
            fill_circle(cx, cy, width * 0.62, color)
        return
    for stroke in GLYPHS[ch]:
        pts = [(origin[0] + right[0] * gx * gw + down[0] * gy * gh,
                origin[1] + right[1] * gx * gw + down[1] * gy * gh)
               for gx, gy in stroke]
        polyline(pts, width, color)


def curved_text(text, cx, cy, radius, gh, gw, spacing, width, color, top):
    """Letters standing on a circular arc, centred at top or bottom."""
    step = spacing / radius
    total = step * (len(text) - 1)
    centre = -math.pi / 2 if top else math.pi / 2
    for i, ch in enumerate(text):
        offset = -total / 2 + i * step
        theta = centre + offset if top else centre - offset
        outward = (math.cos(theta), math.sin(theta))
        tangent = (-math.sin(theta), math.cos(theta))
        if top:
            right, down = tangent, (-outward[0], -outward[1])
        else:
            right = (-tangent[0], -tangent[1])
            down = outward
        # origin = top-left corner of the glyph box on the arc
        edge = radius + gh / 2 if top else radius - gh / 2
        px = cx + outward[0] * edge
        py = cy + outward[1] * edge
        origin = (px - right[0] * gw / 2, py - right[1] * gw / 2)
        draw_glyph(ch, origin, right, down, gw, gh, width, color)


def straight_text(text, cx, cy, gh, gw, spacing, width, color):
    total = spacing * (len(text) - 1) + gw
    x = cx - total / 2
    for ch in text:
        draw_glyph(ch, (x, cy - gh / 2), (1, 0), (0, 1), gw, gh, width, color)
        x += spacing


# -------------------------------------------------------------------- scene
def draw():
    cx = cy = SIZE / 2

    # teal field, then the patch: thick cream ring, orange pinstripe, navy core
    fill_rect(0, 0, SIZE - 1, SIZE - 1, TEAL)
    fill_circle(cx, cy, 482, CREAM)
    fill_circle(cx, cy, 436, ORANGE)
    fill_circle(cx, cy, 428, NAVY)

    # orbit cable (behind the operator), tilted ellipse
    rot = math.radians(-16)
    orbit = arc_points(cx, cy + 6, 308, 118, 0, 2 * math.pi, rot, steps=160)
    polyline(orbit + [orbit[0]], 11, CREAM)

    # shoulders / chest unit
    fill_polygon([(318, 752), (382, 642), (642, 642), (706, 752)], TEAL)
    polyline([(344, 720), (680, 720)], 13, ORANGE)

    # chunky head shell (cream keyline, teal shell), slightly 3/4 view
    fill_polygon(rounded_rect_points(330, 322, 694, 668, 118), CREAM)
    fill_polygon(rounded_rect_points(344, 336, 680, 654, 106), TEAL)
    # muzzle block jutting right, lower face
    fill_polygon(rounded_rect_points(560, 520, 716, 640, 46), CREAM)
    fill_polygon(rounded_rect_points(572, 532, 704, 628, 38), TEAL)
    for gy in (562, 586, 610):                      # speaker grille slits
        polyline([(606, gy), (678, gy)], 10, NAVY)

    # navy face plate
    fill_polygon(rounded_rect_points(398, 386, 646, 606, 74), NAVY)

    # the one big crescent-moon eye, awake and glowing cream
    fill_circle(512, 492, 74, CREAM)
    fill_circle(556, 462, 64, NAVY)
    fill_circle(464, 492, 11, ORANGE)               # ember pupil dot
    star4(612, 442, 20, 7, CREAM)                   # small spark in the plate

    # headset: orange band over the shell, big ear cup, mic boom to the grille
    band = arc_points(512, 514, 190, 190, math.pi * 1.02, math.pi * 1.98,
                      steps=80)
    polyline(band, 30, ORANGE)
    fill_circle(330, 508, 64, ORANGE)               # ear cup
    fill_circle(330, 508, 40, CREAM)
    fill_circle(330, 508, 19, NAVY)
    mic = []
    for i in range(41):                             # quadratic bezier boom
        t = i / 40
        mic.append(((1 - t) ** 2 * 352 + 2 * (1 - t) * t * 452 + t * t * 546,
                    (1 - t) ** 2 * 566 + 2 * (1 - t) * t * 652 + t * t * 602))
    polyline(mic, 13, ORANGE)
    fill_circle(mic[-1][0], mic[-1][1], 17, CREAM)  # mic tip at the grille

    # front sweep of the orbit cable, crossing the chest
    front = arc_points(cx, cy + 6, 308, 118, math.radians(18),
                       math.radians(162), rot, steps=80)
    polyline(front, 11, CREAM)

    # exactly three star knots on the cable
    for deg in (196, 332, 84):
        a = math.radians(deg)
        x, y = 308 * math.cos(a), 118 * math.sin(a)
        sx = cx + x * math.cos(rot) - y * math.sin(rot)
        sy = cy + 6 + x * math.sin(rot) + y * math.cos(rot)
        star4(sx, sy, 34, 13, ORANGE)
        fill_circle(sx, sy, 8, CREAM)

    # shift clock plate on the chest
    fill_polygon(rounded_rect_points(442, 664, 582, 724, 18), NAVY)
    straight_text("03:00", cx, 694, 40, 26, 34, 7.5, CREAM)

    # curved lettering, big enough to read at thumbnail size
    curved_text("NIGHT OPERATOR", cx, cy, 362, 62, 42, 52, 13, CREAM, top=True)
    curved_text("ALWAYS AWAKE", cx, cy, 362, 62, 42, 52, 13, CREAM, top=False)
    # two orange rivets separating the arcs at the sides
    fill_circle(cx - 362, cy, 13, ORANGE)
    fill_circle(cx + 362, cy, 13, ORANGE)


# ------------------------------------------------------------------ PNG out
def downsample():
    rows = []
    src = bytes(buf)
    stride = W * 3
    for oy in range(SIZE):
        row = bytearray(SIZE * 3)
        base = (oy * SS) * stride
        for ox in range(SIZE):
            i = base + ox * SS * 3
            j = i + stride
            o = ox * 3
            row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
            row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def output_dir():
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        os.makedirs(env, exist_ok=True)
        return env
    try:
        os.makedirs("/output", exist_ok=True)
        probe = os.path.join("/output", ".write-probe")
        with open(probe, "wb") as fh:
            fh.write(b"ok")
        os.remove(probe)
        return "/output"
    except OSError:
        os.makedirs("output", exist_ok=True)
        return "output"


def main():
    draw()
    path = os.path.join(output_dir(), "always-awake.png")
    with open(path, "wb") as fh:
        fh.write(png_bytes(downsample()))
    print(path)


if __name__ == "__main__":
    main()
