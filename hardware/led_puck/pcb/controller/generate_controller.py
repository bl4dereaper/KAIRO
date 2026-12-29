#!/usr/bin/env python3
"""Kairo Puck controller board generator (KPC-01): 2-layer FR4, dia 164 mm.

Places the parts from ctl_design.py, routes them with a 2-layer grid router,
adds GND pours and writes KairoPuckCtl.kicad_pcb + .kicad_pro.  Run through
./build.sh: KiCad's DRC is the only authority on whether the board is clean.
"""
import heapq
import json
import math
import os
import sys
from array import array

import pcbnew

import ctl_design as D

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "KairoPuckCtl.kicad_pcb")
FPLIB = os.path.expanduser("~/Library/Application Support/kicad/kicad-footprints")
CX = CY = 100.0
import re

W = 0.3                    # signal track width
W_P = 0.5                  # power track width (1 A LED nets, 24 V, 5 V)
RULE_CLR = 0.2             # DRC clearance
CLR = 0.22                 # clearance the router aims for
POWER = re.compile(r"^(V24|VBUS24|5V|VUSB|LEDP_[AB]|K[AB]|SW[AB]|A\d+)$")
NOROUTE = bool(os.environ.get("KAIRO_NOROUTE"))    # placement check only
VIA_D, VIA_H = 0.8, 0.4
G = 0.2
N = int(round(2 * D.R_BOARD / G)) + 1
NN = N * N
own = array("h", [0]) * (2 * NN)     # 0 free, -1 blocked, n = keep-out of net n
padcell = {}                         # cell -> net (inside that net's pad)
nets = {}


def nid(name):
    return nets.setdefault(name, len(nets) + 1)


def ci(v):
    return int(round((v + D.R_BOARD) / G))


def claim(c, net):
    o = own[c]
    if net < 0 or o == -1:
        own[c] = -1
    elif o == 0:
        own[c] = net
    elif o != net:
        own[c] = -1


def stamp_rect(layer, x0, y0, x1, y1, net, infl):
    for j in range(max(0, ci(y0 - infl)), min(N - 1, ci(y1 + infl)) + 1):
        for i in range(max(0, ci(x0 - infl)), min(N - 1, ci(x1 + infl)) + 1):
            claim(layer * NN + j * N + i, net)


def stamp_disc(layer, cx, cy, r, net):
    r2 = r * r + 1e-9
    for j in range(max(0, ci(cy - r)), min(N - 1, ci(cy + r)) + 1):
        dy = j * G - D.R_BOARD - cy
        for i in range(max(0, ci(cx - r)), min(N - 1, ci(cx + r)) + 1):
            dx = i * G - D.R_BOARD - cx
            if dx * dx + dy * dy <= r2:
                claim(layer * NN + j * N + i, net)


def pad_cells(layer, x0, y0, x1, y1, net, width):
    """Cells a track of `net` may end on: the pad shrunk by half a track."""
    s = width / 2
    a0, a1 = (x0 + s, x1 - s) if x1 - x0 > width else ((x0 + x1) / 2,) * 2
    b0, b1 = (y0 + s, y1 - s) if y1 - y0 > width else ((y0 + y1) / 2,) * 2
    out = []
    for j in range(ci(b0), ci(b1) + 1):
        for i in range(ci(a0), ci(a1) + 1):
            c = layer * NN + j * N + i
            padcell[c] = net
            out.append(c)
    return out


def ok(c, net):
    o = own[c]
    return o == 0 or o == net or padcell.get(c) == net


MOVES = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
VIA_COST = 10.0
LAYER_COST = (1.0, 1.25)    # prefer the front; the back is mostly ground


viablock = set()     # cells too close to an existing via for another one
VIA_NEAR = [dj * N + di for dj in range(-6, 7) for di in range(-6, 7) if 0 < di * di + dj * dj <= 36]


def via_ok(c, net):
    p = c % NN
    if p in padcell_any or p in viablock:
        return False
    for layer in (0, 1):
        for d in (0, 1, -1, N, -N, N + 1, N - 1, -N + 1, -N - 1, 2, -2, 2 * N, -2 * N):
            if not ok(layer * NN + p + d, net):
                return False
    return True


NB8 = (1, -1, N, -N, N + 1, N - 1, -N + 1, -N - 1)


def ok_wide(c, net):
    """A power track needs one more cell of room than a signal track."""
    if not ok(c, net):
        return False
    if padcell.get(c) == net:
        return True
    for d in NB8:
        if not ok(c + d, net):
            return False
    return True


def route(net, src, dst, wide=False):
    ok = ok_wide if wide else globals()["ok"]
    dst = set(dst)
    gx = sum((c % NN) % N for c in dst) / len(dst)
    gy = sum((c % NN) // N for c in dst) / len(dst)
    slack = max(math.hypot((c % NN) % N - gx, (c % NN) // N - gy) for c in dst)

    def h(c):
        p = c % NN
        dx, dy = abs(p % N - gx), abs(p // N - gy)
        return 1.3 * max(0.0, dx + dy - 0.5858 * min(dx, dy) - slack)

    best, came, heap = {}, {}, []
    for c in src:
        best[c] = 0.0
        heap.append((h(c), 0.0, c))
    heapq.heapify(heap)
    while heap:
        f, g, c = heapq.heappop(heap)
        if g > best.get(c, 1e30):
            continue
        if c in dst:
            path = [c]
            while c in came:
                c = came[c]
                path.append(c)
            return path[::-1]
        layer, p = divmod(c, NN)
        i, j = p % N, p // N
        lc = LAYER_COST[layer]
        for dx, dy, w in MOVES:
            ni, nj = i + dx, j + dy
            if not (0 < ni < N - 1 and 0 < nj < N - 1):
                continue
            nc = layer * NN + nj * N + ni
            if not ok(nc, net):
                continue
            if dx and dy and not (ok(layer * NN + j * N + ni, net) and ok(layer * NN + nj * N + i, net)):
                continue
            ng = g + w * lc
            if ng < best.get(nc, 1e30) - 1e-9:
                best[nc], came[nc] = ng, c
                heapq.heappush(heap, (ng + h(nc), ng, nc))
        nc = (1 - layer) * NN + p
        ng = g + VIA_COST
        if ng < best.get(nc, 1e30) - 1e-9 and via_ok(c, net):
            best[nc], came[nc] = ng, c
            heapq.heappush(heap, (ng + h(nc), ng, nc))
    return None


def xy(c):
    p = c % NN
    return (p % N) * G - D.R_BOARD, (p // N) * G - D.R_BOARD


def to_segments(path):
    """Grid path -> (tracks [(layer, [points])], vias [points])."""
    tracks, vias, run = [], [], [path[0]]
    for a, b in zip(path, path[1:]):
        if a // NN != b // NN:
            vias.append(xy(a))
            if len(run) > 1:
                tracks.append(run)
            run = [b]
        else:
            run.append(b)
    if len(run) > 1:
        tracks.append(run)
    out = []
    for run in tracks:
        pts = [xy(run[0])]
        for a, b, c in zip(run, run[1:], run[2:]):
            if b - a != c - b:
                pts.append(xy(b))
        pts.append(xy(run[-1]))
        out.append((run[0] // NN, pts))
    return out, vias


def stamp_track(layer, pts, net, width=W):
    r = width / 2 + CLR + W / 2
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
        for k in range(n + 1):
            stamp_disc(layer, x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, r, net)


padcell_any = set()


def main():
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    T = pcbnew.ToMM
    mm = pcbnew.FromMM

    def PT(x, y):
        return pcbnew.VECTOR2I(mm(CX + x), mm(CY - y))

    for name in sorted({n for p in D.P.values() for n in p["nets"].values()}):
        nid(name)
    kn = {}
    for name in sorted(nets, key=nets.get):
        kn[name] = pcbnew.NETINFO_ITEM(b, name)
        b.Add(kn[name])

    pads = {}        # netname -> [(ref, [cells], (x, y))]
    for ref, p in D.P.items():
        lib, name = D.FP[p["fp"]]
        path = os.path.join(HERE, "Kairo.pretty") if lib == "Kairo" else os.path.join(FPLIB, lib + ".pretty")
        fp = pcbnew.FootprintLoad(path, name)
        if fp is None:
            sys.exit("missing footprint %s:%s" % (lib, name))
        fp.SetReference(ref)
        fp.SetValue(p["value"])
        fp.SetPosition(PT(p["x"], p["y"]))
        fp.SetOrientationDegrees(p["rot"])
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        if ref == "U1":      # vendor silk runs over its own pads
            for item in list(fp.GraphicalItems()):
                if item.GetLayer() == pcbnew.F_SilkS:
                    fp.Remove(item)
        b.Add(fp)
        if ref in D.BACK:    # mounted on the side facing the LED board; pin holes stay put
            before = sorted((q.GetNumber(), q.GetPosition().x, q.GetPosition().y) for q in fp.Pads())
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            after = sorted((q.GetNumber(), q.GetPosition().x, q.GetPosition().y) for q in fp.Pads())
            if before != after:
                sys.exit("%s: pins moved when flipped to the back" % ref)
        used = set()
        for pad in fp.Pads():
            num = pad.GetNumber()
            bb = pad.GetBoundingBox()
            x0, x1 = T(bb.GetLeft()) - CX, T(bb.GetRight()) - CX
            y0, y1 = CY - T(bb.GetBottom()), CY - T(bb.GetTop())
            layers = [l for l, k in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)) if pad.IsOnLayer(k)]
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or not layers:
                for layer in (0, 1):
                    stamp_rect(layer, x0, y0, x1, y1, -1, CLR + W / 2)
                continue
            net = p["nets"].get(num)
            if net:
                pad.SetNet(kn[net])
                used.add(num)
            n = nid(net) if net else -1
            cells = []
            for layer in layers:
                stamp_rect(layer, x0, y0, x1, y1, n, CLR + W / 2)
                if net:
                    cells += pad_cells(layer, x0, y0, x1, y1, n, W_P if POWER.match(net) else W)
                for j in range(ci(y0), ci(y1) + 1):
                    for i in range(ci(x0), ci(x1) + 1):
                        padcell_any.add(j * N + i)
            if net and not cells:
                print("EMPTY padcell: %s pad %s (%.2f,%.2f)" % (ref, num, (x0 + x1) / 2, (y0 + y1) / 2))
            if net:
                pads.setdefault(net, []).append((ref, cells, ((x0 + x1) / 2, (y0 + y1) / 2)))
        missing = set(p["nets"]) - used
        if missing:
            sys.exit("%s: no pad numbered %s" % (ref, sorted(missing)))

    # board edge, mounting holes, and no front copper under the XIAO module
    lim = D.R_BOARD - 0.8 - W / 2
    for j in range(N):
        y = j * G - D.R_BOARD
        for i in range(N):
            x = i * G - D.R_BOARD
            if x * x + y * y > lim * lim:
                own[j * N + i] = own[NN + j * N + i] = -1
    for hx, hy in D.HOLES:
        for layer in (0, 1):
            stamp_disc(layer, hx, hy, 3.4 + W / 2, -1)
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
        fp.SetReference("H%d" % (D.HOLES.index((hx, hy)) + 1))
        fp.SetPosition(PT(hx, hy))
        fp.Reference().SetVisible(False)
        b.Add(fp)
    u1 = D.P["U1"]
    stamp_rect(0, u1["x"] - 5.9, u1["y"] - 12.6, u1["x"] + 5.9, u1["y"] + 11.0, -1, 0)

    pre_copper, pre_tree = [], {}
    for net, lay, width, pts in D.PRE:
        layer = 0 if lay == "F" else 1
        pre_copper.append((net, layer, width, pts))
        stamp_track(layer, pts, nid(net), width)
        t = pre_tree.setdefault(net, set())
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
            for k in range(n + 1):
                t.add(layer * NN + ci(y0 + (y1 - y0) * k / n) * N + ci(x0 + (x1 - x0) * k / n))
    own0, padcell0 = array("h", own), dict(padcell)

    def span(net):
        xs = [c[0] for _, _, c in pads[net]]
        ys = [c[1] for _, _, c in pads[net]]
        return (net == "GND", len(pads[net]) > 4, max(xs) - min(xs) + max(ys) - min(ys))

    def attempt(first):
        """One routing pass; nets in `first` (failed last time) go first."""
        own[:] = own0
        padcell.clear()
        padcell.update(padcell0)
        viablock.clear()
        for f in os.listdir(HERE):
            if f.startswith("fail_"):
                os.remove(os.path.join(HERE, f))
        copper, vias, failed = list(pre_copper), [], []
        tree = {k: set(v) for k, v in pre_tree.items()}

        def lay_path(net, n, wn, path):
            segs, vs = to_segments(path)
            for layer, pts in segs:
                copper.append((net, layer, wn, pts))
                stamp_track(layer, pts, n, wn)
            for v in vs:
                if (net, v) in vias:
                    continue
                vias.append((net, v))
                p0 = ci(v[1]) * N + ci(v[0])
                viablock.update(p0 + dd for dd in VIA_NEAR)
                for layer in (0, 1):
                    stamp_disc(layer, v[0], v[1], VIA_D / 2 + CLR + W / 2, n)

        # every front-only GND pad first gets its own via to the back pour
        n = nid("GND")
        gnd = []
        for ref, cells, pos in pads["GND"]:
            if not NOROUTE and all(c < NN for c in cells):
                i0, j0 = ci(pos[0]), ci(pos[1])
                dst = [NN + j * N + i for j in range(j0 - 15, j0 + 16) for i in range(i0 - 15, i0 + 16)
                       if 0 < i < N - 1 and 0 < j < N - 1 and own[NN + j * N + i] in (0, n)]
                path = route(n, list(cells), dst) if dst else None
                if path:
                    lay_path("GND", n, W, path)
                    cells = cells + path
            gnd.append((ref, cells, pos))
        plist = dict(pads)
        plist["GND"] = gnd

        for net in sorted(plist, key=lambda k: (k not in first,) + span(k)):
            n = nid(net)
            wn = W_P if POWER.match(net) else W
            t = tree.setdefault(net, set())
            todo = [] if NOROUTE else list(plist[net])
            if not t and todo:
                t.update(todo[0][1])
            done = [q for q in todo if t & set(q[1])]
            for q in done:
                t.update(q[1])
            todo = [q for q in todo if q not in done]
            anchor = [q[2] for q in done] or [plist[net][0][2]]
            while todo:
                q = min(todo, key=lambda q: min(math.hypot(q[2][0] - a[0], q[2][1] - a[1]) for a in anchor))
                todo.remove(q)
                if t & set(q[1]):
                    t.update(q[1])
                    anchor.append(q[2])
                    continue
                path = route(n, list(q[1]), t, wn > W)
                if path is None:
                    failed.append((net, q[0]))
                    cx_, cy_ = q[2]
                    with open(os.path.join(HERE, "fail_%s_%s.txt" % (net, q[0])), "w") as f:
                        for j in range(ci(cy_) + 14, ci(cy_) - 15, -1):
                            row = ""
                            for lay in (0, 1):
                                for i in range(ci(cx_) - 24, ci(cx_) + 25):
                                    c = lay * NN + j * N + i
                                    o = own[c]
                                    row += "P" if padcell.get(c) == n else ("X" if o < 0 else "." if o == 0 else ("O" if o == n else "#"))
                                row += " | "
                            f.write(row + "\n")
                    continue
                lay_path(net, n, wn, path)
                t.update(path)
                t.update(q[1])
                anchor.append(q[2])
        return copper, vias, failed

    first, best = set(), None
    for npass in range(1, 5):
        copper, vias, failed = attempt(first)
        print("pass %d: tracks %d, vias %d, unrouted %d %s"
              % (npass, len(copper), len(vias), len(failed), ["%s->%s" % f for f in failed]))
        if best is None or len(failed) < len(best[2]):
            best = (copper, vias, failed)
        if not failed or NOROUTE:
            break
        first |= {f[0] for f in failed}
    copper, vias, failed = best

    for net, layer, width, pts in copper:
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(PT(*a))
            t.SetEnd(PT(*c))
            t.SetWidth(mm(width))
            t.SetLayer(pcbnew.B_Cu if layer else pcbnew.F_Cu)
            t.SetNet(kn[net])
            b.Add(t)
    for net, (x, y) in vias:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(PT(x, y))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetWidth(pcbnew.F_Cu, mm(VIA_D))
        v.SetDrill(mm(VIA_H))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(kn[net])
        b.Add(v)

    # drop router stubs that dangle (an end touching no pad/via/track)
    def _connected(b, p, tol=0.02):
        ti = pcbnew.FromMM(tol)
        for fp in b.GetFootprints():
            for pad in fp.Pads():
                if (pad.GetPosition() - p).EuclideanNorm() < ti:
                    return True
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                if (t.GetPosition() - p).EuclideanNorm() < ti:
                    return True
            elif t.Type() == pcbnew.PCB_TRACE_T:
                for q in (t.GetStart(), t.GetEnd()):
                    if (q - p).EuclideanNorm() < ti:
                        return True
        return False
    for t in list(b.GetTracks()):
        if t.Type() == pcbnew.PCB_TRACE_T:
            if not _connected(b, t.GetStart()) or not _connected(b, t.GetEnd()):
                b.Remove(t)
    e = pcbnew.PCB_SHAPE(b)
    e.SetShape(pcbnew.SHAPE_T_CIRCLE)
    e.SetLayer(pcbnew.Edge_Cuts)
    e.SetWidth(mm(0.1))
    e.SetCenter(PT(0, 0))
    e.SetEnd(PT(D.R_BOARD, 0))
    b.Add(e)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(kn["GND"])
        o = z.Outline()
        o.NewOutline()
        for k in range(72):
            a = math.radians(k * 5)
            o.Append(mm(CX + 81 * math.cos(a)), mm(CY + 81 * math.sin(a)))
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)

    def text(s, x, y, size=1.3):
        t = pcbnew.PCB_TEXT(b)
        t.SetText(s)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetPosition(PT(x, y))
        b.Add(t)

    text("KAIRO PUCK CONTROLLER KPC-01", 0, 72, 1.5)
    text("J1 ANODES (BACK)", 60, 21); text("J2 CATHODES (BACK)", -60, 21)
    for jx in (-8.0, 20.0):              # chain connector label, inboard of the pads
        text("CHAIN", jx - 4, -60, 1.0)
        text("24V GND A B", jx - 10, -62, 0.8)
    text("XIAO", -36, -57, 1.0); text("USB", -22, -75, 1.0)
    text("DRIVER A", 28, 49); text("DRIVER B", 44, -27)
    b.GetTitleBlock().SetRevision("A")
    b.GetTitleBlock().SetCompany("Shrieve Industries")
    pcbnew.SaveBoard(OUT, b)
    pro = {"board": {"design_settings": {"rules": {
        "min_clearance": RULE_CLR, "min_copper_edge_clearance": 0.5, "min_hole_clearance": 0.25,
        "min_hole_to_hole": 0.25, "min_track_width": 0.25, "min_via_diameter": 0.6,
        "min_via_annular_width": 0.1, "min_resolved_spokes": 1, "min_through_hole_diameter": 0.3}}},
        "net_settings": {"classes": [{
            "name": "Default", "clearance": RULE_CLR, "track_width": W, "via_diameter": VIA_D,
            "via_drill": VIA_H, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
            "bus_width": 12, "wire_width": 6, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}],
            "meta": {"version": 3}},
        "meta": {"filename": "KairoPuckCtl.kicad_pro", "version": 1}}
    with open(OUT.replace(".kicad_pcb", ".kicad_pro"), "w") as f:
        json.dump(pro, f, indent=2)
    with open(os.path.join(HERE, "band_map.json"), "w") as f:
        json.dump({str(k): v for k, v in sorted(D.BANDMAP.items())}, f, indent=1)
    fw = os.path.join(HERE, "..", "..", "firmware", "kairo_puck")
    os.makedirs(fw, exist_ok=True)
    with open(os.path.join(fw, "band_map.h"), "w") as f:
        f.write("// Generated by pcb/controller/generate_controller.py - do not edit.\n")
        f.write("// nm, driver group (0 = A, 1 = B), MCP23017 port (0 = A, 1 = B), bit\n")
        f.write("static const BandMap BAND_MAP[16] = {\n")
        for band, m in sorted(D.BANDMAP.items()):
            f.write("  { %d, %d, %d, %d },\n" % (band, "AB".index(m["group"]), "AB".index(m["port"]), m["bit"]))
        f.write("};\n")
    bom = {}
    for ref, p in D.P.items():
        bom.setdefault((p["value"], D.FP[p["fp"]][1]), []).append(ref)
    with open(os.path.join(HERE, "bom.csv"), "w") as f:
        f.write("Qty,Value,Footprint,Refs\n")
        for (value, fpn), refs in sorted(bom.items(), key=lambda kv: kv[1][0]):
            f.write('%d,"%s","%s","%s"\n' % (len(refs), value, fpn, " ".join(refs)))
    print("wrote %s | parts %d | nets %d | tracks %d | vias %d | unrouted %d"
          % (os.path.basename(OUT), len(D.P), len(pads), len(copper), len(vias), len(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
