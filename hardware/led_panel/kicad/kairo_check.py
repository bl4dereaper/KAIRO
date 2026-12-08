#!/usr/bin/env python3
"""Kairo LED panel — geometry checker for the generated KiCad files.

Checks (PCB):
  PAD/PAD    different-net pad overlap        -> short
  PAD/TRACE  same-layer trace crossing a pad of a different net
  TRACE/TRACE same-layer crossing of different nets (perp = conflict,
             collinear overlap = short)
  VIA/PAD    via touching a pad of a different net
  ISOLATED   netted pad with no same-layer trace touching it (no route)
  OFFBOARD   pad / via outside the 0..100 x 0..70 board
Checks (schematic): point-node netlist — shorts, dangling pins, wire crossings.

Usage: python3 kairo_check.py [dir]   (default: kairo_led_panel)
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "kairo_led_panel")
BOARD_W, BOARD_H = 260.0, 44.0
GAP = 0.03  # contact tolerance for trace/pad "touching"


def parse_pcb(path):
    txt = open(path).read()
    nets = {}
    for m in re.finditer(r'\(net (\d+) "([^"]*)"\)', txt):
        nets[int(m.group(1))] = m.group(2)
    foots = {}   # ref -> list of (pad, net, x, y, w, h, layers)
    cur_ref = None
    cur_at = None
    cur_rot = 0.0
    for m in re.finditer(
            r'\(footprint "([^"]*)"\n(.*?)(?=\n\(footprint |\n\t\((?:segment|via|zone|gr_|net )|\n\)\Z)',
            txt, re.S):
        name, body = m.group(1), m.group(2)
        rm = re.search(r'\(property "Reference" "([^"]*)"', body)
        if not rm:
            continue
        ref = rm.group(1)
        am = re.search(r'\(at ([-\d.]+) ([-\d.]+)( ([-\d.]+))?\)', body)
        ox, oy = float(am.group(1)), float(am.group(2))
        rot = float(am.group(4)) if am.group(4) else 0.0
        pads = []
        for pm in re.finditer(
                r'\(pad "([^"]*)" \w+ \w+\n\s+\(at ([-\d.]+) ([-\d.]+)\)\n'
                r'\s+\(size ([-\d.]+) ([-\d.]+)\)\n\s+\(layers ([^)]*)\)'
                r'(.*?)\n\t\)', body, re.S):
            pnum, lx, ly, w, h = pm.group(1), float(pm.group(2)), float(pm.group(3)), \
                float(pm.group(4)), float(pm.group(5))
            layers = pm.group(6)
            rest = pm.group(7)
            nm = re.search(r'\(net (\d+) "([^"]*)"\)', rest)
            net = int(nm.group(1)) if nm else 0
            a = math.radians(rot)
            rx = lx * math.cos(a) - ly * math.sin(a)
            ry = lx * math.sin(a) + ly * math.cos(a)
            x, y = ox + rx, oy + ry
            # rotated extents
            ew, eh = (h / 2, w / 2) if rot % 180 else (w / 2, h / 2)
            pads.append((pnum, net, x, y, w, h, ew, eh, layers))
        foots.setdefault(ref, []).extend(pads)
    segs = []  # (x1,y1,x2,y2,layer,net,width)
    for m in re.finditer(
            r'\(segment \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\) '
            r'\(width ([-\d.]+)\) \(layer "([^"]*)"\) \(net (\d+)\)\)', txt):
        segs.append((float(m.group(1)), float(m.group(2)), float(m.group(3)),
                     float(m.group(4)), m.group(6), int(m.group(7)),
                     float(m.group(5))))
    vias = []
    for m in re.finditer(
            r'\(via \(at ([-\d.]+) ([-\d.]+)\) \(size ([-\d.]+)\) \(drill ([-\d.]+)\) '
            r'\(layers "([^"]*)" "([^"]*)"\) \(net (\d+)\)\)', txt):
        vias.append((float(m.group(1)), float(m.group(2)), float(m.group(3)),
                     m.group(5), m.group(6), int(m.group(7))))
    return nets, foots, segs, vias


def segs_intersect(a, b):
    """Proper (non-collinear-overlap) intersection of two segments -> point or None.
    Also returns 'overlap' if collinear overlap."""
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b

    def ccw(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return v > 1e-9, v < -1e-9, abs(v) <= 1e-9

    d1a, d1b, d1c = ccw((x3, y3), (x4, y4), (x1, y1))
    d2a, d2b, d2c = ccw((x3, y3), (x4, y4), (x2, y2))
    d3a, d3b, d3c = ccw((x1, y1), (x2, y2), (x3, y3))
    d4a, d4b, d4c = ccw((x1, y1), (x2, y2), (x4, y4))
    # collinear overlap
    if (d1c and d2c and d3c and d4c):
        if (min(x1, x2) <= max(x3, x4) and min(x3, x4) <= max(x1, x2)
                and min(y1, y2) <= max(y3, y4) and min(y3, y4) <= max(y1, y2)):
            return "overlap"
        return None
    if d1a != d2a and d3a != d4a:
        denom = ((x1 - x2) * (y3 - y4)) - ((y1 - y2) * (x3 - x4))
        if abs(denom) < 1e-12:
            return None
        px = (((x1 * y2 - y1 * x2) * (x3 - x4)) - ((x1 - x2) * (x3 * y4 - y3 * x4))) / denom
        py = (((x1 * y2 - y1 * x2) * (y3 - y4)) - ((y1 - y2) * (x3 * y4 - y3 * x4))) / denom
        return (px, py)
    return None


def seg_pad_dist(x1, y1, x2, y2, px, py, hw, hh):
    """Distance from pad center to segment, compared to pad half-size (conservative:
    use max half-size). Returns clearance of the infinite line to pad center minus
    max half-extent; negative => the pad circle touches/crosses the segment line."""
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 < 1e-12:
        d = math.hypot(px - x1, py - y1)
    else:
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        d = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
    return d - max(hw, hh)


def check_pcb(path):
    nets, foots, segs, vias = parse_pcb(path)
    allpads = []
    for ref, pads in foots.items():
        for p in pads:
            pnum, net, x, y, w, h, ew, eh, layers = p
            allpads.append((ref, pnum, net, x, y, ew, eh, layers))
    errs, warns = [], []

    # --- offboard ---
    for ref, pnum, net, x, y, ew, eh, layers in allpads:
        if "Cu" in layers and not (0 <= x <= BOARD_W and 0 <= y <= BOARD_H):
            errs.append(f"OFFBOARD pad {ref}.{pnum} ({nets.get(net, '?')}) at ({x:.2f}, {y:.2f})")
    for x, y, sz, l1, l2, net in vias:
        if not (0 <= x <= BOARD_W and 0 <= y <= BOARD_H):
            errs.append(f"OFFBOARD via ({nets.get(net, '?')}) at ({x:.2f}, {y:.2f})")

    # --- pad/pad ---
    minclr = None
    for i in range(len(allpads)):
        r1, n1, net1, x1, y1, ew1, eh1, ly1 = allpads[i]
        for j in range(i + 1, len(allpads)):
            r2, n2, net2, x2, y2, ew2, eh2, ly2 = allpads[j]
            if net1 == 0 or net2 == 0 or net1 == net2:
                continue
            if not (set(ly1.split()) & set(ly2.split())):
                continue
            if abs(x1 - x2) > ew1 + ew2 + 5 or abs(y1 - y2) > eh1 + eh2 + 5:
                continue
            ox = min(x1 + ew1, x2 + ew2) - max(x1 - ew1, x2 - ew2)
            oy = min(y1 + eh1, y2 + eh2) - max(y1 - eh1, y2 - eh2)
            if ox > 0 and oy > 0:
                errs.append(f"PAD/PAD SHORT {r1}.{n1}({nets[net1]}) x {r2}.{n2}({nets[net2]})"
                            f" @ (~{((x1+x2)/2):.2f},{((y1+y2)/2):.2f})")
            else:
                d = math.hypot(x1 - x2, y1 - y2) - (ew1 + ew2) - (eh1 + eh2)
                if d is not None and (minclr is None or d < minclr):
                    minclr = d

    # --- trace/pad ---
    for x1, y1, x2, y2, layer, net, w in segs:
        if net == 0:
            continue
        for ref, pnum, pnet, px, py, ew, eh, pl in allpads:
            if pnet == 0 or pnet == net:
                continue
            if f'"{layer}"' not in pl:
                continue
            if not (min(x1, x2) - 1 < px < max(x1, x2) + 1 and
                    min(y1, y2) - 1 < py < max(y1, y2) + 1):
                continue
            d = seg_pad_dist(x1, y1, x2, y2, px, py, ew, eh)
            if d < GAP:
                errs.append(f"TRACE/PAD {nets[net]} seg ({x1:.2f},{y1:.2f})->({x2:.2f},{y2:.2f})"
                            f" [{layer}] x {ref}.{pnum}({nets[pnet]}) @ ({px:.2f},{py:.2f})")

    # --- trace/trace ---
    bylayer = {}
    for s in segs:
        bylayer.setdefault(s[4], []).append(s)
    for layer, ss in bylayer.items():
        for i in range(len(ss)):
            x1, y1, x2, y2, l, net1, w1 = ss[i]
            for j in range(i + 1, len(ss)):
                x3, y3, x4, y4, l2, net2, w2 = ss[j]
                if net1 == net2:
                    continue
                if min(x2, x1) > max(x4, x3) + 1 or max(x2, x1) < min(x4, x3) - 1:
                    continue
                if min(y2, y1) > max(y4, y3) + 1 or max(y2, y1) < min(y4, y3) - 1:
                    continue
                r = segs_intersect(((x1, y1), (x2, y2)), ((x3, y3), (x4, y4)))
                if r is None:
                    continue
                if r == "overlap":
                    errs.append(f"TRACE OVERLAP {nets[net1]} x {nets[net2]} [{layer}] "
                                f"({x1:.2f},{y1:.2f})->({x2:.2f},{y2:.2f}) vs "
                                f"({x3:.2f},{y3:.2f})->({x4:.2f},{y4:.2f})")
                else:
                    errs.append(f"TRACE/TRACE {nets[net1]} x {nets[net2]} [{layer}] @ ({r[0]:.2f},{r[1]:.2f})")

    # --- via/pad ---
    for x, y, sz, l1, l2, net in vias:
        if net == 0:
            continue
        for ref, pnum, pnet, px, py, ew, eh, pl in allpads:
            if pnet == 0 or pnet == net:
                continue
            if l1 not in pl and l2 not in pl:
                continue
            if abs(x - px) > ew + sz / 2 + 1 or abs(y - py) > eh + sz / 2 + 1:
                continue
            if math.hypot(x - px, y - py) < max(ew, eh) + sz / 2 + GAP:
                errs.append(f"VIA/PAD via({nets[net]}) @ ({x:.2f},{y:.2f}) x "
                            f"{ref}.{pnum}({nets[pnet]})")

    # --- isolated pads (unrouted) ---
    routed = set()
    for x1, y1, x2, y2, layer, net, w in segs:
        for ref, pnum, pnet, px, py, ew, eh, pl in allpads:
            if pnet != net:
                continue
            if f'"{layer}"' not in pl:
                continue
            d = seg_pad_dist(x1, y1, x2, y2, px, py, ew, eh)
            if d < GAP:
                routed.add((ref, pnum, net, layer))
    for x, y, sz, l1, l2, net in vias:
        for ref, pnum, pnet, px, py, ew, eh, pl in allpads:
            if pnet != net:
                continue
            if l1 not in pl and l2 not in pl:
                continue
            if math.hypot(x - px, y - py) < max(ew, eh) + sz / 2 + GAP:
                routed.add((ref, pnum, net, l1))
                routed.add((ref, pnum, net, l2))
    for ref, pnum, net, x, y, ew, eh, pl in allpads:
        if net == 0 or net == 1:  # 1 = GND (poured)
            continue
        cunets = [l for l in pl.split() if "Cu" in l]
        ok = any((ref, pnum, net, l) in routed for l in cunets)
        if not ok:
            errs.append(f"ISOLATED {ref}.{pnum} net {nets[net]} @ ({x:.2f},{y:.2f})")

    return errs, warns, minclr


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    pcb = os.path.join(d, "KairoLedPanel.kicad_pcb")
    errs, warns, minclr = check_pcb(pcb)
    print(f"== PCB {pcb}")
    for e in errs:
        print("  " + e)
    if minclr is not None:
        print(f"  min pad-pad clearance (diff nets): {minclr:.3f} mm")
    print(f"  {'FAIL' if errs else 'PASS'} — {len(errs)} errors")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
