#!/usr/bin/env python3
"""Always Awake - retro-futuristic night-operator mission patch.

Pure standard library. A small procedural rasterizer draws the emblem at
twice final size, box-downsamples it, and writes a 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (falling back to /output/entry.png).
The drawing is fully deterministic: same bytes on every run.
"""

import binascii
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor

# Flat screen-print palette (five colours).
DEEP = (7, 20, 38)       # background navy
NAVY = (16, 41, 78)      # patch field
CREAM = (244, 232, 200)  # ring, robot shell, moon eye, lettering
ORANGE = (255, 122, 41)  # headset cups, orbit stars, lower lettering
TEAL = (46, 196, 182)    # headset band, orbit cable, uniform


class Canvas:
    """RGB raster addressed in final-image coordinates, stored at SS x."""

    def __init__(self, size=SIZE, ss=SS):
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.buf = bytearray(self.w * self.h * 3)

    def fill(self, color):
        self.buf[:] = bytes(color) * (self.w * self.h)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def circle(self, cx, cy, r, color):
        s = self.ss
        cx, cy, r = cx * s, cy * s, r * s
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y + 0.5 - cy
            if abs(dy) >= r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self._span(y, cx - dx, cx + dx, color)

    def ring(self, cx, cy, r, width, color):
        s = self.ss
        cx, cy, r, width = cx * s, cy * s, r * s, width * s
        inner = max(0.0, r - width)
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y + 0.5 - cy
            if abs(dy) >= r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            if abs(dy) < inner:
                idx = math.sqrt(inner * inner - dy * dy)
                self._span(y, cx - dx, cx - idx, color)
                self._span(y, cx + idx, cx + dx, color)
            else:
                self._span(y, cx - dx, cx + dx, color)

    def crescent(self, cx, cy, r, ox, oy, orad, color):
        """Disc with an offset disc bitten out of it: a moon."""
        s = self.ss
        cx, cy, r = cx * s, cy * s, r * s
        ox, oy, orad = ox * s, oy * s, orad * s
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y + 0.5 - cy
            if abs(dy) >= r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            ody = y + 0.5 - oy
            if abs(ody) < orad:
                odx = math.sqrt(orad * orad - ody * ody)
                self._span(y, cx - dx, ox - odx, color)
                self._span(y, ox + odx, cx + dx, color)
            else:
                self._span(y, cx - dx, cx + dx, color)

    def rounded_rect(self, x0, y0, x1, y1, rad, color):
        s = self.ss
        x0, y0, x1, y1, rad = x0 * s, y0 * s, x1 * s, y1 * s, rad * s
        for y in range(int(y0), int(y1) + 1):
            yy = y + 0.5
            if yy < y0 + rad:
                dy = yy - (y0 + rad)
            elif yy > y1 - rad:
                dy = yy - (y1 - rad)
            else:
                dy = 0.0
            inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy)) if dy else 0.0
            self._span(y, x0 + inset, x1 - inset, color)

    def polygon(self, points, color):
        s = self.ss
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yy = y + 0.5
            hits = []
            for i in range(len(pts)):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % len(pts)]
                if (y_a <= yy < y_b) or (y_b <= yy < y_a):
                    hits.append(x_a + (yy - y_a) * (x_b - x_a) / (y_b - y_a))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(y, hits[i], hits[i + 1], color)

    def capsule(self, p, q, width, color):
        """Thick segment with round caps."""
        s = self.ss
        px, py = p[0] * s, p[1] * s
        qx, qy = q[0] * s, q[1] * s
        r = width * s / 2.0
        vx, vy = qx - px, qy - py
        length2 = vx * vx + vy * vy or 1.0
        x_lo = int(min(px, qx) - r - 1)
        x_hi = int(max(px, qx) + r + 1)
        y_lo = int(min(py, qy) - r - 1)
        y_hi = int(max(py, qy) + r + 1)
        for y in range(max(0, y_lo), min(self.h - 1, y_hi) + 1):
            yy = y + 0.5
            run_start = None
            for x in range(max(0, x_lo), min(self.w - 1, x_hi) + 1):
                xx = x + 0.5
                t = ((xx - px) * vx + (yy - py) * vy) / length2
                t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                dx = xx - (px + t * vx)
                dy = yy - (py + t * vy)
                inside = dx * dx + dy * dy <= r * r
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self._span(y, run_start, x - 1, color)
                    run_start = None
            if run_start is not None:
                self._span(y, run_start, min(self.w - 1, x_hi), color)

    def polyline(self, points, width, color, close=False):
        pts = list(points) + ([points[0]] if close else [])
        for a, b in zip(pts, pts[1:]):
            self.capsule(a, b, width, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) / 3.0))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polyline(pts, width, color)

    def ellipse_arc(self, cx, cy, rx, ry, rot, a0, a1, width, color):
        steps = max(16, int(abs(a1 - a0) / 3.0))
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.polyline(pts, width, color)
        return pts

    def star(self, cx, cy, r, color, rot=-90.0):
        pts = []
        for i in range(10):
            a = math.radians(rot + i * 36.0)
            rad = r if i % 2 == 0 else r * 0.46
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color)

    def downsample(self):
        """Box-average SS x SS blocks; returns (width, height, rgb bytes)."""
        s = self.ss
        w, h = self.w // s, self.h // s
        out = bytearray(w * h * 3)
        src = self.buf
        stride = self.w * 3
        for y in range(h):
            for x in range(w):
                acc0 = acc1 = acc2 = 0
                base = (y * s) * stride + x * s * 3
                for dy in range(s):
                    row = base + dy * stride
                    for dx in range(s):
                        i = row + dx * 3
                        acc0 += src[i]
                        acc1 += src[i + 1]
                        acc2 += src[i + 2]
                o = (y * w + x) * 3
                n = s * s
                out[o] = (acc0 + n // 2) // n
                out[o + 1] = (acc1 + n // 2) // n
                out[o + 2] = (acc2 + n // 2) // n
        return w, h, bytes(out)


# Hand-drawn vector letterforms: strokes in a 0.70 x 1.00 box, y down.
GLYPHS = {
    "A": [[(0, 1), (0.35, 0), (0.7, 1)], [(0.16, 0.66), (0.54, 0.66)]],
    "E": [[(0.62, 0), (0, 0), (0, 1), (0.62, 1)], [(0, 0.5), (0.52, 0.5)]],
    "G": [[(0.68, 0.28), (0.52, 0.06), (0.28, 0), (0.08, 0.16), (0, 0.45),
           (0.06, 0.8), (0.26, 1), (0.54, 1), (0.7, 0.84), (0.7, 0.56),
           (0.42, 0.56)]],
    "H": [[(0, 0), (0, 1)], [(0.7, 0), (0.7, 1)], [(0, 0.5), (0.7, 0.5)]],
    "I": [[(0.35, 0), (0.35, 1)], [(0.08, 0), (0.62, 0)],
          [(0.08, 1), (0.62, 1)]],
    "K": [[(0, 0), (0, 1)], [(0.66, 0), (0.02, 0.52)], [(0.2, 0.4), (0.7, 1)]],
    "L": [[(0, 0), (0, 1), (0.62, 1)]],
    "N": [[(0, 1), (0, 0), (0.7, 1), (0.7, 0)]],
    "O": [[(0.2, 0), (0.5, 0), (0.7, 0.22), (0.7, 0.78), (0.5, 1),
           (0.2, 1), (0, 0.78), (0, 0.22)]],
    "P": [[(0, 1), (0, 0), (0.48, 0), (0.7, 0.2), (0.7, 0.42),
           (0.48, 0.6), (0, 0.6)]],
    "R": [[(0, 1), (0, 0), (0.48, 0), (0.7, 0.2), (0.7, 0.42),
           (0.48, 0.6), (0, 0.6)], [(0.34, 0.6), (0.7, 1)]],
    "S": [[(0.64, 0.16), (0.46, 0.02), (0.2, 0.04), (0.04, 0.22),
           (0.1, 0.42), (0.34, 0.52), (0.58, 0.6), (0.66, 0.8),
           (0.5, 0.98), (0.22, 1), (0.04, 0.86)]],
    "T": [[(0, 0), (0.7, 0)], [(0.35, 0), (0.35, 1)]],
    "W": [[(0, 0), (0.16, 1), (0.35, 0.34), (0.54, 1), (0.7, 0)]],
    "Y": [[(0, 0), (0.35, 0.46), (0.7, 0)], [(0.35, 0.46), (0.35, 1)]],
    " ": [],
}


def curved_text(cv, text, cx, cy, radius, height, step_deg, color, top=True):
    """Set lettering along a circular arc, patch style.

    Top text reads left-to-right over the crown with letter tops pointing
    outward; bottom text reads left-to-right under the base with letter
    tops pointing toward the centre.
    """
    width = height * 0.56
    stroke = height * 0.155
    n = len(text)
    for i, ch in enumerate(text):
        offset = (i - (n - 1) / 2.0) * step_deg
        a = math.radians(-90.0 + offset) if top else math.radians(90.0 - offset)
        px = cx + radius * math.cos(a)
        py = cy + radius * math.sin(a)
        tangent = (-math.sin(a), math.cos(a))
        outward = (math.cos(a), math.sin(a))
        if top:
            right, up = tangent, outward
        else:
            right = (-tangent[0], -tangent[1])
            up = (-outward[0], -outward[1])
        for stroke_pts in GLYPHS[ch]:
            pts = []
            for gx, gy in stroke_pts:
                lx = (gx - 0.35) * (width / 0.70)
                ly = (gy - 0.5) * height
                pts.append((px + right[0] * lx - up[0] * ly,
                            py + right[1] * lx - up[1] * ly))
            cv.polyline(pts, stroke, color, close=(ch == "O"))


def draw():
    cv = Canvas()
    cv.fill(DEEP)

    # The patch itself: thick cream ring on a navy field.
    cv.circle(512, 512, 496, CREAM)
    cv.circle(512, 512, 458, NAVY)

    # A few quiet field stars.
    for x, y, r in [(262, 330, 6), (300, 700, 5),
                    (742, 712, 6), (512, 238, 5)]:
        cv.circle(x, y, r, CREAM)

    # Headset cable becomes an orbit ring, passing behind the operator.
    cv.ellipse_arc(512, 538, 342, 184, -18, 0, 360, 12, TEAL)

    # Uniform shoulders and collar.
    cv.polygon([(362, 798), (662, 798), (602, 660), (422, 660)], TEAL)
    cv.polygon([(458, 666), (566, 666), (512, 742)], ORANGE)
    cv.rounded_rect(472, 636, 552, 700, 18, NAVY)  # neck

    # Headset band over the crown.
    cv.arc(512, 518, 202, 182, 358, 38, TEAL)

    # Chunky robot head and its dark face screen.
    cv.rounded_rect(340, 356, 684, 682, 96, CREAM)
    cv.rounded_rect(390, 408, 634, 630, 72, NAVY)

    # The one glowing eye: a crescent moon.
    cv.crescent(494, 502, 66, 530, 478, 58, CREAM)
    cv.circle(586, 452, 10, TEAL)  # small status light

    # Speaker grille mouth.
    for x in (468, 500, 532):
        cv.capsule((x, 582), (x, 606), 13, TEAL)

    # Headset ear cups.
    cv.rounded_rect(296, 452, 376, 608, 36, ORANGE)
    cv.rounded_rect(648, 452, 728, 608, 36, ORANGE)
    cv.circle(336, 530, 24, NAVY)
    cv.circle(688, 530, 24, NAVY)
    cv.circle(336, 530, 10, CREAM)
    cv.circle(688, 530, 10, CREAM)

    # Microphone boom curving from the right cup to the grille.
    cv.polyline([(688, 598), (686, 634), (668, 660), (634, 676),
                 (596, 676), (568, 662)], 15, TEAL)
    cv.circle(550, 656, 27, ORANGE)
    cv.circle(550, 656, 11, NAVY)
    cv.circle(542, 648, 5, CREAM)

    # Front pass of the orbit cable, in front of the uniform.
    cv.ellipse_arc(512, 538, 342, 184, -18, 18, 168, 12, TEAL)

    # Exactly three orange star knots on the orbit.
    for ang in (195, 345, 75):
        a = math.radians(ang)
        ex, ey = 342 * math.cos(a), 184 * math.sin(a)
        cr, sr = math.cos(math.radians(-18)), math.sin(math.radians(-18))
        x = 512 + ex * cr - ey * sr
        y = 538 + ex * sr + ey * cr
        cv.star(x, y, 38, CREAM)
        cv.star(x, y, 30, ORANGE)

    # Curved patch lettering, sized to survive a 200px thumbnail.
    curved_text(cv, "NIGHT OPERATOR", 512, 512, 402, 82, 8.5, CREAM, top=True)
    curved_text(cv, "ALWAYS AWAKE", 512, 512, 402, 82, 9.5, ORANGE, top=False)
    # Separator studs between the two lines of lettering.
    cv.circle(104, 512, 13, ORANGE)
    cv.circle(920, 512, 13, ORANGE)

    return cv


def write_png(path, width, height, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    width, height, rgb = draw().downsample()
    path = os.path.join(out_dir, "entry.png")
    write_png(path, width, height, rgb)
    print(path)


if __name__ == "__main__":
    main()
