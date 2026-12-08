#!/usr/bin/env python3
"""Trace the routed board, not the design file: for every band follow
MCP23017 pin -> ULN2803 -> gate resistor -> FET -> J1 pin, and check the
result against band_map.json, the LED board connectors and the driver groups.
Run with KiCad's python.  Exit 1 on any mismatch."""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ctl = pcbnew.LoadBoard(os.path.join(HERE, "KairoPuckCtl.kicad_pcb"))
led = pcbnew.LoadBoard(os.path.join(HERE, "..", "led_board", "KairoPuckLed.kicad_pcb"))
bmap = json.load(open(os.path.join(HERE, "band_map.json")))


def pins(board, ref):
    return {p.GetNumber(): p.GetNetname() for p in board.FindFootprintByReference(ref).Pads()
            if p.GetNumber().isdigit()}


def refs_on(net, prefix):
    out = []
    for fp in ctl.GetFootprints():
        r = fp.GetReference()
        if r.startswith(prefix) and r[len(prefix):].isdigit():
            for p in fp.Pads():
                if p.GetNetname() == net:
                    out.append((r, p.GetNumber()))
    return out


bad = []
mcp = pins(ctl, "U2")
MCP_PIN = dict([("A%d" % i, str(21 + i)) for i in range(8)] + [("B%d" % i, str(1 + i)) for i in range(8)])
drivers = {"A": pins(ctl, "U6"), "B": pins(ctl, "U7")}
seen = {}
for band, m in sorted(bmap.items(), key=lambda kv: int(kv[0])):
    net = mcp[MCP_PIN["%s%d" % (m["port"], m["bit"])]]
    uln = [r for r in refs_on(net, "U") if r[0] in ("U3", "U4")]
    if len(uln) != 1:
        bad.append("%s: %s reaches %s" % (band, net, uln)); continue
    u, pin = uln[0]
    out = pins(ctl, u)[str(19 - int(pin))]
    rb = refs_on(out, "RB")
    if len(rb) != 1:
        bad.append("%s: %s reaches %s" % (band, out, rb)); continue
    r = pins(ctl, rb[0][0])
    gate = [n for n in r.values() if n != out][0]
    q = [x for x in refs_on(gate, "Q") if x[1] == "1"]
    if len(q) != 1:
        bad.append("%s: gate %s reaches %s" % (band, gate, q)); continue
    qp = pins(ctl, q[0][0])
    if qp["3"] != "A" + band:
        bad.append("%s: switch %s drives %s" % (band, q[0][0], qp["3"]))
    if qp["2"] != "LEDP_" + m["group"]:
        bad.append("%s: switch source %s, map says group %s" % (band, qp["2"], m["group"]))
    pull = [x for x in refs_on(gate, "RA")]
    if len(pull) != 1 or qp["2"] not in pins(ctl, pull[0][0]).values():
        bad.append("%s: gate pull-up missing or on wrong rail" % band)
    seen[band] = (q[0][0], m["group"])

if len(seen) != 16:
    bad.append("traced %d of 16 bands" % len(seen))
l1, c1, l2, c2 = pins(led, "J1"), pins(ctl, "J1"), pins(led, "J2"), pins(ctl, "J2")
for n in sorted(l1, key=int):
    if l1[n] != c1.get(n):
        bad.append("J1 pin %s: LED board %s, controller %s" % (n, l1[n], c1.get(n)))
for n in sorted(l2, key=int):
    band = l2[n][1:]
    if band in seen and c2.get(n) != "K" + seen[band][1]:
        bad.append("J2 pin %s: band %s returns on %s, switched from group %s" % (n, band, c2.get(n), seen[band][1]))
for g, d in drivers.items():      # AL8860 TSOT25: 1 SW, 2 GND, 3 CTRL, 4 SET, 5 VIN
    want = {"1": "SW" + g, "2": "GND", "3": "CT" + g, "4": "LEDP_" + g, "5": "V24"}
    if d != want:
        bad.append("driver %s pins %s" % (g, d))

for b in bad:
    print("MISMATCH", b)
print("netlist trace: %d bands traced, %d mismatches" % (len(seen), len(bad)))
sys.exit(1 if bad else 0)
