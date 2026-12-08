#!/usr/bin/env python3
"""Probe official KiCad libs for the geometry we need. Run from anywhere."""
import os, re, sys

LIB = os.path.expanduser("~/Library/Application Support/kicad")

def ssexpr_split(text):
    """Crude but sufficient: find all (footprint ... ) and (symbol ... ) blocks at top level
    and return their raw text with balanced parens."""
    blocks = []
    depth = 0
    start = None
    i = 0
    while i < len(text):
        c = text[i]
        if c == '(':
            if depth == 0:
                start = i
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0 and start is not None:
                blocks.append(text[start:i+1])
                start = None
        i += 1
    return blocks

def pads_in_fp(text):
    out = []
    for m in re.finditer(r'\(pad "([^"]+)" ([^)]*)\((?:at ([\d.eE+-]+) ([\d.eE+-]+)(?: ([\d.eE+-]+)?)?)', text):
        num, typ, x, y, a = m.groups()
        out.append((num, typ, float(x or 0), float(y or 0), float(a or 0)))
    return out

def sym_pins(text):
    """Return {pin_number: (name, (x, y), rotation)} from a symbol block list."""
    pins = {}
    for m in re.finditer(r'\(pin ([\w]+) (num "(\d+)" name "([^"]*)" at ([\d.eE+-]+) ([\d.eE+-]+) (len [\d.eE+-]+) (rotate \([^\)]*\))? (angle [\d.]+))', text):
        kind, num, name, x, y = m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        pins[num] = (name, (float(x), float(y)))
    if not pins:
        # try alternative pin format
        for m in re.finditer(r'\(pin ([\w]+)\s+num "(\d+)"\s+name "([^"]*)"\s+at \(([\d.eE+-]+) ([\d.eE+-]+)\)', text):
            kind, num, name, x, y = m.groups()
            pins[num] = (name, (float(x), float(y)))
    return pins

FP = os.path.join(LIB, "kicad-footprints")
SY = os.path.join(LIB, "kicad-symbols")

def read(p):
    with open(p) as f:
        return f.read()

print("=== ESP32-WROOM-32 footprint pads ===")
t = read(os.path.join(FP, "RF_Module.pretty", "ESP32-WROOM-32.kicad_mod"))
for p in sorted(pads_in_fp(t), key=lambda z: (z[1], z[2], z[3])):
    print(f"  pad {p[0]:>4} {p[1]:4} at ({p[2]:8.3f}, {p[3]:8.3f}) rot {p[4]}")
m = re.search(r'\(attr ([^\n]+)\n', t)
print("  attr:", m.group(1) if m else "?")

print("\n=== USB-C GCT footprints available ===")
for f in os.listdir(os.path.join(FP, "Connector_USB.pretty")):
    if "USB_C_Receptacle_GCT" in f:
        print("  ", f)

print("\n=== QFN-24 4x4 footprints ===")
for f in sorted(os.listdir(os.path.join(FP, "Package_QFN.pretty"))):
    if re.match(r"QFN-24L_4x4mm", f) and "Hand" not in f:
        print("  ", f)

print("\n=== LED 3535 ===")
for f in os.listdir(os.path.join(FP, "LED_SMD.pretty")):
    if "3535" in f:
        print("  ", f)

print("\n=== button SPST SMD candidates ===")
for f in sorted(os.listdir(os.path.join(FP, "Button_Switch_SMD.pretty"))):
    if re.match(r"SW_SPST_", f) and "THT" not in f:
        print("  ", f)
    if len([1 for x in sorted(os.listdir(os.path.join(FP, "Button_Switch_SMD.pretty"))) if re.match(r"SW_SPST_", x) and "THT" not in x]) > 12:
        break

print("\n=== symbols: does Connector:USB_C_Receptacle_Generic exist? ===")
conn = os.path.join(SY, "Connector.kicad_symdir")
if os.path.isdir(conn):
    hits = [f for f in os.listdir(conn) if "USB_C" in f]
    print("  ", hits[:12])
else:
    print("   no Connector.kicad_symdir;", [f for f in os.listdir(SY) if "onnect" in f])

print("\n=== Power LDO symbols ===")
pows = [f for f in os.listdir(SY) if "ower" in f or "Management" in f]
print("  ", pows)

print("\n=== pin geometry: Device R, C, LED, SW_Push, Q_NMOS_GDS ===")
for lib, name in [("Device", "R"), ("Device", "C"), ("Device", "LED"),
                  ("Device", "SW_Push"), ("Transistor_FET", "Q_NMOS_GDS")]:
    p = os.path.join(SY, lib + ".kicad_symdir", name + ".kicad_sym")
    if not os.path.exists(p):
        print(f"  {lib}:{name} MISSING"); continue
    t = read(p)
    pins = sym_pins(t)
    print(f"  {lib}:{name}:")
    for num in sorted(pins, key=lambda z: int(z) if z.isdigit() else 99):
        n, (x, y) = pins[num]
        print(f"    pin {num:>2} '{n}' at ({x}, {y})")
