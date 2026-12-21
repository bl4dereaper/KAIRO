#!/usr/bin/env python3
"""Generate Kairo Puck controller schematic (KPC-01).

Reads ctl_design.py for the netlist, parses KiCad symbol libraries for pin
positions, then writes KPC-01.kicad_sch with wired nets.  Run with KiCad's
python, then `kicad-cli sch erc`.
"""
import math
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "pcb", "controller"))
import ctl_design as D

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "KPC-01.kicad_sch")
SYMLIB = os.path.expanduser("~/Library/Application Support/kicad/kicad-symbols")

SYM = {
    "R": ("Device", "R"), "R1206": ("Device", "R"),
    "C": ("Device", "C"), "C1206": ("Device", "C"), "C1210": ("Device", "C"),
    "CP": ("Device", "C_Polarized"),
    "SOT23": ("Transistor_FET", "DMP3099L"), "TSOT5": ("Driver_LED", "AL8860WT"),
    "SOIC8": ("Interface_UART", "THVD1420D"), "SOIC18": ("Transistor_Array", "ULN2803A"),
    "SOIC28": ("Interface_Expansion", "MCP23017x-x-SO"),
    "L": ("Device", "L"), "SMA": ("Diode", "1N4001"), "SMB": ("Diode", "1N4001"),
    "SOD123": ("Diode", "1N4001"), "FUSE": ("Device", "Fuse"),
    "R78": ("Converter_DCDC", "R-78E5.0-0.5"),
    "MC4": ("Connector_Generic", "Conn_01x04"),
    "PS16": ("Connector_Generic", "Conn_01x16"),
    "PH16": ("Connector_Generic", "Conn_01x16"),
    "PH2": ("Connector_Generic", "Conn_01x02"),
    "LED": ("Device", "LED"),
    "JP": ("Device", "Thermal_Jumper"),
    "XIAO": ("Kairo", "XIAO-ESP32-S3"),
    "PWRFLAG": ("power", "PWR_FLAG"),
}

# Symbol placement plan (mm).  Rough but readable.
PLAN = {
    # Power / USB top left
    "J3": (20, 100, 0), "J4": (40, 100, 0), "J5": (60, 100, 0),
    "D1": (20, 120, 0), "D2": (40, 120, 0), "D3": (60, 120, 0), "D4": (80, 120, 0),
    "F1": (100, 120, 0),
    "PS1": (20, 140, 0), "L1": (40, 140, 0), "L2": (60, 140, 0),
    "C11": (80, 140, 0), "C12": (100, 140, 0), "C21": (120, 140, 0),
    # 5V rail
    "U6": (20, 166, 0), "U7": (20, 190, 0),
    "C13": (60, 160, 0), "C14": (80, 160, 0), "C15": (100, 160, 0), "C16": (120, 160, 0),
    # Main MCU
    "U1": (160, 140, 0),
    "C1": (140, 120, 0), "C23": (180, 120, 0),
    "R11": (140, 100, 0), "R12": (160, 100, 0), "R23": (180, 100, 0),
    # UART / RS485
    "U5": (240, 140, 0),
    "R21": (220, 108, 0), "R22": (240, 108, 0),
    # GPIO expander
    "U2": (160, 220, 0),
    "C22": (180, 250, 0),
    # LED drivers A
    "U3": (80, 240, 0),
    "J1": (40, 260, 0),
    # LED drivers B
    "U4": (240, 240, 0),
    "J2": (280, 260, 0),
    # Termination / test points
    "JP1": (300, 240, 0), "LED1": (320, 240, 0),
    # Pulls / misc
    "R1": (300, 220, 0), "R13": (320, 220, 0), "R14": (340, 220, 0), "R20": (360, 220, 0),
    "RA1": (300, 200, 0), "RB1": (320, 200, 0), "RA2": (340, 200, 0), "RB2": (360, 200, 0),
    "RA3": (300, 180, 0), "RB3": (320, 180, 0), "RA4": (340, 180, 0), "RB4": (360, 180, 0),
    "RA5": (300, 160, 0), "RB5": (320, 160, 0), "RA6": (340, 160, 0), "RB6": (360, 160, 0),
    "RA7": (300, 140, 0), "RB7": (320, 140, 0), "RA8": (340, 140, 0), "RB8": (360, 140, 0),
    "RA9": (300, 120, 0), "RB9": (320, 120, 0), "RA10": (340, 120, 0), "RB10": (360, 120, 0),
    "RA11": (300, 100, 0), "RB11": (320, 100, 0), "RA12": (340, 100, 0), "RB12": (360, 100, 0),
    "RA13": (300, 80, 0), "RB13": (320, 80, 0), "RA14": (340, 80, 0), "RB14": (360, 80, 0),
    "RA15": (300, 60, 0), "RB15": (320, 60, 0), "RA16": (340, 60, 0), "RB16": (360, 60, 0),
    "R2": (300, 40, 0), "R3": (320, 40, 0),
    # LED-driver FET stage: tidy 4x4 grid in the clear lower-left region
    "Q1": (20, 300, 0), "Q2": (50, 300, 0), "Q3": (80, 300, 0), "Q4": (110, 300, 0),
    "Q5": (20, 330, 0), "Q6": (50, 330, 0), "Q7": (80, 330, 0), "Q8": (110, 330, 0),
    "Q9": (20, 360, 0), "Q10": (50, 360, 0), "Q11": (80, 360, 0), "Q12": (110, 360, 0),
    "Q13": (20, 390, 0), "Q14": (50, 390, 0), "Q15": (80, 390, 0), "Q16": (110, 390, 0),
    "RS1": (140, 300, 0), "RS2": (140, 330, 0), "C20": (160, 300, 0),
}

# Manual pin offsets ONLY for symbols with no KiCad library file (XIAO).
# Values are LIBRARY (y-up) offsets relative to the symbol origin and MUST
# match the pins emitted by xiao_symbol_text() exactly — pin_xy() y-flips
# them into file coords.  Mismatching them puts every stub off-pin.
PIN_OFFSETS = {
    ("Kairo", "XIAO-ESP32-S3"):
        {str(n): (-10.16 if n <= 7 else 10.16,
                  12.7 - (n - 1) * 2.54,
                  180 if n <= 7 else 0)
         for n in range(1, 15)},
}


def uid():
    return str(uuid.uuid4())


def mm(v):
    return "%.2f" % v


def parse_pins(lib, sym):
    """Return {pad: (dx, dy, angle)} from a .kicad_sym, following extends."""
    if (lib, sym) in PIN_OFFSETS:
        return PIN_OFFSETS[(lib, sym)]
    seen = set()
    while True:
        if (lib, sym) in seen:
            return {}
        seen.add((lib, sym))
        path = os.path.join(SYMLIB, lib + ".kicad_symdir", sym + ".kicad_sym")
        if not os.path.exists(path):
            return {}
        text = open(path).read()
        # crude s-expression parser for (pin ...); [\s\S]*? crosses nested groups
        # like (length ...) between (at ...) and (number "n" ...)
        out = {}
        for m in re.finditer(r'\(pin\s+\S+\s+\S+\s+\(at\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\)[\s\S]*?\(number\s+"([^"]*)"', text):
            out[m.group(4)] = (float(m.group(1)), float(m.group(2)), int(m.group(3)))
        if out:
            return out
        # no pins here: follow (extends "parent")
        ext = re.search(r'\(extends\s+"([^"]+)"\)', text)
        if not ext:
            return {}
        sym = ext.group(1)


def pin_xy(ref, pad, x, y, rot):
    """Absolute pin position in schematic file coordinates (y-down).

    Library pin (at dx dy angle) is already the final offset from the symbol
    origin in y-UP coords; the angle only describes the pin's orientation.
    So: file offset = rotate(rot) applied to (dx, -dy).
    Verified against hand-drawn KairoLedPanel.kicad_sch (R1 rot 0, R5 rot 270).
    """
    lib, sym = SYM[D.P[ref]["fp"]]
    dx, dy, ang = parse_pins(lib, sym).get(str(pad), (0, 0, 0))
    a = math.radians(rot)
    rx = dx * math.cos(a) - dy * math.sin(a)
    ry = -(dx * math.sin(a) + dy * math.cos(a))  # y-flip: file_y = -(rot @ pin_y)
    return (x + rx, y + ry)


def extract_symbol(path, name):
    """Extract the top-level (symbol "name" ...) block via paren-depth scan.
    Returns text or None. Also returns any parent name if the symbol extends one."""
    if not os.path.exists(path):
        return None, None
    text = open(path).read()
    # Locate (symbol "name" at depth 1 inside kicad_symbol_lib
    pat = re.compile(r'\(symbol\s+"%s"' % re.escape(name))
    m = pat.search(text)
    if not m:
        return None, None
    depth = 0
    start = m.start()
    i = start
    while i < len(text):
        if text[i] == '"':  # skip strings
            i += 1
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == '\\' else 1
        elif text[i] == '(':
            depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                block = text[start:i + 1]
                # keep (embedded_fonts no) as-is: the cache copy should match
                # the library byte-for-byte or KiCad warns lib_symbol_mismatch
                ext = re.search(r'\(extends\s+"([^"]+)"\)', block)
                return block, (ext.group(1) if ext else None)
        i += 1
    return None, None


XIAO_PINS = [  # Seeed XIAO ESP32-S3: pin number, name, side, row
    ("1", "D0", "left"), ("2", "D1", "left"), ("3", "D2", "left"),
    ("4", "D3", "left"), ("5", "D4", "left"), ("6", "D5", "left"),
    ("7", "D6", "left"), ("8", "D7", "right"), ("9", "D8", "right"),
    ("10", "D9", "right"), ("11", "D10", "right"),
    ("12", "3V3", "right"), ("13", "GND", "right"), ("14", "5V", "right"),
]


def xiao_symbol_text():
    """Fallback generated XIAO-ESP32-S3 symbol for embedding in lib_symbols."""
    out = ['\t\t(symbol "Kairo:XIAO-ESP32-S3"\n',
           '\t\t\t(pin_numbers (hide yes))\n',
           '\t\t\t(property "Reference" "U" (at 0 -17.78 0) (effects (font (size 1.27 1.27))))\n',
           '\t\t\t(property "Value" "XIAO-ESP32-S3" (at 0 17.78 0) (effects (font (size 1.27 1.27))))\n',
           '\t\t\t(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n',
           '\t\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n',
           '\t\t\t(symbol "XIAO-ESP32-S3_0_1"\n',
           '\t\t\t\t(rectangle (start -10.16 16.51) (end 10.16 -16.51) (stroke (width 0.254) (type default)) (fill (type background)))\n']
    for n, pname, side in XIAO_PINS:
        row = 12.7 if side == "left" else -12.7
        y = 12.7 - (int(n) - 1) * 2.54
        ang = 180 if side == "left" else 0
        x = -10.16 if side == "left" else 10.16
        out.append('\t\t\t\t(pin passive line (at %s %s %d) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) (number "%s" (effects (font (size 1.27 1.27)))))\n'
                   % (mm(x), mm(y), ang, pname, n))
    out.append('\t\t\t)\n\t\t)\n')
    return "".join(out)


def top_children_spans(block):
    """(start, end) spans of the depth-1 children inside one s-expr node."""
    spans = []
    i, depth, start = 1, 1, None
    while i < len(block):
        c = block[i]
        if c == '"':                      # skip quoted strings (with escapes)
            i += 1
            while i < len(block) and block[i] != '"':
                i += 2 if block[i] == '\\' else 1
            i += 1
            continue
        if c == '(':
            if depth == 1:
                start = i
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 1 and start is not None:
                spans.append((start, i + 1))
                start = None
            elif depth == 0:
                break
        i += 1
    return spans


def flatten_symbol(lib, sym):
    """Self-contained embedded cache block for lib:sym, extends resolved.

    KiCad resolves an instance's lib_id against the embedded cache by the FULL
    "Lib:Name" key, but an `(extends "Parent")` reference inside the cache is
    not resolvable there — inherited pins silently vanish (empty nets, every
    stub unconnected).  So derived symbols are flattened: the root ancestor's
    graphics/pins plus the child's properties, keyed "Lib:Child".
    """
    path = os.path.join(SYMLIB, lib + ".kicad_symdir", sym + ".kicad_sym")
    block, parent = extract_symbol(path, sym)
    if block is None:
        return None
    if not parent:
        return re.sub(r'^\(symbol\s+"%s"' % re.escape(sym),
                      '(symbol "%s:%s"' % (lib, sym), block, count=1)
    child_block = block
    root, root_name, up = block, sym, parent
    while up:
        ppath = os.path.join(SYMLIB, lib + ".kicad_symdir", up + ".kicad_sym")
        pblock, grand = extract_symbol(ppath, up)
        if pblock is None:
            break
        root, root_name, up = pblock, up, grand
    props = [child_block[s:e] for s, e in top_children_spans(child_block)
             if child_block[s:e].startswith("(property")]
    body = [root[s:e] for s, e in top_children_spans(root)
            if not root[s:e].startswith("(property")]
    merged = "\n".join(['(symbol "%s:%s"' % (lib, sym)] + props + body) + "\n)"
    # sub-symbols must be named after THIS symbol ("X_0_1"/"X_1_1") or the
    # whole file fails to load — rename them from the root ancestor's prefix
    return merged.replace('"%s_' % root_name, '"%s_' % sym)


def embed_all_symbols(parts):
    """Return text for the (lib_symbols) section: every unique used symbol."""
    out = ['\t(lib_symbols\n']
    seen = set()
    missing = []
    for ref, lib, sym, p in parts:
        if (lib, sym) in seen:
            continue
        seen.add((lib, sym))
        block = flatten_symbol(lib, sym)
        if block is None:
            missing.append("%s:%s" % (lib, sym))
            continue
        out.append('\t' + block.strip() + '\n')
    if missing:
        print("WARN not in KiCad libs:", ", ".join(missing))
    out.append('\t' + xiao_symbol_text().strip() + '\n')
    out.append('\t)\n')
    return "".join(out), missing


# Functional groups, in draw order, so related parts sit together.
GROUPS = [
    # power / USB input
    ["J3", "J4", "J5", "D1", "D2", "D3", "D4", "F1", "PS1", "L1", "L2",
     "U6", "U7", "C11", "C12", "C21", "C13", "C14", "C15", "C16"],
    # main MCU (XIAO)
    ["U1", "C1", "C23", "R11", "R12", "R23"],
    # RS485
    ["U5", "R21", "R22"],
    # GPIO expander
    ["U2", "C22"],
    # LED drivers
    ["U3", "U4", "J1", "J2", "JP1", "LED1"],
    # LED-driver FETs
    ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8",
     "Q9", "Q10", "Q11", "Q12", "Q13", "Q14", "Q15", "Q16"],
    # sense / bulk
    ["RS1", "RS2", "C20"],
    # pulls / misc resistors
    ["R1", "R2", "R3", "R13", "R14", "R20"],
    # GPIO pull-up bus
    ["RA1", "RA2", "RA3", "RA4", "RA5", "RA6", "RA7", "RA8",
     "RA9", "RA10", "RA11", "RA12", "RA13", "RA14", "RA15", "RA16",
     "RB1", "RB2", "RB3", "RB4", "RB5", "RB6", "RB7", "RB8",
     "RB9", "RB10", "RB11", "RB12", "RB13", "RB14", "RB15", "RB16"],
    # power-rail drivers (PWR_FLAG keeps ERC power_pin_not_driven quiet)
    ["PF1", "PF2", "PF3"],
]

# A4 landscape usable drawing bands (title block occupies the bottom-right).
BANDS = [
    (6.0, 291.0, 6.0, 146.0),    # top band: full width
    (6.0, 183.0, 146.0, 204.0),  # bottom band: left of the title block
]


def part_bbox(lib, sym):
    """Symbol drawing extent (minx, miny, maxx, maxy) from pin reach, rot 0.

    Coordinates are relative to the symbol origin; parts whose pins reach into
    negative space extend left/above the origin, so callers must place the
    bounding box — not the origin — against the cursor.
    """
    pins = parse_pins(lib, sym)
    if not pins:
        return (-5.0, -5.0, 5.0, 5.0)
    xs = [v[0] for v in pins.values()]
    ys = [v[1] for v in pins.values()]
    m = 2.0  # body margin beyond the outermost pin
    return (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)


def auto_layout(parts):
    """Deterministic shelf-packing of every part onto the A4 bands.

    Parts are drawn group-by-group (functional blocks stay together), left to
    right and top to bottom, wrapping rows and bands.  Returns {ref: (x, y, rot)}
    with origins snapped to KiCad's 1.27 mm grid.  Guarantees the layout fits
    the sheet and (with the slot margin) does not overlap.
    """
    refmap = {p[0]: p for p in parts}
    order, seen = [], set()
    for grp in GROUPS:
        for ref in grp:
            if ref in D.P and ref not in seen:
                order.append(ref)
                seen.add(ref)
    for ref in D.P:                      # safety net for any ungrouped ref
        if ref not in seen:
            order.append(ref)
            seen.add(ref)
            print("WARN ref %s not in a GROUP; auto-placed" % ref)

    pos = {}
    GAP = 6.0  # part-to-part spacing; 7+ overflows the A4 bands
    bi = 0
    x0, x1, y0, y1 = BANDS[bi]
    cx, cy, rowh = x0, y0, 0.0
    for ref in order:
        lib, sym = refmap[ref][1], refmap[ref][2]
        minx, miny, maxx, maxy = part_bbox(lib, sym)
        w, h = maxx - minx, maxy - miny
        if cx + w > x1:                 # wrap to a new row
            cx, cy, rowh = x0, cy + rowh + GAP, 0.0
        if cy + h > y1:                 # drop to the next band
            if bi + 1 < len(BANDS):
                bi += 1
                x0, x1, y0, y1 = BANDS[bi]
                cx, cy, rowh = x0, y0, 0.0
            else:                        # bands exhausted: fail loudly, never emit off-sheet
                raise SystemExit("auto_layout: '%s' does not fit the A4 bands — reduce GAP" % ref)
        # origin so the bounding box's top-left corner sits at (cx, cy)
        pos[ref] = (round((cx - minx) / 1.27) * 1.27,
                    round((cy - miny) / 1.27) * 1.27, 0)
        cx += w + GAP
        rowh = max(rowh, h)
    return pos


def main():
    parts = []
    for ref, p in sorted(D.P.items()):
        lib, sym = SYM[p["fp"]]
        parts.append((ref, lib, sym, p))

    # PWR_FLAG markers: a power net fed only by labels has no driver, and ERC
    # flags every power-input pin on it (power_pin_not_driven).  One PWR_FLAG
    # (pin type power_out) per rail declares "this net is driven".
    pf = 0
    for rail in ("V24", "GND", "3V3"):
        pf += 1
        ref = "PF%d" % pf
        D.P[ref] = {"fp": "PWRFLAG", "value": "PWR_FLAG",
                    "nets": {"1": rail}, "x": 0.0, "y": 0.0, "rot": 0}
        parts.append((ref, "power", "PWR_FLAG", D.P[ref]))

    lines = []
    lines.append('(kicad_sch (version 20250114) (generator "puck_schematic") (generator_version "1.0")')
    lines.append('\t(uuid "%s")' % uid())
    lines.append('\t(paper "A4")\n\t(title_block\n\t\t(title "Kairo Puck controller KPC-01")\n\t\t(date "2026-12-01")\n\t\t(rev "0")\n\t\t(company "Shrieve Industries")\n\t)\n')

    # Embed every used symbol so the schematic renders without library resolution
    lib_symbols_text, missing = embed_all_symbols(parts)
    lines.append(lib_symbols_text)

    # Place parts: deterministic shelf-packed auto-layout on the A4 sheet
    # (functional groups stay together, nothing overflows the paper, no overlaps).
    layout = auto_layout(parts)
    for ref, lib, sym, p in parts:
        x, y, rot = layout[ref]
        p["x"], p["y"], p["rot"] = x, y, rot
        pins = parse_pins(lib, sym)
        lines.append('\t(symbol (lib_id "%s:%s")\n'
                     '\t\t(at %s %s %d)\n'
                     '\t\t(unit 1)\n'
                     '\t\t(uuid "%s")\n'
                     '\t\t(property "Reference" "%s" (at %s %s 0) (effects (font (size 1.27 1.27))))\n'
                     '\t\t(property "Value" "%s" (at %s %s 0) (effects (font (size 1.27 1.27))))\n'
                     '\t\t(property "Footprint" "" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                     '\t\t(property "Datasheet" "" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
                     % (lib, sym, mm(x), mm(y), rot, uid(), ref, mm(x), mm(y - 1.5),
                        p["value"], mm(x), mm(y - 3.0), mm(x), mm(y), mm(x), mm(y)))
        for pad in sorted(pins.keys(), key=lambda k: int(k) if k.isdigit() else k):
            lines.append('\t\t(pin "%s" (uuid "%s"))\n' % (pad, uid()))
        lines.append('\t)\n')

    # Build net -> [(ref, pad)]
    net_pins = {}
    for ref, lib, sym, p in parts:
        for pad, net in p["nets"].items():
            net_pins.setdefault(net, []).append((ref, str(pad)))

    # Wire stubs + net labels: each pin gets a short stub along its exit
    # direction with a label at the end; nets connect by name.  This is the
    # standard idiom for netlist-generated schematics and keeps ERC clean
    # (no dangling wires, no off-grid endpoints, no label collisions).
    drawn = 0

    def exit_vec(ref, pad):
        """Stub direction = AWAY from the symbol body, in file coords (y-down).

        The pin line runs from the connection point TOWARD the body in
        direction (cos ang, sin ang) (y-up library coords, rotated by the
        symbol rotation).  In y-down file coords that direction is
        rotate(rot) @ (cos ang, -sin ang); the stub extends opposite.
        """
        lib, sym = SYM[D.P[ref]["fp"]]
        pins = parse_pins(lib, sym)
        ang = pins.get(str(pad), (0, 0, 0))[2]
        a = math.radians(D.P[ref]["rot"])
        ca, sa = math.cos(a), math.sin(a)
        # pin-line direction in file coords, y-up -> y-down:
        lx = math.cos(math.radians(ang)) * ca - math.sin(math.radians(ang)) * sa
        ly = -(math.cos(math.radians(ang)) * sa + math.sin(math.radians(ang)) * ca)
        dx, dy = -lx, -ly
        if abs(dx) < 0.01 and abs(dy) < 0.01:
            return (1.0, 0.0)
        return (dx, dy)

    STUB = 2.54
    for net, pins in sorted(net_pins.items()):
        if net.startswith("NC"):
            continue
        is_power = net.startswith(("GND", "3V3", "5V", "V24"))
        for ref, pad in pins:
            x, y = pin_xy(ref, pad, D.P[ref]["x"], D.P[ref]["y"], D.P[ref]["rot"])
            ex, ey = exit_vec(ref, pad)
            sx, sy = x + ex * STUB, y + ey * STUB
            lines.append('\t(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))\n'
                         % (mm(x), mm(y), mm(sx), mm(sy), uid()))
            drawn += 1
            if is_power:
                lines.append('\t(global_label "%s" (shape %s) (at %s %s 0) (uuid "%s") (effects (font (size 1.27 1.27))))\n'
                             % (net, "input" if net in ("5V", "V24") else "output",
                                mm(sx), mm(sy), uid()))
            else:
                lines.append('\t(label "%s" (at %s %s 0) (uuid "%s") (effects (font (size 1.27 1.27))))\n'
                             % (net, mm(sx), mm(sy), uid()))

    # No-connect markers on pins the design intentionally leaves unused (no
    # net, or an NC* net): without them ERC reports pin_not_connected.
    for ref, lib, sym, p in parts:
        pins = parse_pins(lib, sym)
        netted = {str(k): v for k, v in p["nets"].items()}
        for pad in pins:
            net = netted.get(pad)
            if net is not None and not net.startswith("NC"):
                continue
            x, y = pin_xy(ref, pad, p["x"], p["y"], p["rot"])
            lines.append('\t(no_connect (at %s %s) (uuid "%s"))\n' % (mm(x), mm(y), uid()))

    # Kairo custom symbol library (XIAO) + project-local sym-lib-table, so the
    # 'Kairo' library is registered (else ERC warns lib_symbol_issues) and the
    # schematic resolves on any machine without hand-configured libraries.
    sym = xiao_symbol_text().strip()
    sym = re.sub(r'^\t+', '', sym, flags=re.M)
    sym = sym.replace('(symbol "Kairo:XIAO-ESP32-S3"', '(symbol "XIAO-ESP32-S3"', 1)
    with open(os.path.join(HERE, "Kairo.kicad_sym"), "w") as f:
        f.write('(kicad_symbol_lib (version 20250114) (generator "kicad_symbol_editor") (generator_version "1.0")\n'
                + sym + '\n)\n')
    slt = os.path.join(HERE, "sym-lib-table")
    if not os.path.exists(slt):
        with open(slt, "w") as f:
            f.write('(sym_lib_table (version 1.2)\n'
                    '\t(lib (name "Kairo") (type "KiCad") (uri "${KIPRJMOD}/Kairo.kicad_sym") (options "") (descr "Kairo custom symbols"))\n)\n')

    lines.append('\t(sheet_instances (path "/" (page "1")))\n')
    lines.append(')\n')

    with open(OUT, "w") as f:
        f.write("".join(lines))
    print("wrote %s | symbols %d | nets %d | wires %d" % (os.path.basename(OUT), len(parts), len(net_pins), drawn))


if __name__ == "__main__":
    main()
