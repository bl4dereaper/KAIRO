#!/usr/bin/env python3
"""Kairo Puck -- LED board generator (KPL-01).

Round 1-layer aluminium (MCPCB) board carrying 32 lensed 3535 high-power
LEDs: 16 bands x 2 emitters, each band a left/right mirrored series pair.

Run with KiCad's bundled Python (needs the `pcbnew` module), or just run
./build.sh, which also runs KiCad's DRC (the only authority on whether the
board is clean) and plots the fab files.

Geometry (mm, board centre = origin, y up; the KiCad file is y down):
  * 6 x 6 grid of 22 mm cells minus the 4 corners = 32 LED cells.
  * A band = LED A at (-x, y) and LED B at (+x, y), wired in series.
  * Current flows left to right, so nothing has to cross on the one copper
    layer:  J1 (left edge) -> LED A -> link under the row -> LED B -> J2
    (right edge).  Every LED has its anode on the left.
  * The bottom half is the top half mirrored in y.
  * Every track is placed by explicit geometry (no autorouter).
"""
import math
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "KairoPuckLed.kicad_pcb")
FPLIB = os.path.expanduser("~/Library/Application Support/kicad/kicad-footprints")

# ---------------------------------------------------------------- design
R_BOARD = 78.0            # board radius -> dia 156 mm (leaves controller rim exposed for power/NTC)
HOLDER = 21.57            # LEDiL ROSE holder, square
PIN_DX = 7.5              # holder location pins: +-7.5 mm from LED centre
PIN_DRILL = 2.2           # for the dia 2.0 pins
TRACK_W = 0.5
RULE_CLR = 0.3            # DRC copper clearance written into the board
LANE = 1.1                # pitch of parallel tracks between LED rows
TRUNK = 0.9               # pitch of the parallel tracks beside the connector
MOUNT = [(-53, 53), (53, 53), (-53, -53), (53, -53), (0, 74), (0, -74)]
CX, CY = 100.0, 100.0     # board centre in KiCad page coordinates

# LED land pattern: 3 stripes, two variants (electrode land |x| range, thermal
# land width).  SST: Luminus SST-10, thermal pad 1.0 wide, electrodes 0.85-1.35.
# XP: Cree XP-E2 (thermal 1.3, electrodes 1.15-1.65) and Nichia NCSx219B
# (thermal 1.3, electrodes 1.05-1.55).  An XP part on the SST lands would leave
# only 0.2 mm between its thermal pad and both electrode lands.
PATTERN = {"SST": (0.85, 1.70, 1.0), "XP": (1.05, 1.70, 1.3)}
LAND_L = 3.3                  # land length (y)

# band -> (emitter, land pattern).  See ../../README.md for the choices.
EMITTER = {365: ("SST-10-UV", "SST"), 385: ("SST-10-UV", "SST"), 395: ("SST-10-UV", "SST"),
           420: ("SST-10-UV", "SST"), 450: ("SST-10-B", "SST"), 470: ("SST-10-SB", "SST"),
           500: ("NCSE219B-V1", "XP"), 530: ("SST-10-G", "SST"),
           560: ("WL-3P3535EP120YG-560", "XP"), 590: ("XPEBAM amber", "XP"),
           615: ("XPEBRO red-orange", "XP"), 630: ("SST-10-R", "SST"), 660: ("SST-10-DR", "SST"),
           730: ("SST-10-FR", "SST"), 850: ("SST-10-IR", "SST"), 940: ("SST-10-IR", "SST")}


def land(band):
    """(electrode x0, x1, track end x, thermal width) for a band."""
    x0, x1, th = PATTERN[EMITTER[band][1]]
    return x0, x1, (x0 + x1) / 2, th


# Cable slots: two beside each connector, 8 wires each, so the leads drop
# through the board to the controller instead of going round the edge.
SLOT_X, SLOT_Y0, SLOT_Y1, SLOT_W = 72.9, 19.7, 29.7, 3.0
CAP = (3.0, 2.2, 5.2)         # thermal spreader: half width, y start, y end
EXIT = 4.5                    # a track leaves a land sideways this far out

# Connectors: JST B16B-PH-SM4-TB, pins along y at -15..+15 step 2.
J_X = 73.85                   # |x| of the footprint origin
PAD_X = J_X - 0.5             # |x| of the signal land centres

# (row y, column |x|) -> band, top half then bottom half
BANDS = {(55, 11): 365, (55, 33): 385, (33, 11): 395, (33, 33): 420,
         (33, 55): 450, (11, 11): 470, (11, 33): 500, (11, 55): 530,
         (-11, 11): 560, (-11, 33): 590, (-11, 55): 615, (-33, 11): 630,
         (-33, 33): 660, (-33, 55): 730, (-55, 11): 850, (-55, 33): 940}
# connector pin height |y| -> (row |y|, column |x|)
PIN_Y = {1: (11, 55), 3: (11, 33), 5: (11, 11), 7: (33, 55),
         9: (33, 33), 11: (33, 11), 13: (55, 33), 15: (55, 11)}


# ---------------------------------------------------------------- routes
def feed(row, col, xc):
    """Anode feed of the top-half LED A at (-col, row): J1 land -> anode land.

    Tracks beside the connector are ordered so that none cross: the higher
    the pin, the further left its vertical run and the higher its lane.
    """
    py = next(k for k, v in PIN_Y.items() if v == (row, col))
    start, land = (-PAD_X, py), (-col - xc, row)
    xd = -col - EXIT                       # where the track drops to the land
    if (row, col) == (11, 55):             # under the row, then hook up
        return [start, (xd, py), (xd, row), land]
    if (row, col) == (33, 55):
        xt = -64.5 - 2 * TRUNK
        return [start, (xt, py), (xt, row - 6.0), (xd, row - 6.0), (xd, row), land]
    if row == 11:                          # over the row, drop onto the land
        k = (py - 3) // 2
        xt, lane = -64.5 - k * TRUNK, row + 6.4 + k * LANE
        return [start, (xt, py), (xt, lane), (xd, lane), (xd, row), land]
    # rows 33 and 55: run up beside the connector, step 2.7 mm inboard to
    # stay on the board, then into a lane above row 33
    k = (py - 9) // 2
    xa, ys = -67.2 - k * TRUNK, 28.2 + 0.4 * k
    xb, lane = xa + 2.7, 39.4 + k * LANE
    head = [start, (xa, py), (xa, ys), (xb, ys + 2.7), (xb, lane)]
    if row == 33 or col == 33:             # row 33 drops in, row 55 climbs in
        return head + [(xd, lane), (xd, row), land]
    top = row + 6.4                        # row 55, inner LED: over the top
    return head + [(-44.5, lane), (-44.5, top), (xd, top), (xd, row), land]


def link(row, col, xc):
    """Series link of a top-half band: LED A cathode -> LED B anode, run in a
    lane under the row (the wider the pair, the lower its lane)."""
    lane = row - 6.4 - LANE * {11: 0, 33: 1, 55: 2}[col]
    xe = col - EXIT
    return [(-col + xc, row), (-xe, row), (-xe, lane), (xe, lane), (xe, row), (col - xc, row)]


def mirror_x(p):
    return [(-x, y) for x, y in p]


def mirror_y(p):
    return [(x, -y) for x, y in p]


def all_tracks():
    t = {}
    for (row, col), band in BANDS.items():
        up = abs(row)
        xc = land(band)[2]
        a, m = feed(up, col, xc), link(up, col, xc)
        k = mirror_x(a)                    # cathode return = mirrored feed
        if row < 0:
            a, m, k = mirror_y(a), mirror_y(m), mirror_y(k)
        t["A%d" % band], t["M%d" % band], t["K%d" % band] = a, m, k
    return t


def pin_net(side, y):
    """Net on the J1 ('A') / J2 ('K') land at board height y."""
    row, col = PIN_Y[int(round(abs(y)))]
    return "%s%d" % (side, BANDS[(row if y > 0 else -row, col)])


def leds():
    out = []
    for (row, col), band in sorted(BANDS.items(), key=lambda kv: kv[1]):
        out.append(dict(x=-col, y=row, band=band, an="A%d" % band, ka="M%d" % band))
        out.append(dict(x=col, y=row, band=band, an="M%d" % band, ka="K%d" % band))
    for n, d in enumerate(out):
        d["ref"] = "D%d" % (n + 1)
    return out


def thermal_rects(x, y, th):
    hw, c0, c1 = CAP
    return [(x - th / 2, y - c0 - 0.1, x + th / 2, y + c0 + 0.1),
            (x - hw, y + c0, x + hw, y + c1),
            (x - hw, y - c1, x + hw, y - c0)]


# ---------------------------------------------------------------- KiCad
def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(CX + x), mm(CY - y))


def lset(*layers):
    s = pcbnew.LSET()
    for layer in layers:
        s.AddLayer(layer)
    return s


def write_project():
    """Design rules live in the .kicad_pro, not the board file: without this
    KiCad's DRC silently falls back to its 0.2 mm defaults."""
    import json
    pro = {
        "board": {"design_settings": {"rules": {
            "min_clearance": RULE_CLR,
            "min_copper_edge_clearance": 0.5,
            "min_hole_clearance": 0.3,
            "min_hole_to_hole": 0.5,
            "min_track_width": 0.3,
            "min_through_hole_diameter": 0.65,
        }}},
        "net_settings": {"classes": [{
            "name": "Default", "clearance": RULE_CLR, "track_width": TRACK_W,
            "via_diameter": 0.8, "via_drill": 0.4,
            "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
            "bus_width": 12, "wire_width": 6, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
        }], "meta": {"version": 3}},
        "meta": {"filename": "KairoPuckLed.kicad_pro", "version": 1},
    }
    with open(OUT.replace(".kicad_pcb", ".kicad_pro"), "w") as f:
        json.dump(pro, f, indent=2)


def main():
    tracks = all_tracks()
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(1)
    ds = b.GetDesignSettings()
    ds.m_MinClearance = mm(RULE_CLR)
    ds.m_TrackMinWidth = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.5)
    ds.m_HoleClearance = mm(0.3)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(mm(RULE_CLR))
    nc.SetTrackWidth(mm(TRACK_W))
    kn = {}
    for name in sorted(tracks, key=lambda n: (int(n[1:]), "AMK".index(n[0]))):
        kn[name] = pcbnew.NETINFO_ITEM(b, name)
        b.Add(kn[name])

    def shape(kind, layer, w=0.1):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(kind)
        s.SetLayer(layer)
        s.SetWidth(mm(w))
        b.Add(s)
        return s

    e = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts)
    e.SetCenter(P(0, 0))
    e.SetEnd(P(R_BOARD, 0))

    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(b)
        t.SetText(s)
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetPosition(P(x, y))
        b.Add(t)

    def smd(fp, name, x0, y0, x1, y1, layers, net=None):
        p = pcbnew.PAD(fp)
        p.SetNumber(name)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(pcbnew.VECTOR2I(mm(x1 - x0), mm(y1 - y0)))
        p.SetLayerSet(layers)
        p.SetPosition(P((x0 + x1) / 2, (y0 + y1) / 2))
        if net:
            p.SetNet(kn[net])
        fp.Add(p)

    full = lset(pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste)
    cu = lset(pcbnew.F_Cu)
    for d in leds():
        x, y = d["x"], d["y"]
        fp = pcbnew.FOOTPRINT(b)
        fp.SetReference(d["ref"])
        fp.SetValue("%d nm %s" % (d["band"], EMITTER[d["band"]][0]))
        ex0, ex1, _, th = land(d["band"])
        fp.SetPosition(P(x, y))
        fp.SetAttributes(pcbnew.FP_SMD)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        b.Add(fp)
        h = LAND_L / 2
        smd(fp, "A", x - ex1, y - h, x - ex0, y + h, full, d["an"])
        smd(fp, "K", x + ex0, y - h, x + ex1, y + h, full, d["ka"])
        smd(fp, "T", x - th / 2, y - h, x + th / 2, y + h, full)
        for r in thermal_rects(x, y, th):
            smd(fp, "T", *r, cu)
        for sx in (-PIN_DX, PIN_DX):
            p = pcbnew.PAD(fp)
            p.SetNumber("")
            p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.VECTOR2I(mm(PIN_DRILL), mm(PIN_DRILL)))
            p.SetDrillSize(pcbnew.VECTOR2I(mm(PIN_DRILL), mm(PIN_DRILL)))
            p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
            p.SetPosition(P(x + sx, y))
            fp.Add(p)
        o = shape(pcbnew.SHAPE_T_RECT, pcbnew.F_Fab)
        o.SetStart(P(x - HOLDER / 2, y + HOLDER / 2))
        o.SetEnd(P(x + HOLDER / 2, y - HOLDER / 2))
        s = 1 if y > 0 else -1             # labels on the side away from the links
        text(str(d["band"]), x, y + s * 8.3, 1.1)
        text("+", x - 3.0, y + s * 1.6, 1.0)

    for ref, side, sx, rot in (("J1", "A", -1, 90), ("J2", "K", 1, 270)):
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "Connector_JST.pretty"),
                                  "JST_PH_B16B-PH-SM4-TB_1x16-1MP_P2.00mm_Vertical")
        fp.SetReference(ref)
        fp.SetValue("B16B-PH-SM4-TB")
        fp.SetPosition(P(sx * J_X, 0))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        b.Add(fp)
        for p in fp.Pads():
            if p.GetNumber().isdigit():
                px = pcbnew.ToMM(p.GetPosition().x) - CX
                py = CY - pcbnew.ToMM(p.GetPosition().y)
                assert abs(px - sx * PAD_X) < 0.01, (ref, p.GetNumber(), px)
                p.SetNet(kn[pin_net(side, py)])
        text(ref, sx * 68.8, 33.0, 1.2)
        for sy in (1, -1):                 # cable slot: stadium on Edge.Cuts
            r = SLOT_W / 2
            xa, xb = sx * SLOT_X - r, sx * SLOT_X + r
            ya, yb = sy * (SLOT_Y0 + r), sy * (SLOT_Y1 - r)
            for x in (xa, xb):
                ln = shape(pcbnew.SHAPE_T_SEGMENT, pcbnew.Edge_Cuts)
                ln.SetStart(P(x, ya))
                ln.SetEnd(P(x, yb))
            for yc, tip in ((ya, sy * SLOT_Y0), (yb, sy * SLOT_Y1)):
                arc = shape(pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts)
                arc.SetArcGeometry(P(xa, yc), P(sx * SLOT_X, tip), P(xb, yc))

    for n, (mx, my) in enumerate(MOUNT):
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
        fp.SetReference("H%d" % (n + 1))
        fp.SetPosition(P(mx, my))
        fp.Reference().SetVisible(False)
        b.Add(fp)

    seg = 0
    for name, pts in tracks.items():
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(P(*a))
            t.SetEnd(P(*c))
            t.SetWidth(mm(TRACK_W))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(kn[name])
            b.Add(t)
            seg += 1

    text("KAIRO PUCK LED KPL-01", -21, 70.5, 1.2)
    text("J1 ANODES  J2 CATHODES", 22, 70.5, 1.1)
    pcbnew.SaveBoard(OUT, b)
    write_project()
    longest = max(sum(math.hypot(q[0] - r[0], q[1] - r[1]) for q, r in zip(p, p[1:]))
                  for p in tracks.values())
    print("wrote %s | nets %d | track segments %d | longest track %.0f mm"
          % (os.path.basename(OUT), len(tracks), seg, longest))


if __name__ == "__main__":
    main()
