#!/usr/bin/env python3
"""Kairo LED module tile — fab-file generator (replaces the star shape).

One tile = one channel: a single LED (one wavelength), its thermal copper
backside, and a 3-pin header. 16 tiles per panel (one per wavelength band).

Emits (RS-274X 2.3 mm + Excellon):
  * G45 top copper       (F.Cu)
  * G45 top silkscreen   (F.SilS)
  * G45 board outline    (Edge.Cu)
  * Excellon drill
  * an SVG preview

Design (mm, tile centered at origin, +X = header side):
  - Board: 20 x 20 mm square, 1 layer aluminum (MCPCB), 1.0 mm, 1 oz
  - LED: 5 mm body centered at (0,0); cathode lands on copper at (-2.5,0),
    anode lead to the anode pad
  - Hub copper = the whole tile = net MINUS (reaches the aluminum backside
    through the via array), with clearance cuts:
        * circle r2.15 around the anode pad (isolation)
        * channel x 5.65..10.0, |y| <= 0.5  (V+ corridor to the header)
        * circle r1.3 around the DIM pin    (DIM is isolated)
  - Anode pad: r1.75 at (3.5, 0) (net V+)
  - 3-pin header (2.54 pitch) on the +X edge, x=8.5:
        V+  (8.5, 0)     — sits in the copper-free channel
        DIM (8.5, +2.54) — isolated by its clearance circle
        MINUS (8.5,-2.54)— sits directly on the copper (direct solder joint)
    pads R0.9, holes 0.9 mm (24-28 AWG jumpers to the LDD-350L)
  - V+ trace 0.4 mm: (5.25,0) -> (7.6,0), entirely inside the channel
  - Thermal vias (MINUS copper -> aluminum backside), pad 0.6 / drill 0.3:
        4 @ (±3.5, ±3.5)   +   6 @ r2.2, angles 30/90/150/210/270/330
  - 2 mounting holes 2.0 mm at (±8, ±8) (plain, no annulus; = MINUS net
    through the aluminum)
"""
import math
import os

OUT = os.path.dirname(os.path.abspath(__file__))
GERB = os.path.join(OUT, "gerbers")
os.makedirs(GERB, exist_ok=True)

# ----------------------------------------------------------------------------
# geometry
# ----------------------------------------------------------------------------
HALF = 10.0                      # tile half-size (20 x 20 mm)
DEG = math.pi / 180.0

ANODE_PAD = (3.5, 0.0, 1.75)     # LED anode pad (V+)
PAD_CLR_R = 2.15                 # clearance circle around anode pad
CHAN_X1, CHAN_Y = 10.0, 0.5      # V+ clearance corridor (to board edge)
CHAN_X0 = ANODE_PAD[0] + math.sqrt(PAD_CLR_R ** 2 - CHAN_Y ** 2)  # channel/circle junction x
HDR_X = 8.5
HDR = {"V+": (8.5, 0.0), "DIM": (8.5, 2.54), "MINUS": (8.5, -2.54)}
HDR_PAD_R, HDR_HOLE = 0.9, 0.9
DIM_CLR_R = 1.3                  # clearance circle around DIM pin
TRACE_W = 0.4
VPLUS_TRACE = [(ANODE_PAD[0] + ANODE_PAD[2], 0.0), (HDR_X - HDR_PAD_R, 0.0)]
VIAS = [(3.5, 3.5), (-3.5, 3.5), (-3.5, -3.5), (3.5, -3.5)] + \
       [(2.2 * math.cos(a * DEG), 2.2 * math.sin(a * DEG))
        for a in (90, 150, 210, 270)]
VIA_PAD_R, VIA_DRILL = 0.3, 0.3
MOUNT_HOLES = [(8, 8), (-8, 8), (-8, -8), (8, -8)]
MOUNT_HOLE_D = 2.0

def rect_pts(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

def circle_pts(c, r, step=1.0):
    return [(c[0] + r * math.cos(a * DEG), c[1] + r * math.sin(a * DEG))
            for a in [a * step for a in range(int(360 / step) + 1)]]

def arc_c(cx, cy, r, a0, a1, step=1.0):
    n = max(1, int(round(abs(a1 - a0) / step)))
    return [(cx + r * math.cos((a0 + (a1 - a0) * i / n) * DEG),
             cy + r * math.sin((a0 + (a1 - a0) * i / n) * DEG))
            for i in range(n + 1)]

def pad_channel_outline():
    """Copper-free clearance: circle around anode pad UNION channel to the
    board edge, as one simple contour (channel's far end + long arc around
    the circle's left side)."""
    cx, cy = ANODE_PAD[0], ANODE_PAD[1]
    r, yc = PAD_CLR_R, CHAN_Y
    th = math.degrees(math.asin(yc / r))
    pts = [(CHAN_X0, yc)]
    pts.append((CHAN_X1, yc))
    pts.append((CHAN_X1, -yc))
    pts.append((CHAN_X0, -yc))
    pts += arc_c(cx, cy, r, -th, -360 - th)[1:]
    return pts

# ----------------------------------------------------------------------------
# gerber emission (RS-274X, 2.3 mm, polyline arcs)
# ----------------------------------------------------------------------------
def gbr_coord(x, y):
    def c(v):
        s = f"{round(v, 3):08.3f}"
        return s.replace("-", "0").replace(".", "")
    return f"X{c(x)}Y{c(y)}"

class Gbr:
    def __init__(self, name, layer_comment, layer_fn=None):
        self.lines = [
            f"G04 KAIRO LED TILE — {name}*",
            f"G04 {layer_comment}*",
            "%FSLAX0002Y0003*%",
            "%MILLI*%",
            "G01*",
        ]
        if layer_fn:
            self.lines.append(layer_fn)
    def ap(self, d, kind, *args):
        self.lines.append(f"%ADD{d}{kind},{','.join(str(a) for a in args)}*%")
    def move(self, x, y):
        self.lines.append(f"D02*{gbr_coord(x, y)}*")
    def line(self, x, y):
        self.lines.append(f"D01*{gbr_coord(x, y)}*")
    def flash(self, x, y, d):
        self.lines.append(f"D03*{gbr_coord(x, y)}*")
    def region(self, *contours):
        self.lines.append("D02*G36*")
        for c in contours:
            x, y = c[0]
            self.lines.append(f"D02*{gbr_coord(x, y)}*")
            for x, y in c[1:]:
                self.lines.append(f"D01*{gbr_coord(x, y)}*")
            self.lines.append(f"D01*{gbr_coord(c[0][0], c[0][1])}*")
        self.lines.append("G37*")
    def text(self, x, y, s):
        self.lines.append(f"D02*{gbr_coord(x, y)}*")
        self.lines.append(f"{s}*")
        self.lines.append("D01*")
    def save(self, path):
        open(path, "w").write("\n".join(self.lines) + "\n")

# ---- top copper -------------------------------------------------------------
cu = Gbr("top copper (G45)",
         "Layer: F.Cu, nets: MINUS (bulk) / V+ / DIM, 1oz on aluminum",
         "%LCOPPER*%")
cu.ap(10, "R", TRACE_W, TRACE_W)
cu.ap(11, "C", VIA_PAD_R * 2)
cu.ap(12, "C", HDR_PAD_R * 2)
cu.ap(13, "C", ANODE_PAD[2] * 2)
cu.region(
    rect_pts(-HALF, -HALF, HALF, HALF),
    pad_channel_outline(),
    circle_pts(HDR["DIM"], DIM_CLR_R),
)
cu.flash(*ANODE_PAD[:2], 13)
for name, (x, y) in HDR.items():
    cu.flash(x, y, 12)
for vx, vy in VIAS:
    cu.flash(vx, vy, 11)
for pts in (VPLUS_TRACE,):
    x, y = pts[0]
    cu.move(x, y)
    for x, y in pts[1:]:
        cu.line(x, y)
cu.save(os.path.join(GERB, "kairo_led_tile_top_copper.gbr"))

# ---- top silkscreen ---------------------------------------------------------
sil = Gbr("top silkscreen (G45)", "Layer: F.SilS", "%LTOPSILK*%")
sil.ap(10, "R", 0.15, 0.15)
sil.ap(11, "C", 0.5)
def ink_circle(c, r):
    pts = circle_pts(c, r)
    x, y = pts[0]
    sil.move(x, y)
    for x, y in pts[1:]:
        sil.line(x, y)
    sil.line(pts[0][0], pts[0][1])
ink_circle((0, 0), 2.7)                       # LED body outline (Ø5.4)
sil.flash(-2.5, 0.0, 11)                      # cathode lead mark
sil.flash(3.5, 0.0, 11)                       # anode lead mark
sil.text(5.6, 2.62, "DIM")
sil.text(5.9, 0.45, "V+")
sil.text(5.6, -3.4, "-")
sil.text(3.5, 3.4, "+")
sil.text(-4.0, 7.6, "KSL-01")
sil.text(-4.0, -7.6, "KAIRO 350mA")
sil.text(-3.6, -8.8, "ALU BACK = - NET")
for x, y in MOUNT_HOLES:
    ink_circle((x, y), 1.25)
sil.save(os.path.join(GERB, "kairo_led_tile_top_silkscreen.gbr"))

# ---- board outline ----------------------------------------------------------
edge = Gbr("board outline (G45)", "Layer: Edge.Cu", "%LBOARD*%")
edge.ap(10, "R", 0.1, 0.1)
pts = rect_pts(-HALF, -HALF, HALF, HALF)
x, y = pts[0]
edge.move(x, y)
for x, y in pts[1:]:
    edge.line(x, y)
edge.line(pts[0][0], pts[0][1])
edge.save(os.path.join(GERB, "kairo_led_tile_board_outline.gbr"))

# ----------------------------------------------------------------------------
# drill (Excellon)
# ----------------------------------------------------------------------------
drill = ["M48", "; KAIRO LED TILE — drill file", "FMAT,2", "METRIC,TZ",
         f"T1C{VIA_DRILL:.3f}", f"T2C{HDR_HOLE:.3f}", f"T3C{MOUNT_HOLE_D:.3f}", "%"]
drill.append("T1")
for x, y in VIAS:
    drill.append(f"X{x:08.3f}Y{y:08.3f}")
drill.append("T2")
for name, (x, y) in HDR.items():
    drill.append(f"X{x:08.3f}Y{y:08.3f}")
drill.append("T3")
for x, y in MOUNT_HOLES:
    drill.append(f"X{x:08.3f}Y{y:08.3f}")
drill.append("M30")
open(os.path.join(GERB, "kairo_led_tile_drill.drl"), "w").write("\n".join(drill) + "\n")

# ----------------------------------------------------------------------------
# verification
# ----------------------------------------------------------------------------
errors = []

def in_rect(p, half=HALF):
    return -half <= p[0] <= half and -half <= p[1] <= half

def seg_point_dist(a, b, p):
    ax, ay = a; bx, py0 = b, b[1]; px, py = p
    dx, dy = bx - ax, py0 - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    qx, qy = ax + t * dx, ay + t * dy
    return math.hypot(px - qx, py - qy)

def in_clearance(p):
    """True if p is inside any copper-free clearance (pad zone, channel, DIM)."""
    ax, ay, pr = ANODE_PAD
    if math.hypot(p[0] - ax, p[1] - ay) < pr:
        return True                                  # anode pad itself
    if math.hypot(p[0] - ax, p[1] - ay) < PAD_CLR_R:
        return True
    if p[0] >= CHAN_X0 and p[0] <= CHAN_X1 and abs(p[1]) <= CHAN_Y:
        return True
    if math.hypot(p[0] - HDR['DIM'][0], p[1] - HDR['DIM'][1]) < DIM_CLR_R:
        return True
    return False

# all pads/vias inside the board
for label, p in [("anode pad", ANODE_PAD[:2])] + \
                [(f"hdr {n}", v) for n, v in HDR.items()] + \
                [(f"via {i}", v) for i, v in enumerate(VIAS)] + \
                [("mount", m) for m in MOUNT_HOLES]:
    if not in_rect(p):
        errors.append(f"{label} {p} outside board")

# V+ copper (anode pad + trace) must never enter the MINUS copper
def on_vplus_copper(p):
    if math.hypot(p[0] - ANODE_PAD[0], p[1] - ANODE_PAD[1]) <= ANODE_PAD[2]:
        return True
    (x0, y0), (x1, y1) = VPLUS_TRACE
    if x0 <= p[0] <= x1 and abs(p[1]) <= TRACE_W / 2:
        return True
    return False

def on_minus_copper(p):
    if not in_rect(p):
        return False
    return not in_clearance(p)

# sample the V+ net for accidental MINUS contact
worst = 99.0
for i in range(400):
    t = i / 399
    p = (VPLUS_TRACE[0][0] + (VPLUS_TRACE[1][0] - VPLUS_TRACE[0][0]) * t,
         (VPLUS_TRACE[0][1] - (VPLUS_TRACE[1][1] - VPLUS_TRACE[0][1]) * 0) * 1)
    for dy in (-TRACE_W / 2, 0, TRACE_W / 2):
        q = (p[0], p[1] + dy)
        if on_minus_copper(q):
            errors.append(f"V+ trace enters MINUS copper at {q}")
# anode pad ring sample
for k in range(72):
    a = k * 5 * DEG
    q = (ANODE_PAD[0] + (ANODE_PAD[2] + 0.01) * math.cos(a),
         ANODE_PAD[1] + (ANODE_PAD[2] + 0.01) * math.sin(a))
    if on_minus_copper(q):
        errors.append(f"anode pad edge touches MINUS copper at {q}")

# clearance margins
pairs = [
    ("anode pad vs clearance", PAD_CLR_R - ANODE_PAD[2], 0.4),
    ("V+ trace vs channel wall", CHAN_Y - TRACE_W / 2, 0.3),
    ("DIM clr vs V+ pad", math.hypot(0, 2.54) - DIM_CLR_R - HDR_PAD_R, 0.2),
    ("DIM clr vs channel", 2.54 - DIM_CLR_R - CHAN_Y, 0.2),
    ("hdr pad vs board edge", HALF - HDR_X - HDR_PAD_R, 0.5),
    ("via vs anode clearance", min(math.hypot(vx - 3.5, vy) for vx, vy in VIAS) - PAD_CLR_R, 0.3),
    ("via vs board edge", HALF - 3.5 - VIA_PAD_R, 1.0),
    ("mount hole vs board edge", HALF - 8 - MOUNT_HOLE_D / 2, 0.8),
]
for label, d, req in pairs:
    if d + 1e-9 < req:
        errors.append(f"clearance {label}: {d:.2f} < {req}")
    print(f"  {label:28} {d:6.2f} mm (req {req})")

print("checks:", "PASS" if not errors else "FAIL")
for e in errors:
    print("  -", e)

# ----------------------------------------------------------------------------
# SVG preview
# ----------------------------------------------------------------------------
S = 16.0   # px per mm
W, H = 300, 300
OX, OY = 150, 138
def sx(x): return OX + x * S
def sy(y): return OY - y * S

svg = []
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
           f'width="{W}" height="{H}" style="background:#101014">')
# board
svg.append(f'<rect x="{sx(-HALF):.1f}" y="{sy(HALF):.1f}" width="{20*S:.1f}" '
           f'height="{20*S:.1f}" fill="#3a3f47" stroke="#e8e8ec" stroke-width="1"/>')
# copper = rect minus clearances (evenodd)
d = (f"M{sx(-HALF):.1f},{sy(-HALF):.1f} L{sx(HALF):.1f},{sy(-HALF):.1f} "
     f"L{sx(HALF):.1f},{sy(HALF):.1f} L{sx(-HALF):.1f},{sy(HALF):.1f} Z")
def subpath(pts):
    return ("M" + " L".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts) + " Z")
d += " " + subpath(pad_channel_outline())
d += " " + subpath(circle_pts(HDR["DIM"], DIM_CLR_R))
svg.append(f'<path d="{d}" fill="#c2701e" fill-rule="evenodd"/>')
# anode pad
svg.append(f'<circle cx="{sx(3.5):.1f}" cy="{sy(0):.1f}" r="{1.75*S:.1f}" '
           f'fill="#e0a24a" stroke="#7c3f00" stroke-width="1"/>')
# V+ trace
svg.append(f'<line x1="{sx(VPLUS_TRACE[0][0]):.1f}" y1="{sy(0):.1f}" '
           f'x2="{sx(VPLUS_TRACE[1][0]):.1f}" y2="{sy(0):.1f}" '
           f'stroke="#e0a24a" stroke-width="{TRACE_W*S:.1f}"/>')
# vias
for x, y in VIAS:
    svg.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{VIA_PAD_R*S:.1f}" '
               f'fill="none" stroke="#101014" stroke-width="1"/>')
# header pads
for name, (x, y) in HDR.items():
    svg.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{HDR_PAD_R*S:.1f}" '
               f'fill="none" stroke="#101014" stroke-width="1.4"/>')
# mounting holes
for x, y in MOUNT_HOLES:
    svg.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{MOUNT_HOLE_D/2*S:.1f}" '
               f'fill="#101014" stroke="#e8e8ec" stroke-width="0.6"/>')
# silkscreen
svg.append(f'<circle cx="{sx(0):.1f}" cy="{sy(0):.1f}" r="{2.7*S:.1f}" fill="none" '
           f'stroke="#fff" stroke-width="0.8" stroke-dasharray="3 2"/>')
def stext(x, y, s, size=10, anchor="middle"):
    svg.append(f'<text x="{sx(x):.1f}" y="{sy(y)+size*0.045:.1f}" font-family="monospace" '
               f'font-size="{size}" fill="#fff" text-anchor="{anchor}">{s}</text>')
stext(3.5, 3.9, "+", 11)
stext(6.0, 3.0, "DIM", 7)
stext(6.1, 0.3, "V+", 8)
stext(6.0, -3.2, "−", 11)
stext(-4.0, 7.9, "KSL-01", 8)
stext(-4.0, -7.9, "KAIRO 350mA", 8)
stext(-3.6, -9.0, "ALU BACK = - NET", 6.5)
svg.append(f'<text x="{W/2}" y="{H-8}" font-family="monospace" font-size="10" '
           f'fill="#9aa" text-anchor="middle">KAIRO LED TILE — 1L aluminum 1.0 mm, '
           f'20×20 mm, 1 oz top copper (top view) — 16 per panel</text>')
svg.append("</svg>")
open(os.path.join(OUT, "led_tile_board.svg"), "w").write("\n".join(svg))

print("files in", GERB)
for f in sorted(os.listdir(GERB)):
    print("  ", f)
print("svg:", os.path.join(OUT, "led_tile_board.svg"))
