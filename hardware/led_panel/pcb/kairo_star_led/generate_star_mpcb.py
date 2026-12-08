#!/usr/bin/env python3
"""Kairo star LED MCPCB — fab-file generator.

Emits, for one channel module (16 needed per panel, 32 total):
  * G45 top copper      (F.Cu)  — hub thermal pad + LED anode pad + 3-pin header + traces + vias
  * G45 top silkscreen  (F.SilS)
  * G45 board outline   (Edge.Cu)
  * Excellon drill      (via holes, header holes, mounting holes)
  * an SVG preview

Design (all dimensions in mm, arm 0 points +X):
  - 8-arm star, hub R15, tip R45, arm half-angles 18 deg (hub) / 12 deg (tip)
  - Hub copper disc R11.5 (net MINUS) with a clearance "pill" cut around the
    LED anode pad and a channel to the arm so the V+ trace reaches the pad
    without crossing the MINUS copper.
  - LED: 5 mm 3 W class, cathode lands on hub copper, anode pad at (9, 0) R1.75
  - 3-pin header (2.54 pitch) across the arm at x=38: MINUS (38,-2.54),
    V+ (38,0), DIM (38,+2.54); pads R0.9, holes 0.9 mm (24-28 AWG jumpers)
  - Thermal vias (MINUS -> aluminum backside): 8 @ R4, 12 @ R7.5, pad 0.6 / drill 0.3
  - 2 mounting holes 2.2 mm at r13, 135 deg / 315 deg (plain, no annulus)

The aluminum backside is electrically MINUS (reached through the vias). The
board MUST be insulated from the panel base plate (~1 mm PTFE gasket) — the
backside sits at the LDD -Vout potential, not panel ground.
"""
import math
import os

OUT = os.path.dirname(os.path.abspath(__file__))
GERB = os.path.join(OUT, "gerbers")
os.makedirs(GERB, exist_ok=True)

# ----------------------------------------------------------------------------
# geometry
# ----------------------------------------------------------------------------
HUB_R, TIP_R = 15.0, 45.0
HUB_HALF, TIP_HALF = 18.0, 12.0
N_ARMS = 8
DEG = math.pi / 180.0

HUB_CU_R = 11.5                    # hub copper disc (MINUS)
ANODE_PAD = (9.0, 0.0, 1.75)       # LED anode pad (V+), center + radius
PILL_C = (9.0, 0.0)
PILL_R = 2.15                      # clearance around anode pad
CHAN_X0, CHAN_X1, CHAN_Y = 10.5, 12.3, 0.5   # clearance channel to the arm
TRACE_W = 0.4
HDR_X = 38.0
HDR = {"MINUS": (38.0, -2.54), "V+": (38.0, 0.0), "DIM": (38.0, 2.54)}
HDR_PAD_R, HDR_HOLE = 0.9, 0.9
VIA_RINGS = [(4.0, 8, 0.0), (7.5, 12, 15.0)]  # (radius, count, start angle)
VIA_PAD_R, VIA_DRILL = 0.3, 0.3
MOUNT_HOLES = [(13 * math.cos(315 * DEG), 13 * math.sin(315 * DEG)),
               (13 * math.cos(135 * DEG), 13 * math.sin(135 * DEG))]
MOUNT_HOLE_D = 2.2

# trace endpoints
VPLUS_TRACE = [(38.0, 0.0), (ANODE_PAD[0] + ANODE_PAD[2], 0.0)]   # (38,0) -> (10.75,0)
MINUS_TRACE = [(38.0, -2.54), (16.5, -2.54), (11.0, -3.4)]        # -> hub copper edge (r=11.5)

def arc_pts(a0, a1, r, step=1.0):
    pts = []
    n = max(1, int(round(abs(a1 - a0) / step)))
    for i in range(n + 1):
        a = (a0 + (a1 - a0) * i / n) * DEG
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts

def star_outline():
    pts = []
    for i in range(N_ARMS):
        A = i * 360.0 / N_ARMS
        seg = arc_pts(A - 360.0 / N_ARMS + HUB_HALF, A - HUB_HALF, HUB_R)
        if pts:
            seg = seg[1:]
        pts += seg
        pts.append((TIP_R * math.cos((A - TIP_HALF) * DEG),
                    TIP_R * math.sin((A - TIP_HALF) * DEG)))
        pts += arc_pts(A - TIP_HALF, A + TIP_HALF, TIP_R)[1:]
        pts.append((HUB_R * math.cos((A + HUB_HALF) * DEG),
                    HUB_R * math.sin((A + HUB_HALF) * DEG)))
    return pts

def pill_outline():
    """Union of the clearance circle (around anode pad) and the channel rect,
    as one simple (non-self-intersecting) contour: the channel's long side
    plus the LONG way around the circle (through its left side)."""
    cx, cy = PILL_C
    yc = CHAN_Y
    dx = math.sqrt(PILL_R ** 2 - yc ** 2)          # circle/line intersection x-offset
    th = math.degrees(math.asin(yc / PILL_R))      # intersection angle
    pts = [(cx + dx, yc)]
    pts.append((CHAN_X1, yc))
    pts.append((CHAN_X1, -yc))
    pts.append((cx + dx, -yc))
    # long way around: from -th down through -90, -180, -270 to -(360+th)
    pts += arc_pts(-th, -360 - th, PILL_R)[1:]
    return pts

def circle_pts(c, r, step=1.0):
    return arc_pts(0, 360, r, step=step) if c == (0, 0) else \
        [(c[0] + r * math.cos(a * DEG), c[1] + r * math.sin(a * DEG))
         for a in [a0 + (360.0 / 360) * i for i in range(361)]]

# ----------------------------------------------------------------------------
# gerber emission (RS-274X, 2.3 mm, polyline arcs)
# ----------------------------------------------------------------------------
def gbr_coord(x, y):
    def c(v):
        v = round(v, 3)
        s = f"{v:08.3f}"
        return s.replace("-", "0").replace(".", "")
    return f"X{c(x)}Y{c(y)}"

class Gbr:
    def __init__(self, name, layer_comment):
        self.lines = [
            f"G04 KAIRO STAR LED — {name}*",
            f"G04 {layer_comment}*",
            "%FSLAX0002Y0003*%",
            "%MOIN*%" if False else "%MILLI*%",
            "G01*",
        ]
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
cu = Gbr("top copper (G45)", "Layer: F.Cu, net: MINUS/V+/DIM, 1oz on aluminum")
cu.ap(10, "R", TRACE_W, TRACE_W)            # trace
cu.ap(11, "C", VIA_PAD_R * 2)               # via pad
cu.ap(12, "C", HDR_PAD_R * 2)               # header pad
cu.ap(13, "C", ANODE_PAD[2] * 2)            # anode pad
cu.lines.append("%LCOPPER*%")

cu.region(
    circle_pts((0, 0), HUB_CU_R),
    pill_outline())
cu.flash(*ANODE_PAD[:2], 13)
for name, (x, y) in HDR.items():
    cu.flash(x, y, 12)
for (r, n, a0) in VIA_RINGS:
    for k in range(n):
        a = (a0 + k * 360.0 / n) * DEG
        cu.flash(r * math.cos(a), r * math.sin(a), 11)
# traces
for pts in (VPLUS_TRACE, MINUS_TRACE):
    x, y = pts[0]
    cu.move(x, y)
    for x, y in pts[1:]:
        cu.line(x, y)
cu.save(os.path.join(GERB, "kairo_star_led_top_copper.gbr"))

# ---- top silkscreen -----------------------------------------------------------
sil = Gbr("top silkscreen (G45)", "Layer: F.SilS")
sil.ap(10, "R", 0.15, 0.15)                 # 0.15 mm ink line
sil.ap(11, "C", 0.5)                        # ink dot
sil.lines.append("%LTOPSILK*%")
def ink_circle(c, r):
    pts = circle_pts(c, r)
    x, y = pts[0]
    sil.move(x, y)
    for x, y in pts[1:]:
        sil.line(x, y)
    sil.line(pts[0][0], pts[0][1])
ink_circle((ANODE_PAD[0], 0), 2.7)                       # LED body outline (Ø5.4)
sil.flash(4.0, 0.0, 11)                                  # cathode lead mark
sil.flash(9.0, 0.0, 11)                                  # anode lead mark
# header labels
for name, (x, y) in HDR.items():
    sil.text(40.6, y - 0.5, name)
sil.text(9.0, 3.6, "+")
sil.text(0.0, -9.2, "KAIRO STAR LED 350mA")
sil.text(-2.4, -10.6, "MINUS NET = ALU BACK")
sil.text(0.0, -13.1, "PTFE GASKET TO BASE")
sil.text(0.0, -14.3, "DO NOT SOLDER TO METAL")
sil.text(0.0, 13.2, "KSL-01")
# mounting hole marks
for x, y in MOUNT_HOLES:
    ink_circle((x, y), 1.35)
sil.save(os.path.join(GERB, "kairo_star_led_top_silkscreen.gbr"))

# ---- board outline ------------------------------------------------------------
edge = Gbr("board outline (G45)", "Layer: Edge.Cu")
edge.ap(10, "R", 0.1, 0.1)
edge.lines.append("%LBOARD*%")
pts = star_outline()
x, y = pts[0]
edge.move(x, y)
for x, y in pts[1:]:
    edge.line(x, y)
edge.line(pts[0][0], pts[0][1])
edge.save(os.path.join(GERB, "kairo_star_led_board_outline.gbr"))

# ----------------------------------------------------------------------------
# drill (Excellon)
# ----------------------------------------------------------------------------
drill = ["M48", "; KAIRO STAR LED — drill file", "FMAT,2", "METRIC,TZ",
         f"T1C{VIA_DRILL:.3f}", f"T2C{HDR_HOLE:.3f}", f"T3C{MOUNT_HOLE_D:.3f}", "%"]
drill.append("T1")
for (r, n, a0) in VIA_RINGS:
    for k in range(n):
        a = (a0 + k * 360.0 / n) * DEG
        drill.append(f"X{r * math.cos(a):08.3f}Y{r * math.sin(a):08.3f}")
drill.append("T2")
for name, (x, y) in HDR.items():
    drill.append(f"X{x:08.3f}Y{y:08.3f}")
drill.append("T3")
for x, y in MOUNT_HOLES:
    drill.append(f"X{x:08.3f}Y{y:08.3f}")
drill.append("M30")
open(os.path.join(GERB, "kairo_star_led_drill.drl"), "w").write("\n".join(drill) + "\n")

# ----------------------------------------------------------------------------
# verification
# ----------------------------------------------------------------------------
def in_polygon(p, poly):
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xt = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < xt:
                inside = not inside
    return inside

def seg_point_dist(a, b, p):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    qx, qy = ax + t * dx, ay + t * dy
    return math.hypot(px - qx, py - qy)

def seg_intersect(a, b, c, d):
    """True if segment ab properly crosses segment cd (ignoring shared endpoints)."""
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1 = cross(c, d, a); d2 = cross(c, d, b)
    d3 = cross(a, b, c); d4 = cross(a, b, d)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and \
       ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True
    return False

def check_simple(label, poly):
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        for j in range(i + 1, n):
            if j - i <= 1 or (i == 0 and j == n - 1):
                continue
            c, d = poly[j], poly[(j + 1) % n]
            if seg_intersect(a, b, c, d):
                errors.append(f"{label}: self-intersection at edges {i},{j}")
                return

outline = star_outline()
errors = []
check_simple("board outline", outline)
check_simple("hub copper disc", circle_pts((0, 0), HUB_CU_R))
check_simple("pill clearance", pill_outline())
for label, p in [("anode pad", (9, 0))] + [
    (f"hdr {n}", v) for n, v in HDR.items()] + \
    [(f"via {r}/{k}",
      (r * math.cos((a0 + k * 360 / n) * DEG),
       r * math.sin((a0 + k * 360 / n) * DEG)))
     for (r, n, a0) in VIA_RINGS for k in range(n)] + \
    [("mount", m) for m in MOUNT_HOLES]:
    if not in_polygon(p, outline):
        errors.append(f"{label} {p} outside board outline")

# clearance checks
pairs = [
    ("V+ pad vs MINUS pill circle", PILL_R - ANODE_PAD[2], 0.4),
    ("V+ trace vs MINUS hdr pad", seg_point_dist((10.75, 0), (38, 0), (38, -2.54)) - HDR_PAD_R - TRACE_W / 2, 0.3),
    ("V+ trace vs DIM hdr pad", seg_point_dist((10.75, 0), (38, 0), (38, 2.54)) - HDR_PAD_R - TRACE_W / 2, 0.3),
    ("MINUS trace vs anode pad", min(seg_point_dist((16.5, -2.54), (11.0, -3.4), (9, 0)),
                                     seg_point_dist((38, -2.54), (16.5, -2.54), (9, 0))) - ANODE_PAD[2] - TRACE_W / 2, 0.3),
    ("MINUS trace vs V+ trace", 2.54 - TRACE_W, 0.3),
    ("hdr pads pitch", 2.54 - 2 * HDR_PAD_R, 0.3),
]
for label, d, req in pairs:
    if d + 1e-9 < req:
        errors.append(f"clearance {label}: {d:.2f} < {req}")
    print(f"  {label:32} {d:6.2f} mm (req {req})")

# trace endpoints land on their pads
for label, end, center, pr in [
    ("V+ trace end on anode pad", (10.75, 0), (9, 0), ANODE_PAD[2]),
    ("MINUS trace end on hub copper", (11.0, -3.4), (0, 0), HUB_CU_R)]:
    d = abs(math.hypot(*end) - (pr if center == (0, 0) else math.hypot(end[0] - center[0], end[1] - center[1])))
    ok = d < 0.05 if center == (0, 0) else abs(math.hypot(end[0]-center[0], end[1]-center[1]) - pr) < 0.05
    if not ok:
        errors.append(f"{label} off by {d:.3f}")

print("checks:", "PASS" if not errors else "FAIL")
for e in errors:
    print("  -", e)

# ----------------------------------------------------------------------------
# SVG preview
# ----------------------------------------------------------------------------
S = 9.0  # px per mm
def sx(x): return (x + 48) * S
def sy(y): return (48 - y) * S
def path(pts, close=True):
    d = "M" + " L".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)
    return d + (" Z" if close else "")

svg = []
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(96*S)} {int(104*S)}" '
           f'width="{int(96*S)}" height="{int(104*S)}" style="background:#101014">')
svg.append(f'<path d="{path(outline)}" fill="#3a3f47" stroke="#e8e8ec" stroke-width="1.5"/>')
svg.append(f'<path d="{path(circle_pts((0,0),HUB_CU_R))} {path(pill_outline())}" '
           f'fill="#c2701e" fill-rule="evenodd"/>')
svg.append(f'<circle cx="{sx(9)}" cy="{sy(0)}" r="{1.75*S:.1f}" fill="#e0a24a" stroke="#7c3f00" stroke-width="1"/>')
for pts in (VPLUS_TRACE, MINUS_TRACE):
    svg.append(f'<path d="{path(pts, False)}" fill="none" stroke="#e0a24a" stroke-width="{TRACE_W*S:.1f}"/>')
for (r, n, a0) in VIA_RINGS:
    for k in range(n):
        a = (a0 + k * 360 / n) * DEG
        x, y = r * math.cos(a), r * math.sin(a)
        svg.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{VIA_PAD_R*S:.1f}" fill="none" stroke="#101014" stroke-width="1"/>')
for name, (x, y) in HDR.items():
    svg.append(f'<circle cx="{sx(x)}" cy="{sy(y)}" r="{HDR_PAD_R*S:.1f}" fill="none" stroke="#101014" stroke-width="1.2"/>')
for x, y in MOUNT_HOLES:
    svg.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{MOUNT_HOLE_D/2*S:.1f}" fill="#101014"/>')
def stext(x, y, s, size=11, anchor="middle"):
    svg.append(f'<text x="{sx(x):.1f}" y="{sy(y)+3:.1f}" font-family="monospace" font-size="{size}" '
               f'fill="#fff" text-anchor="{anchor}">{s}</text>')
ink_circle_pts = circle_pts((9, 0), 2.7)
svg.append(f'<path d="{path(ink_circle_pts)}" fill="none" stroke="#fff" stroke-width="0.8" stroke-dasharray="3 2"/>')
stext(40.6, -3.0, "−", 13); stext(40.6, 0.5, "V+", 11); stext(40.6, 3.0, "DIM", 9)
stext(9, 4.0, "+", 12)
stext(0, -9.6, "KAIRO STAR LED 350mA", 11)
stext(0, -11.0, "MINUS NET = ALU BACKSIDE", 8)
stext(0, -13.3, "PTFE GASKET TO BASE — INSULATE", 8)
stext(0, 13.6, "KSL-01", 9)
stext(0, 50.5, "KAIRO STAR LED MCPCB — 1 layer aluminum 1.0 mm, 1 oz top copper (top view)", 12)
stext(0, 53.5, "hub copper = − net (via array to alu) · anode pad at (9,0) · header at arm 0: − / V+ / DIM · 2× ⌀2.2 mounting", 9)
svg.append("</svg>")
open(os.path.join(OUT, "star_led_board.svg"), "w").write("\n".join(svg))

print("files in", GERB)
for f in sorted(os.listdir(GERB)):
    print("  ", f)
print("svg:", os.path.join(OUT, "star_led_board.svg"))
