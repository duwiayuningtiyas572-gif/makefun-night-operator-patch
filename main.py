#!/usr/bin/env python3
"""Always Awake - a retro-futuristic mission patch for a night-shift AI operator.

Procedural, deterministic, standard-library only. Draws a chunky robot head
wearing a headset inside a navy circular patch: one cream crescent-moon eye,
a teal cable orbit carrying exactly three orange stars, and wide-tracked
curved lettering ("NIGHT OPERATOR" / "ALWAYS AWAKE") that stays readable at
sleeve-patch thumbnail size. Five flat colours, no gradients.

Writes entry.png (exactly 1024x1024) into $MAKEFUN_OUTPUT_DIR, falling back
to /output. Supersampled 2x internally, then box-downsampled.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
S = SIZE * SS

# Five flat screen-print colours.
BG = (7, 14, 34)        # deep space behind the patch
NAVY = (16, 38, 84)     # patch field
CREAM = (245, 232, 200) # ring, shell, moon eye, top lettering
ORANGE = (255, 122, 26) # ear cups, stars, bottom lettering
TEAL = (0, 178, 178)    # headset band, cable orbit, collar

canvas = bytearray(bytes(BG) * (S * S))


def _span(y, x0, x1, colour):
    """Fill one supersampled scanline span, clipped to the canvas."""
    if y < 0 or y >= S:
        return
    x0 = max(0, x0)
    x1 = min(S - 1, x1)
    if x1 < x0:
        return
    start = (y * S + x0) * 3
    canvas[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)


def fill_circle(cx, cy, r, colour):
    cx, cy, r = cx * SS, cy * SS, r * SS
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _span(y, int(cx - dx), int(cx + dx), colour)


def ring(cx, cy, r, width, colour):
    """Filled annulus centred on radius r."""
    cx, cy, r, width = cx * SS, cy * SS, r * SS, width * SS
    outer, inner = r + width / 2, max(0.0, r - width / 2)
    for y in range(int(cy - outer), int(cy + outer) + 1):
        dy = y - cy
        if abs(dy) > outer:
            continue
        dxo = math.sqrt(outer * outer - dy * dy)
        if abs(dy) < inner:
            dxi = math.sqrt(inner * inner - dy * dy)
            _span(y, int(cx - dxo), int(cx - dxi), colour)
            _span(y, int(cx + dxi), int(cx + dxo), colour)
        else:
            _span(y, int(cx - dxo), int(cx + dxo), colour)


def capsule(x0, y0, x1, y1, width, colour):
    """Thick line segment with round caps."""
    x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
    half = width * SS / 2
    vx, vy = x1 - x0, y1 - y0
    length2 = vx * vx + vy * vy or 1.0
    for y in range(int(min(y0, y1) - half), int(max(y0, y1) + half) + 1):
        for x in range(int(min(x0, x1) - half), int(max(x0, x1) + half) + 1):
            t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
            px, py = x0 + t * vx, y0 + t * vy
            if (x - px) ** 2 + (y - py) ** 2 <= half * half:
                _span(y, x, x, colour)


def polyline(points, width, colour):
    for a, b in zip(points, points[1:]):
        capsule(a[0], a[1], b[0], b[1], width, colour)


def polygon(points, colour):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if (ay <= y < by) or (by <= y < ay):
                nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, int(nodes[i]), int(nodes[i + 1]), colour)


def rounded_rect(x0, y0, x1, y1, radius, colour):
    x0, y0, x1, y1, radius = x0 * SS, y0 * SS, x1 * SS, y1 * SS, radius * SS
    for y in range(int(y0), int(y1) + 1):
        if y < y0 + radius:
            dy = y - (y0 + radius)
        elif y > y1 - radius:
            dy = y - (y1 - radius)
        else:
            dy = 0.0
        inset = radius - math.sqrt(max(0.0, radius * radius - dy * dy))
        _span(y, int(x0 + inset), int(x1 - inset), colour)


def arc_band(cx, cy, r, width, start_deg, end_deg, colour):
    """Thick circular arc; angles in degrees, 0 = east, growing clockwise."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    half = width * SS / 2
    outer = r + half
    start, end = math.radians(start_deg), math.radians(end_deg)
    for y in range(int(cy - outer), int(cy + outer) + 1):
        for x in range(int(cx - outer), int(cx + outer) + 1):
            dx, dy = x - cx, y - cy
            if abs(math.hypot(dx, dy) - r) > half:
                continue
            ang = math.atan2(dy, dx)
            while ang < start:
                ang += 2 * math.pi
            if ang <= end:
                _span(y, x, x, colour)


def ellipse_ring(cx, cy, rx, ry, tilt_deg, width, colour,
                 start_deg=0.0, end_deg=360.0):
    """Tilted elliptical ring (the headset cable orbit), optionally partial."""
    tilt = math.radians(tilt_deg)
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)
    reach = rx + width
    start, end = math.radians(start_deg), math.radians(end_deg)
    for yy in range(int((cy - reach) * SS), int((cy + reach) * SS) + 1):
        for xx in range(int((cx - reach) * SS), int((cx + reach) * SS) + 1):
            dx, dy = xx / SS - cx, yy / SS - cy
            # Rotate into the ellipse frame.
            ex = dx * cos_t + dy * sin_t
            ey = -dx * sin_t + dy * cos_t
            norm = math.hypot(ex / rx, ey / ry)
            # Approximate distance to the ellipse curve.
            if abs(norm - 1.0) * min(rx, ry) > width / 2:
                continue
            ang = math.atan2(ey / ry, ex / rx)
            while ang < start:
                ang += 2 * math.pi
            if ang <= end:
                _span(yy, xx, xx, colour)


def ellipse_point(cx, cy, rx, ry, tilt_deg, param_deg):
    tilt = math.radians(tilt_deg)
    p = math.radians(param_deg)
    ex, ey = rx * math.cos(p), ry * math.sin(p)
    return (cx + ex * math.cos(tilt) - ey * math.sin(tilt),
            cy + ex * math.sin(tilt) + ey * math.cos(tilt))


def star(cx, cy, r, colour):
    """Four-point sparkle star."""
    pts = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    polygon(pts, colour)


# --- Procedural stroke lettering -------------------------------------------
# Each glyph: strokes in a unit box, x in [0, 0.6], y in [0, 1] (y up).
def _oval(cx, cy, rx, ry, a0=0.0, a1=360.0, steps=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
            for i in range(steps + 1)]


GLYPHS = {
    "A": [[(0, 0), (0.3, 1), (0.6, 0)], [(0.12, 0.34), (0.48, 0.34)]],
    "E": [[(0.55, 1), (0, 1), (0, 0), (0.55, 0)], [(0, 0.5), (0.44, 0.5)]],
    "G": [_oval(0.3, 0.5, 0.3, 0.5, 55, 395), [(0.34, 0.42), (0.6, 0.42), (0.6, 0.12)]],
    "H": [[(0, 0), (0, 1)], [(0.6, 0), (0.6, 1)], [(0, 0.5), (0.6, 0.5)]],
    "I": [[(0.3, 0), (0.3, 1)], [(0.05, 1), (0.55, 1)], [(0.05, 0), (0.55, 0)]],
    "K": [[(0, 0), (0, 1)], [(0.56, 1), (0.02, 0.44), (0.58, 0)]],
    "L": [[(0, 1), (0, 0), (0.55, 0)]],
    "N": [[(0, 0), (0, 1), (0.6, 0), (0.6, 1)]],
    "O": [_oval(0.3, 0.5, 0.3, 0.5)],
    "P": [[(0, 0), (0, 1), (0.4, 1), (0.58, 0.87), (0.58, 0.64),
           (0.4, 0.52), (0, 0.52)]],
    "R": [[(0, 0), (0, 1), (0.4, 1), (0.58, 0.87), (0.58, 0.64),
           (0.4, 0.52), (0, 0.52)], [(0.34, 0.52), (0.6, 0)]],
    "S": [[(0.55, 0.86), (0.42, 1), (0.16, 0.96), (0.02, 0.79), (0.08, 0.61),
           (0.3, 0.5), (0.52, 0.4), (0.59, 0.22), (0.46, 0.04),
           (0.16, 0), (0.02, 0.13)]],
    "T": [[(0, 1), (0.6, 1)], [(0.3, 1), (0.3, 0)]],
    "W": [[(0, 1), (0.15, 0), (0.3, 0.64), (0.45, 0), (0.6, 1)]],
    "Y": [[(0, 1), (0.3, 0.54), (0.6, 1)], [(0.3, 0.54), (0.3, 0)]],
    " ": [],
}


def curved_text(text, radius, letter_h, spacing, stroke, colour, top=True):
    """Wide-tracked lettering bent around the patch centre (512, 512)."""
    step = spacing / radius  # radians between letter centres
    total = step * (len(text) - 1)
    for i, ch in enumerate(text):
        if top:
            theta = -math.pi / 2 - total / 2 + i * step
            tangent = (-math.sin(theta), math.cos(theta))
            up = (math.cos(theta), math.sin(theta))
        else:
            theta = math.pi / 2 + total / 2 - i * step
            tangent = (math.sin(theta), -math.cos(theta))
            up = (-math.cos(theta), -math.sin(theta))
        cx = 512 + radius * math.cos(theta)
        cy = 512 + radius * math.sin(theta)
        scale_x = letter_h * 0.62
        for stroke_pts in GLYPHS[ch]:
            pts = []
            for gx, gy in stroke_pts:
                lx = (gx - 0.3) * scale_x / 0.6
                ly = (gy - 0.5) * letter_h
                pts.append((cx + tangent[0] * lx + up[0] * ly,
                            cy + tangent[1] * lx + up[1] * ly))
            polyline(pts, stroke, colour)


def draw():
    # Patch body: thick cream ring, navy field, stitched inner edge.
    fill_circle(512, 512, 494, CREAM)
    fill_circle(512, 512, 464, NAVY)
    for i in range(72):  # dashed stitching just inside the ring
        if i % 2 == 0:
            arc_band(512, 512, 446, 5, i * 5, i * 5 + 2.6, TEAL)
    ring(512, 512, 340, 7, CREAM)  # boundary of the emblem field

    # Curved lettering in the band between the rings.
    curved_text("NIGHT OPERATOR", 398, 62, 60, 10, CREAM, top=True)
    curved_text("ALWAYS AWAKE", 398, 64, 68, 10, ORANGE, top=False)
    for sx in (114, 910):  # small orange separator diamonds, left and right
        polygon([(sx, 496), (sx + 15, 512), (sx, 528), (sx - 15, 512)], ORANGE)

    # A few quiet background dots inside the emblem field.
    for dx, dy, dr in ((300, 330, 6), (724, 318, 7), (268, 560, 5),
                       (756, 600, 6), (380, 760, 6), (660, 764, 5)):
        fill_circle(dx, dy, dr, CREAM)

    # Headset cable orbit behind the robot, tilted like a planet ring.
    orbit = dict(cx=512, cy=528, rx=306, ry=116, tilt_deg=-16)
    ellipse_ring(width=13, colour=TEAL, **orbit)

    # Collar first, so the head overlaps its top edge.
    polygon([(446, 640), (578, 640), (626, 724), (398, 724)], TEAL)
    polygon([(428, 688), (596, 688), (612, 724), (412, 724)], ORANGE)
    star(512, 678, 20, CREAM)

    # Chunky robot head: cream shell, navy face panel.
    rounded_rect(372, 340, 652, 650, 72, CREAM)
    rounded_rect(404, 394, 620, 620, 50, NAVY)

    # Headset band over the shell, orange ear cups on both sides.
    arc_band(512, 508, 180, 27, 180, 360, TEAL)
    for ex in (362, 662):
        fill_circle(ex, 518, 55, ORANGE)
        fill_circle(ex, 518, 28, TEAL)
        fill_circle(ex, 518, 11, CREAM)

    # One big crescent-moon eye, awake while everyone else sleeps.
    fill_circle(472, 498, 60, CREAM)
    fill_circle(504, 482, 52, NAVY)
    fill_circle(582, 498, 15, ORANGE)  # small status light, not a second eye

    # Speaker-grille mouth.
    for mx in (466, 512, 558):
        capsule(mx, 562, mx, 598, 15, TEAL)

    # Microphone boom from the right ear cup to the mouth.
    capsule(656, 552, 596, 626, 16, TEAL)
    fill_circle(584, 634, 25, ORANGE)
    fill_circle(584, 634, 10, CREAM)

    # Front sweep of the cable orbit passes in front of the collar.
    ellipse_ring(width=13, colour=TEAL, start_deg=15, end_deg=165, **orbit)

    # Exactly three orange stars riding the orbit.
    for param in (-148, -24, 128):
        sx, sy = ellipse_point(param_deg=param, **orbit)
        star(sx, sy, 36, ORANGE)
        fill_circle(sx, sy, 9, CREAM)


def downsample():
    """Box-downsample the 2x canvas to 1024x1024 RGB rows."""
    rows = []
    src = canvas
    stride = S * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bottom = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + 6 * x
            j = bottom + 6 * x
            o = 3 * x
            row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) // 4
            row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) // 4
            row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) // 4
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
