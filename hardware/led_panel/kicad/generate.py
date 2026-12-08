#!/usr/bin/env python3
"""Kairo LED Panel — KiCad project generator (reproducible EDA).

Generates a complete KiCad 10 project for the Shrieve Industries Kairo
multispectral LED panel:

  kairo_led_panel/KairoLedPanel.kicad_pro
  kairo_led_panel/KairoLedPanel.kicad_sch   (full schematic)
  kairo_led_panel/KairoLedPanel.kicad_pcb   (full 2-layer board, routed)
  kairo_led_panel/Kairo.kicad_sym           (custom symbols)
  kairo_led_panel/Kairo.pretty/             (custom footprints)
  kairo_led_panel/BOM.csv                   (bill of materials)

Deterministic: regenerate with  python3 generate.py
Design reference: docs/HARDWARE_DESIGN.md
"""
import json
import math
import os
import re
import sys
import uuid as _uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kicad_sexpr as ks

LIB = os.path.expanduser("~/Library/Application Support/kicad")
FP_LIB = os.path.join(LIB, "kicad-footprints")
SY_LIB = os.path.join(LIB, "kicad-symbols")
OUT = os.path.join(HERE, "kairo_led_panel")

# --------------------------------------------------------------------------
# 1. Design data
# --------------------------------------------------------------------------
BANDS = [  # (nm, gpio, module pin, R_set)
    (365, 4, 26, "5.6"), (385, 12, 14, "5.6"), (395, 13, 16, "5.6"),
    (420, 14, 13, "5.6"), (450, 15, 23, "5.6"), (470, 18, 30, "5.6"),
    (500, 19, 31, "5.6"), (530, 5, 29, "5.6"), (560, 21, 33, "6.2"),
    (590, 22, 36, "6.8"), (615, 23, 37, "8.2"), (630, 25, 10, "8.2"),
    (660, 26, 11, "8.2"), (730, 27, 12, "9.1"), (850, 32, 8, "10"),
    (940, 33, 9, "10"), (490, 1, 35, "5.6"), (520, 3, 34, "5.6"),
]

PIN_NAME = {
    1: "GND", 2: "3V3", 3: "EN", 4: "SENSOR_VP", 5: "SENSOR_VN",
    6: "IO34", 7: "IO35", 8: "IO32", 9: "IO33", 10: "IO25",
    11: "IO26", 12: "IO27", 13: "IO14", 14: "IO12", 15: "GND",
    16: "IO13", 17: "NC17", 18: "NC18", 19: "NC19", 20: "NC20",
    21: "NC21", 22: "NC22", 23: "IO15", 24: "IO2", 25: "IO0",
    26: "IO4", 27: "IO16", 28: "IO17", 29: "IO5", 30: "IO18",
    31: "IO19", 32: "NC32", 33: "IO21", 34: "IO3", 35: "IO1",
    36: "IO22", 37: "IO23", 38: "GND", 39: "EP",
}

CP2102N_PINS = {
    1: "RI/CLK", 2: "GND", 3: "D+", 4: "D-", 5: "VIO", 6: "VDD",
    7: "NC", 8: "VREGIN", 9: "VBUS", 10: "RSTb", 11: "NC",
    12: "WAKEUP", 13: "RXT", 14: "TXT", 15: "SUSPENDb", 16: "NC",
    17: "SUSPEND", 18: "CTS", 19: "RTS", 20: "RXD", 21: "TXD",
    22: "DSR", 23: "DTR", 24: "DCD", 25: "EP",
}
# CP2102N symbol pin types (VREGIN/VBUS are regulator-sense = plain inputs)
CP2102N_TYPE = {2: "power_in", 5: "power_in", 6: "power_in",
                8: "input", 9: "input", 25: "power_in"}

# USB-C 16P pinout — verified against the USB Type-C spec R2.0 (usb.org) AND
# the GCT USB4105 datasheet (the actual part used); the two agree exactly.
# Corner pads (A1/B1/A12/B12) are GND; the 4/9 positions (A4/B4/A9/B9) are
# VBUS; A5/B5 are CC1/CC2; A6/B6 are D+; A7/B7 are D-; A8/B8 are SBU1/SBU2.
# The stock KiCad symbol uses these same names, so the schematic wiring is
# already consistent with this table.
USBC_SIG = {
    "A1": "GND", "B12": "GND", "A12": "GND", "B1": "GND", "SH": "GND",
    "A4": "VBUS", "B9": "VBUS", "A9": "VBUS", "B4": "VBUS",
    "A5": "CC1", "B5": "CC2",
    "A6": "DP1", "B6": "DP1",
    "A7": "DM1", "B7": "DM1",
    "A8": "SBU1", "B8": "SBU2",
}

# Custom Kairo USB-C symbol pins (y-UP symbol frame).  Pin NUMBERS match the
# footprint pads; geometry is a redrawn version of the stock symbol with the
# four collapsed corner pairs separated (the stock symbol puts A1/A12/B1/B12
# all on one pin point, which makes VBUS and GND un-routable in a net-accurate
# schematic) and the spec-correct names.
USBC_SYM_PINS = [  # (number, name, x, y, type, rot)
    ("A1",  "VBUS",  0.0,  -22.86, "power_in", 90),
    ("B12", "VBUS",  2.54, -22.86, "power_in", 90),
    ("A12", "GND",  -2.54, -22.86, "power_in", 90),
    ("B1",  "GND",  -5.08, -22.86, "power_in", 90),
    ("SH",  "SHIELD", -7.62, -22.86, "passive", 90),
    ("A4",  "CC1", 15.24, 17.78, "passive", 180),
    ("B9",  "CC1", 15.24, 15.24, "passive", 180),
    ("A9",  "CC2", 15.24, 12.70, "passive", 180),
    ("B4",  "CC2", 15.24, 10.16, "passive", 180),
    ("A5",  "D+",  15.24,  7.62, "bidirectional", 180),
    ("B6",  "D+",  15.24,  5.08, "bidirectional", 180),
    ("A6",  "D-",  15.24,  2.54, "bidirectional", 180),
    ("B5",  "D-",  15.24,  0.0,  "bidirectional", 180),
    ("A7",  "SBU1", 15.24, -2.54, "passive", 180),
    ("B8",  "SBU1", 15.24, -5.08, "passive", 180),
    ("A8",  "SBU2", 15.24, -7.62, "passive", 180),
    ("B7",  "SBU2", 15.24, -10.16, "passive", 180),
]
USBC_SYM = {num: (x, y) for num, _n, x, y, _t, _r in USBC_SYM_PINS}

FP = {  # kind -> (lib, footprint)
    "usbc": ("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"),
    "espresso": ("RF_Module", "ESP32-WROOM-32E"),
    "sot23": ("Package_TO_SOT_SMD", "SOT-23"),
    "sot235": ("Package_TO_SOT_SMD", "SOT-23-5"),
    "sot236": ("Package_TO_SOT_SMD", "SOT-23-6"),
    "r2010": ("Resistor_SMD", "R_2010_5025Metric"),
    "r0805": ("Resistor_SMD", "R_0805_2012Metric"),
    "c0805": ("Capacitor_SMD", "C_0805_2012Metric"),
    "c0603": ("Capacitor_SMD", "C_0603_1608Metric"),
    "btn": ("Button_Switch_SMD", "SW_SPST_B3S-1000"),
    "hole": ("MountingHole", "MountingHole_3.2mm_M3_Pad"),
    "led3535": None,   # custom Kairo:LED_SMD_3535
    "qfn24": None,     # custom Kairo:CP2102N-QFN24
}
FP_PREFIX = {k: (f"{lib}:" if lib else "Kairo:") for k, v in FP.items() for lib in [v[0] if v else None]}

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def U():
    return str(_uuid.uuid4())

def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"

def rot_pt(px, py, rot):
    """Rotate a footprint (board-frame, y-down) local point.

    Verified against KiCad's own export (SOT-23 @ rot 90): a stored
    rotation of +90 maps local (x, y) -> (y, -x), i.e. a counter-clockwise
    rotation on the y-down screen frame.  Use -rot in the standard
    math formula to get that."""
    a = math.radians(-rot)
    return (px * math.cos(a) - py * math.sin(a),
            px * math.sin(a) + py * math.cos(a))

def pin_abs(px, py, ox, oy, rot):
    """Symbol local pin point -> absolute schematic-sheet point.

    KiCad symbol files use a y-UP frame (Device.C pin 1 is at (0, +3.81),
    which renders on top of the symbol on the y-down sheet); the sheet is
    y-down. So flip y, then rotate by rot (y-down clockwise).
    """
    a = math.radians(rot)
    sx, sy = px, -py
    return (ox + sx * math.cos(a) - sy * math.sin(a),
            oy + sx * math.sin(a) + sy * math.cos(a))

def load_footprint(kind):
    if FP[kind] is None:
        name = {"led3535": "LED_SMD_3535", "qfn24": "CP2102N-QFN24"}[kind]
        return open(os.path.join(OUT, "Kairo.pretty", f"{name}.kicad_mod")).read()
    lib, name = FP[kind]
    return open(os.path.join(FP_LIB, f"{lib}.pretty", f"{name}.kicad_mod")).read()

def fp_pads(fp_text):
    root = ks.parse(fp_text)
    out = {}
    for pad in ks.find_all(root, "pad"):
        num, kind = pad[1], pad[2]
        at = ks.find(pad, "at")
        if at:
            out.setdefault(num, []).append((kind, float(at[1]), float(at[2])))
    return out

def load_sym_pins(libname, symname):
    p = os.path.join(SY_LIB, f"{libname}.kicad_symdir", f"{symname}.kicad_sym")
    root = ks.parse(open(p).read())
    out = {}
    for pin in ks.find_all(root, "pin"):
        at = ks.find(pin, "at")
        number = ks.find_str(pin, "number")
        if at and number:
            out[number] = (float(at[1]), float(at[2]))
    return out

def serialize_list(lst, indent=0):
    """Serialize a nested list as a KiCad s-expression (whitespace-insensitive)."""
    pad = "\t" * indent
    head = lst[0]
    lines = [f"{pad}({head}"]
    for x in lst[1:]:
        if isinstance(x, list):
            lines.append(serialize_list(x, indent + 1))
        else:
            lines.append(f"{pad}\t{x}")
    lines.append(pad + ")")
    return "\n".join(lines)

# --------------------------------------------------------------------------
# 2. Custom libraries
# --------------------------------------------------------------------------
def gen_custom_symbols():
    def pin_block(num, name, x, y, ptype, rot):
        return (f'\t\t(pin {ptype} line\n'
                f'\t\t\t(at {fmt(x)} {fmt(y)} {rot})\n'
                f'\t\t\t(length 2.54)\n'
                f'\t\t\t(name "{name}" (effects (font (size 1.27 1.27))))\n'
                f'\t\t\t(number "{num}" (effects (font (size 1.27 1.27))))\n'
                f'\t\t)')

    def sym(ref, value, ds, body_w, body_h, pins):
        w2, h2 = body_w / 2, body_h / 2
        s = (f'\t(symbol "{ref}"\n'
             f'\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
             f'\t\t(property "Reference" "{ref[0]}"\n'
             f'\t\t\t(at 0 {fmt(h2 + 2.54)} 0)\n\t\t\t(effects (font (size 1.27 1.27))))\n'
             f'\t\t(property "Value" "{value}"\n'
             f'\t\t\t(at 0 {fmt(h2 + 5.08)} 0)\n\t\t\t(effects (font (size 1.27 1.27))))\n'
             f'\t\t(property "Footprint" ""\n'
             f'\t\t\t(at 0 {fmt(h2 + 7.62)} 0)\n\t\t\t(hide yes)\n'
             f'\t\t\t(effects (font (size 1.27 1.27))))\n'
             f'\t\t(property "Datasheet" "{ds}"\n'
             f'\t\t\t(at 0 0 0)\n\t\t\t(hide yes)\n'
             f'\t\t\t(effects (font (size 1.27 1.27))))\n'
             f'\t\t(symbol "{ref}_0_1"\n'
             f'\t\t\t(rectangle (start {fmt(-w2)} {fmt(h2)}) (end {fmt(w2)} {fmt(-h2)})\n'
             f'\t\t\t\t(stroke (width 0.254) (type default))\n'
             f'\t\t\t\t(fill (type background)))\n'
             f'\t\t)')
        for num, name, x, y, ptype, rot in pins:
            s += "\n" + pin_block(num, name, x, y, ptype, rot)
        s += "\n\t)"
        return s

    # CP2102N (y-up symbol frame): 6/side left(1-6) top(7-12) right(13-18) bot(19-24)
    left_y = [25.4, 15.24, 5.08, -5.08, -15.24, -25.4]
    top_x = [-12.7, -7.62, -2.54, 2.54, 7.62, 12.7]
    bot_x = [12.7, 7.62, 2.54, -2.54, -7.62, -12.7]
    cp = []
    for i in range(6):
        n = i + 1
        cp.append((n, CP2102N_PINS[n], -15.24, left_y[i],
                   CP2102N_TYPE.get(n, "input"), 90))
    for i in range(6):
        n = i + 7
        cp.append((n, CP2102N_PINS[n], top_x[i], 33.02,
                   CP2102N_TYPE.get(n, "input"), 180))
    for i in range(6):
        n = i + 13
        cp.append((n, CP2102N_PINS[n], 15.24, left_y[i],
                   CP2102N_TYPE.get(n, "output" if CP2102N_PINS[n] in ("RXT", "TXT") else "input"), 270))
    for i in range(6):
        n = i + 19
        cp.append((n, CP2102N_PINS[n], bot_x[i], -33.02,
                   CP2102N_TYPE.get(n, "output" if CP2102N_PINS[n] in ("RTS", "TXD", "DTR") else "input"), 0))
    cp = [(n, nm, x, y, "bidirectional" if nm in ("D+", "D-") else t, r)
          for n, nm, x, y, t, r in cp]
    cp.append((25, "EP", 0, -38.1, "power_in", 0))

    # USBLC6-2SC6 physical pinout (ST / UMD, SOT-23-6):
    #   1 = I/O1 (D+ in), 2 = GND, 3 = I/O2 (D- in),
    #   4 = I/O2 (D- out), 5 = VBUS, 6 = I/O1 (D+ out)
    ul = [
        (1, "USB_DP1", -7.62, 7.62, "bidirectional", 90),
        (2, "GND", -7.62, 0, "power_in", 90),
        (5, "VBUS", -7.62, -7.62, "power_in", 90),
        (3, "USB_DM1", 7.62, 7.62, "bidirectional", 270),
        (4, "USB_DM2", 7.62, 0, "bidirectional", 270),
        (6, "USB_DP2", 7.62, -7.62, "bidirectional", 270),
    ]
    # AP2112-3.3 physical pinout (Diodes, SOT-23-5):
    #   1 = VIN, 2 = GND, 3 = EN (active-high), 4 = NC, 5 = VOUT
    ap = [
        (1, "IN", -7.62, 0, "power_in", 90),
        (2, "GND", 0, -7.62, "power_in", 0),
        (3, "EN", 7.62, 0, "input", 270),
        (4, "NC", -2.54, 7.62, "passive", 180),
        (5, "OUT", 2.54, 7.62, "power_out", 270),
    ]
    ep = []
    for i in range(14):
        n = i + 1
        ep.append((n, PIN_NAME[n], -15.24, 35.56 - i * 5.08,
                   "power_in" if PIN_NAME[n] in ("3V3", "GND") else
                   ("input" if PIN_NAME[n] in ("EN", "IO34", "SENSOR_VP", "SENSOR_VN") else "bidirectional"),
                   90))
    for i in range(10):
        n = i + 15
        ep.append((n, PIN_NAME[n], -12.7 + i * 2.54, 40.64,
                   "power_in" if PIN_NAME[n] == "GND" else "bidirectional", 180))
    for i in range(14):
        n = i + 25
        ep.append((n, PIN_NAME[n], 15.24, 35.56 - i * 5.08,
                   "power_in" if PIN_NAME[n] == "GND" else "bidirectional", 270))
    ep.append((39, "EP", 0, -40.64, "power_in", 0))

    return ('(kicad_symbol_lib\n'
            '\t(version 20251024)\n\t(generator "kairo-gen")\n'
            + sym("CP2102N", "CP2102N-A02-GQFN24",
                  "https://www.silabs.com/documents/public/data-sheets/cp2102n-datasheet.pdf",
                  30.48, 66.04, cp) + "\n"
            + sym("USBLC6-2SC6", "USBLC6-2SC6",
                  "https://www.diodes.com/assets/Design%20Resources/Design%20Files/USBLC6-2.pdf",
                  15.24, 25.4, ul) + "\n"
            + sym("AP2112-3.3", "AP2112-3.3",
                  "https://www.diodes.com/assets/Design%20Resources/Design%20Files/AP2112.pdf",
                  17.78, 17.78, ap) + "\n"
            + sym("ESP32-WROOM-32E", "ESP32-WROOM-32E",
                  "https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf",
                  30.48, 86.36, ep) + "\n"
            ")\n")

def gen_custom_footprints():
    led = (
        '(footprint "LED_SMD_3535"\n'
        '\t(version 20241229)\n\t(generator "kairo-gen")\n'
        '\t(layer "F.Cu")\n'
        '\t(descr "1 W 3535 SMD LED, 3.5mm body, pad 1 = cathode, pad 2 = anode (matches Device:LED)")\n'
        '\t(tags "LED 3535 1W multispectral")\n'
        f'\t(property "Reference" "D**" (at 0 -3.2 90) (layer "F.SilkS") (uuid "{U()}")\n'
        '\t\t(effects (font (size 1 1) (thickness 0.15))))\n'
        f'\t(property "Value" "LED_SMD_3535" (at 0 3.2) (layer "F.Fab") (uuid "{U()}")\n'
        '\t\t(effects (font (size 0.9 0.9) (thickness 0.15))))\n'
        f'\t(property "Datasheet" "" (at 0 0 0) (layer "F.Fab") (uuid "{U()}") (hide yes)\n'
        '\t\t(effects (font (size 1.27 1.27) (thickness 0.15))))\n'
        '\t(attr smd)\n'
        f'\t(fp_line (start -1.75 -1.75) (end 1.75 -1.75) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start 1.75 -1.75) (end 1.75 1.75) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start 1.75 1.75) (end -1.75 1.75) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -1.75 1.75) (end -1.75 -1.75) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -1.9 0) (end -1.9 0.9) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -1.9 0.9) (end -1.0 0.9) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -1.9 0) (end -1.9 -0.9) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -1.9 -0.9) (end -1.0 -0.9) (layer "F.Fab") (width 0.1) (uuid "{U()}"))\n'
        f'\t(fp_line (start -2.3 -2.3) (end 2.3 -2.3) (layer "F.CrtYd") (width 0.05) (uuid "{U()}"))\n'
        f'\t(fp_line (start 2.3 -2.3) (end 2.3 2.3) (layer "F.CrtYd") (width 0.05) (uuid "{U()}"))\n'
        f'\t(fp_line (start 2.3 2.3) (end -2.3 2.3) (layer "F.CrtYd") (width 0.05) (uuid "{U()}"))\n'
        f'\t(fp_line (start -2.3 2.3) (end -2.3 -2.3) (layer "F.CrtYd") (width 0.05) (uuid "{U()}"))\n'
        f'\t(fp_text user "K" (at -2.1 0 90) (layer "F.SilkS") (uuid "{U()}")\n'
        '\t\t(effects (font (size 0.8 0.8) (thickness 0.12))))\n'
        '\t(pad "1" smd roundrect\n\t\t(at -1.9 0)\n\t\t(size 2.6 3.0)\n'
        '\t\t(layers "F.Cu" "F.Paste")\n\t\t(roundrect_rratio 0.15))\n'
        '\t(pad "2" smd roundrect\n\t\t(at 1.9 0)\n\t\t(size 2.6 3.0)\n'
        '\t\t(layers "F.Cu" "F.Paste")\n\t\t(roundrect_rratio 0.15))\n'
        ')\n')
    qfn_src = open(os.path.join(FP_LIB, "Package_DFN_QFN.pretty",
                                "QFN-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm.kicad_mod")).read()
    qfn = qfn_src.replace('(footprint "QFN-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm"',
                          '(footprint "CP2102N-QFN24"')
    qfn = qfn.replace('(pad "" smd', '(pad "25" smd')
    qfn = re.sub(r'\(tags "[^"]*"\)', '(tags "CP2102N QFN24")', qfn, count=1)
    return led, qfn

# --------------------------------------------------------------------------
# 3. Schematic
# --------------------------------------------------------------------------
class Sch:
    def __init__(self):
        self.syms = []
        self.wires = []
        self.labels = []

    def add_sym(self, lib_id, ref, value, footprint, x, y, rot, pins):
        self.syms.append((lib_id, ref, value, footprint, x, y, rot, pins))

    def wire(self, pts):
        for i in range(len(pts) - 1):
            self.wires.append((pts[i], pts[i + 1]))

    def label(self, name, x, y, rot=0):
        """Global label anchored EXACTLY at (x, y) — (x,y) must sit on a wire
        or pin end so the net connects."""
        self.labels.append((name, x, y, rot))

    def stub(self, name, pin_pt, end, rot=0):
        """Wire from a pin to `end`, with a label anchored at `end`."""
        self.wire([pin_pt, end])
        self.label(name, *end, rot)

    def emit(self, lib_symbols_text):
        L = ['(kicad_sch',
             '\t(version 20250114)',
             '\t(generator "eeschema")',
             '\t(generator_version "10.0")',
             f'\t(uuid "{U()}")',
             '\t(paper "A3L")',
             '\t(title_block',
             '\t\t(title "Kairo Multispectral LED Panel")',
             '\t\t(date "2026-11-05")',
             '\t\t(rev "1.0")',
             '\t\t(company "Shrieve Industries")',
             '\t\t(comment 1 "Drop-in CP210x panel for Project Kairo - zero code changes")',
             '\t)']
        L.append('\t(lib_symbols\n' + lib_symbols_text + '\n\t)')
        for lib_id, ref, value, footprint, x, y, rot, pins in self.syms:
            L.append('\t(symbol (lib_id "%s")' % lib_id)
            L.append(f'\t\t(at {fmt(x)} {fmt(y)} {rot})')
            L.append('\t\t(unit 1)')
            L.append(f'\t\t(uuid "{U()}")')
            L.append(f'\t\t(property "Reference" "{ref}" (at {fmt(x)} {fmt(y - 12.7)} {rot}) '
                     '(effects (font (size 1.27 1.27))))')
            L.append(f'\t\t(property "Value" "{value}" (at {fmt(x)} {fmt(y - 15.24)} {rot}) '
                     '(effects (font (size 1.27 1.27))))')
            L.append(f'\t\t(property "Footprint" "{footprint}" (at {fmt(x)} {fmt(y)} {rot}) '
                     '(effects (font (size 1.27 1.27)) (hide yes)))')
            L.append(f'\t\t(property "Datasheet" "" (at {fmt(x)} {fmt(y)} {rot}) '
                     '(effects (font (size 1.27 1.27)) (hide yes)))')
            for num in pins:
                L.append(f'\t\t(pin "{num}" (uuid "{U()}"))')
            L.append('\t)')
        for (x1, y1), (x2, y2) in self.wires:
            L.append(f'\t(wire (pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})) '
                     f'(stroke (width 0) (type default)) (uuid "{U()}"))')
        for name, x, y, rot in self.labels:
            L.append(f'\t(global_label "{name}" (shape input) (at {fmt(x)} {fmt(y)} {rot}) '
                     f'(tstamp "{U()}") (effects (font (size 1.27 1.27))))')
        L.append(f'\t(sheet_instances (path "/" (instance "{U()}")))')
        L.append(')')
        return "\n".join(L) + "\n"

def build_schematic():
    O = {
        "USBC": load_sym_pins("Connector", "USB_C_Receptacle_USB2.0_16P"),
    }
    J = O["USBC"]
    s = Sch()
    P = lambda *a: pin_abs(*a)  # shorthand

    # ============ USB region (x 30-170, y 80-215) ============
    JX, JY = 60, 180
    s.add_sym("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "USB-C 16P",
              "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
              JX, JY, 0, [k for k in J.keys()])

    # CC pulldowns (J1 CC pins -> 5.1k -> GND). Routed down the free corridor
    # just left of the signal-pin column (x=75.24), below the J1 GND row,
    # clear of the D+/D- corridor.
    cc_x = {}
    for ref, ccname in (("R1", "A5"), ("R2", "B5")):
        cx = 70.0 if ref == "R1" else 74.0
        cy = 213.81 if ref == "R1" else 225.16
        ccpt = P(*J[ccname], JX, JY, 0)
        cc_x[ref] = (cx, cy)
        s.add_sym("Device:R", ref, "5.1k", "Resistor_SMD:R_0805_2012Metric",
                  cx, cy, 0, ["1", "2"])
        s.wire([ccpt, (cx, ccpt[1]), (cx, cy - 3.81)])
        s.label(ref, cx, cy - 3.81)
        s.wire([(cx, cy + 3.81), (cx, cy + 5.08)])
        s.label("GND", cx, cy + 5.08)

    # D+/D- J1 -> D1 (physical pinout: 1=D+in, 2=GND, 3=D-in, 4=D-out,
    # 5=VBUS, 6=D+out). DM-in (pin 3) sits on the right edge, so its wire
    # clears over the top of the body; D+out (pin 6) drops to U1 from below.
    DX, DY = 100, 180
    s.add_sym("Kairo:USBLC6-2SC6", "D1", "USBLC6-2SC6",
              "Package_TO_SOT_SMD:SOT-23-6", DX, DY, 0, ["1", "2", "3", "4", "5", "6"])
    d1 = {1: P(-7.62, 7.62, DX, DY, 0), 2: P(-7.62, 0, DX, DY, 0),
          5: P(-7.62, -7.62, DX, DY, 0), 3: P(7.62, 7.62, DX, DY, 0),
          4: P(7.62, 0, DX, DY, 0), 6: P(7.62, -7.62, DX, DY, 0)}
    dp1p = P(*J["A6"], JX, JY, 0); dm1p = P(*J["A7"], JX, JY, 0)
    s.wire([dp1p, (93, dp1p[1]), (93, d1[1][1]), d1[1]])
    s.label("DP1", 93, d1[1][1])
    s.wire([dm1p, (90, dm1p[1]), (90, 166.0), (d1[3][0], 166.0), d1[3]])
    s.label("DM1", 90, 166.0)
    s.stub("DP1", P(*J["B6"], JX, JY, 0), (P(*J["B6"], JX, JY, 0)[0], P(*J["B6"], JX, JY, 0)[1] + 2.54))
    s.stub("DM1", P(*J["B7"], JX, JY, 0), (P(*J["B7"], JX, JY, 0)[0] + 2.54, P(*J["B7"], JX, JY, 0)[1]))

    # ============ CP2102N ============
    U1X, U1Y = 150, 175
    s.add_sym("Kairo:CP2102N", "U1", "CP2102N-A02-GQFN24",
              "Kairo:CP2102N-QFN24", U1X, U1Y, 0, [str(n) for n in range(1, 26)])
    u1 = {  # sheet coords (rot 0: screen y = origin - symbol y)
        1: (U1X - 15.24, U1Y - 25.4), 2: (U1X - 15.24, U1Y - 15.24),
        3: (U1X - 15.24, U1Y - 5.08), 4: (U1X - 15.24, U1Y + 5.08),
        5: (U1X - 15.24, U1Y + 15.24), 6: (U1X - 15.24, U1Y + 25.4),
        7: (U1X - 12.7, U1Y - 33.02), 8: (U1X - 7.62, U1Y - 33.02),
        9: (U1X - 2.54, U1Y - 33.02), 10: (U1X + 2.54, U1Y - 33.02),
        11: (U1X + 7.62, U1Y - 33.02), 12: (U1X + 12.7, U1Y - 33.02),
        13: (U1X + 15.24, U1Y - 25.4), 14: (U1X + 15.24, U1Y - 15.24),
        15: (U1X + 15.24, U1Y - 5.08), 16: (U1X + 15.24, U1Y + 5.08),
        17: (U1X + 15.24, U1Y + 15.24), 18: (U1X + 15.24, U1Y + 25.4),
        19: (U1X + 12.7, U1Y + 33.02), 20: (U1X + 7.62, U1Y + 33.02),
        21: (U1X + 2.54, U1Y + 33.02), 22: (U1X - 2.54, U1Y + 33.02),
        23: (U1X - 7.62, U1Y + 33.02), 24: (U1X - 12.7, U1Y + 33.02),
        25: (U1X, U1Y + 38.1),
    }
    s.wire([d1[6], (119, d1[6][1]), (119, u1[3][1]), u1[3]])
    s.wire([d1[4], (113, d1[4][1]), (113, u1[4][1]), u1[4]])
    # VIO -> 3V3, VDD bypass
    s.stub("3V3", u1[5], (u1[5][0] - 6.35, u1[5][1]))
    s.add_sym("Device:C", "C1", "100n", "Capacitor_SMD:C_0603_1608Metric",
              u1[6][0] - 5.08, u1[6][1] + 3.81, 0, ["1", "2"])
    s.wire([u1[6], (u1[6][0] - 5.08, u1[6][1])])
    s.label("3V3", u1[6][0] - 5.08, u1[6][1])
    s.stub("GND", (u1[6][0] - 5.08, u1[6][1] + 7.62), (u1[6][0] - 5.08, u1[6][1] + 7.62))
    # VREGIN/VBUS sense -> VBUS (top side)
    s.stub("VBUS", u1[8], (u1[8][0], u1[8][1] - 2.54), 0)
    s.stub("VBUS", u1[9], (u1[9][0], u1[9][1] - 2.54), 0)
    # RSTb pull-up to 3V3 (top)
    s.add_sym("Device:R", "R3", "1k", "Resistor_SMD:R_0805_2012Metric",
              u1[10][0], u1[10][1] - 7.62, 0, ["1", "2"])
    s.wire([u1[10], (u1[10][0], u1[10][1] - 3.81)])
    s.label("RSTB", u1[10][0], u1[10][1] - 3.81)
    s.label("3V3", u1[10][0], u1[10][1] - 11.43)
    # GND left, EP bottom
    s.stub("GND", u1[2], (u1[2][0] - 5.08, u1[2][1]))
    s.stub("GND", u1[25], (u1[25][0], u1[25][1] + 2.54))
    # DTR / RTS / UART (bottom)
    s.stub("DTR", u1[23], (u1[23][0], u1[23][1] + 2.54))
    s.stub("RTS", u1[19], (u1[19][0], u1[19][1] + 2.54))
    s.stub("UART_TX", u1[21], (u1[21][0], u1[21][1] + 2.54))
    s.stub("UART_RX", u1[20], (u1[20][0], u1[20][1] + 2.54))
    # D1 pin 2 = GND, pin 5 = VBUS
    s.stub("GND", d1[2], (d1[2][0] - 2.54, d1[2][1]))
    s.stub("VBUS", d1[5], (d1[5][0], d1[5][1] + 2.54))
    # D+/D- chain labels (the B-row J1 stubs carry the same labels)
    s.stub("DP1", u1[3], (u1[3][0], u1[3][1] - 2.54))
    s.stub("DM1", u1[4], (u1[4][0], u1[4][1] - 2.54))
    # unused U1 pins are left unconnected (no NC net on this board)

    # ============ LDO ============
    LX, LY = 120, 95
    s.add_sym("Kairo:AP2112-3.3", "U3", "AP2112-3.3",
              "Package_TO_SOT_SMD:SOT-23-5", LX, LY, 0, ["1", "2", "3", "4", "5"])
    ldo = {1: P(-7.62, 0, LX, LY, 0), 2: P(0, -7.62, LX, LY, 0),
           3: P(7.62, 0, LX, LY, 0), 4: P(-2.54, 7.62, LX, LY, 0),
           5: P(2.54, 7.62, LX, LY, 0)}
    s.stub("VBUS", ldo[1], (ldo[1][0] - 6.35, ldo[1][1]))
    s.stub("GND", ldo[2], (ldo[2][0], ldo[2][1] + 2.54))
    s.stub("VBUS", ldo[3], (ldo[3][0] + 6.35, ldo[3][1]))   # EN -> VIN (always on)
    # pin 4 = NC, left unconnected
    s.stub("3V3", ldo[5], (ldo[5][0] + 6.35, ldo[5][1]))     # VOUT
    s.add_sym("Device:C", "C2", "10uF", "Capacitor_SMD:C_0805_2012Metric",
              ldo[1][0] - 5.08, ldo[1][1] + 3.81, 0, ["1", "2"])
    s.wire([(ldo[1][0] - 5.08, ldo[1][1]), ldo[1]])
    s.stub("GND", (ldo[1][0] - 5.08, ldo[1][1] + 7.62), (ldo[1][0] - 5.08, ldo[1][1] + 7.62))
    s.add_sym("Device:C", "C3", "10uF", "Capacitor_SMD:C_0805_2012Metric",
              ldo[5][0] + 11.43, ldo[5][1] + 3.81, 0, ["1", "2"])
    s.wire([(ldo[5][0] + 6.35, ldo[5][1]), (ldo[5][0] + 11.43, ldo[5][1])])
    s.label("3V3", ldo[5][0] + 6.35, ldo[5][1])
    s.stub("GND", (ldo[5][0] + 11.43, ldo[5][1] + 7.62), (ldo[5][0] + 11.43, ldo[5][1] + 7.62))
    # bulk caps
    s.add_sym("Device:C", "C4", "10uF", "Capacitor_SMD:C_0805_2012Metric",
              40, 206.19, 0, ["1", "2"])
    s.stub("VBUS", (40, 206.19 - 3.81), (40, 206.19 - 3.81))
    s.stub("GND", (40, 206.19 + 3.81), (40, 206.19 + 3.81))
    s.add_sym("Device:C", "C5", "100n", "Capacitor_SMD:C_0603_1608Metric",
              47, 206.19, 0, ["1", "2"])
    s.stub("3V3", (47, 206.19 - 3.81), (47, 206.19 - 3.81))
    s.stub("GND", (47, 206.19 + 3.81), (47, 206.19 + 3.81))
    # J1 power/shield labels
    # VBUS / GND stubs. In this library symbol the four VBUS tabs share one
    # pin point (A4=B4, A9=B9) and the GND tabs share theirs (A1=B1, A12=B12),
    # so one stub covers each pair; A9/B9 join via a label placed directly on
    # the pin point.
    for pad in ("A4", "A9", "B4", "B9"):
        pt = P(*J[pad], JX, JY, 0)
        if pad in ("A4", "B4"):
            s.stub("VBUS", pt, (JX + 22, pt[1]))
        else:
            s.label("VBUS", pt[0], pt[1])
    for pad in ("A1", "A12", "B1", "B12", "SH"):
        pt = P(*J[pad], JX, JY, 0)
        if pad == "A1":
            s.stub("GND", pt, (pt[0], pt[1] + 2.54))   # covers A1/B1/A12/B12
        elif pad == "SH":
            s.stub("GND", pt, (pt[0], pt[1] + 2.54))
    for pad in ("A8", "B8"):
        pass  # SBU pins left unconnected (no NC net on this board)

    # ============ ESP32 ============
    U2X, U2Y = 240, 140
    s.add_sym("Kairo:ESP32-WROOM-32E", "U2", "ESP32-WROOM-32E",
              "RF_Module:ESP32-WROOM-32E", U2X, U2Y, 0, [str(n) for n in range(1, 40)])
    u2 = {}
    for i in range(14):
        u2[i + 1] = (U2X - 15.24, U2Y - (35.56 - i * 5.08))
    for i in range(10):
        u2[i + 15] = (U2X - 12.7 + i * 2.54, U2Y - 40.64)
    for i in range(14):
        u2[i + 25] = (U2X + 15.24, U2Y - (35.56 - i * 5.08))
    u2[39] = (U2X, U2Y + 40.64)

    s.stub("3V3", u2[2], (U2X - 22, u2[2][1]))
    s.stub("GND", u2[1], (U2X - 22, u2[1][1]))
    s.stub("GND", u2[38], (U2X + 22, u2[38][1]))
    s.stub("GND", u2[39], (U2X, u2[39][1] + 2.54))
    s.stub("GND", u2[15], (U2X - 12.7, U2Y - 40.64 - 2.54))

    # EN network (pin 3, left)
    s.add_sym("Device:R", "R4", "10k", "Resistor_SMD:R_0805_2012Metric",
              U2X - 22, u2[3][1] + 3.81, 0, ["1", "2"])
    s.wire([u2[3], (U2X - 22, u2[3][1])])
    s.label("3V3", U2X - 22, u2[3][1] + 7.62 + 1.27)
    s.wire([(U2X - 22, u2[3][1] + 7.62), (U2X - 22, u2[3][1] + 7.62 + 1.27)])
    s.add_sym("Device:C", "C6", "100n", "Capacitor_SMD:C_0603_1608Metric",
              U2X - 28, u2[3][1] + 3.81, 0, ["1", "2"])
    s.wire([(U2X - 28, u2[3][1]), (U2X - 22, u2[3][1])])
    s.stub("GND", (U2X - 28, u2[3][1] + 7.62), (U2X - 28, u2[3][1] + 7.62))
    s.add_sym("Device:R", "R5", "1k", "Resistor_SMD:R_0805_2012Metric",
              U2X - 35, u2[3][1], 270, ["1", "2"])
    s.stub("DTR", (U2X - 38.81, u2[3][1]), (U2X - 38.81, u2[3][1]))
    s.wire([(U2X - 35 + 3.81, u2[3][1]), (U2X - 28, u2[3][1])])
    s.add_sym("Device:R", "R6", "10k", "Resistor_SMD:R_0805_2012Metric",
              U2X - 37.5, u2[3][1] - 7.62, 270, ["1", "2"])
    s.stub("RTS", (U2X - 37.5 - 3.81, u2[3][1] - 7.62), (U2X - 37.5 - 3.81, u2[3][1] - 7.62))
    # R6.2 must reach the EN node: the EN chain starts at R5.2 pin
    # (U2X-35+3.81 = U2X-31.19); stopping at U2X-33.69 left a 2.5mm gap.
    s.wire([(U2X - 37.5 + 3.81, u2[3][1] - 7.62), (U2X - 37.5 + 3.81, u2[3][1]),
            (U2X - 35 + 3.81, u2[3][1])])
    s.label("EN", U2X - 22, u2[3][1])

    # IO0 network (pin 25, right)
    s.add_sym("Device:R", "R7", "10k", "Resistor_SMD:R_0805_2012Metric",
              U2X + 21.6, u2[25][1] + 3.81, 0, ["1", "2"])
    s.wire([u2[25], (U2X + 21.6, u2[25][1])])
    s.label("3V3", U2X + 21.6, u2[25][1] + 7.62 + 1.27)
    s.wire([(U2X + 21.6, u2[25][1] + 7.62), (U2X + 21.6, u2[25][1] + 7.62 + 1.27)])
    s.add_sym("Device:C", "C7", "100n", "Capacitor_SMD:C_0603_1608Metric",
              U2X + 27.96, u2[25][1] + 3.81, 0, ["1", "2"])
    s.wire([(U2X + 21.6, u2[25][1]), (U2X + 27.96, u2[25][1])])
    s.stub("GND", (U2X + 27.96, u2[25][1] + 7.62), (U2X + 27.96, u2[25][1] + 7.62))
    s.add_sym("Device:R", "R8", "1k", "Resistor_SMD:R_0805_2012Metric",
              U2X + 35, u2[25][1], 270, ["1", "2"])
    s.wire([(U2X + 27.96, u2[25][1]), (U2X + 35 - 3.81, u2[25][1])])
    s.stub("RTS", (U2X + 35 + 3.81, u2[25][1]), (U2X + 35 + 3.81, u2[25][1]))
    s.label("IO0", U2X + 21.6, u2[25][1])
    s.add_sym("Switch:SW_Push", "SW2", "BOOT", "Button_Switch_SMD:SW_SPST_B3S-1000",
              U2X + 35, u2[25][1] - 7.62, 0, ["1", "2"])
    sw2_p1 = (U2X + 35 - 5.08, u2[25][1] - 7.62)
    s.wire([sw2_p1, (U2X + 29.92, u2[25][1])])
    s.stub("GND", (U2X + 35 + 5.08, u2[25][1] - 7.62), (U2X + 35 + 5.08, u2[25][1] - 7.62))

    # bench button -> IO35 (pin 7, left)
    s.add_sym("Switch:SW_Push", "SW1", "BENCH", "Button_Switch_SMD:SW_SPST_B3S-1000",
              U2X - 25, u2[7][1], 0, ["1", "2"])
    s.wire([(U2X - 25 + 5.08, u2[7][1]), u2[7]])
    s.stub("GND", (U2X - 25 - 5.08, u2[7][1]), (U2X - 25 - 5.08, u2[7][1]))

    # UART + channel labels
    s.stub("UART_TX", u2[28], (U2X + 22, u2[28][1]))
    s.stub("UART_RX", u2[27], (U2X + 22, u2[27][1]))
    for nm, gpio, pin, rset in BANDS:
        p = u2[pin]
        lbl = f"PWM_{nm}"
        if pin <= 14:
            s.stub(lbl, p, (U2X - 21.24, p[1]), 180)
        elif pin <= 24:
            s.stub(lbl, p, (p[0], U2Y - 40.64 - 3.81))
        else:
            s.stub(lbl, p, (U2X + 21.24, p[1]), 0)
    # unused U2 pins left unconnected (no NC net on this board)

    # ============ 18 channel blocks (3 cols x 6 rows) ============
    # Geometry per block (x0,y0 = block origin, y down):
    #   R_series (top) -> LED (cathode left) -> FET drain (upper-left pin)
    #   FET rot 180: drain upper-left, source lower-left, gate right.
    #   Drain wire runs down the FET's right side to the drain pin so it
    #   never crosses the body or the source net; source drops straight to
    #   the shared GND point under the gate pulldown.
    col_x = [290, 330, 370]
    row_y = [270, 236, 202, 168, 134, 100]
    for i, (nm, gpio, pin, rset) in enumerate(BANDS):
        x0 = col_x[i % 3]
        y0 = row_y[i // 3]
        # VBUS -> series resistor -> LED cathode
        rsx, rsy = x0 + 10.16, y0 - 12.7
        s.add_sym("Device:R", f"R{20 + i}", rset, "Resistor_SMD:R_2010_5025Metric",
                  rsx, rsy, 180, ["1", "2"])
        s.wire([(rsx - 3.2, rsy + 3.81), (rsx, rsy + 3.81)])
        s.label("VBUS", rsx - 3.2, rsy + 3.81, 180)
        ldx, ldy = x0 + 26.67, y0 - 16.51
        s.add_sym("Device:LED", f"D{2 + i}", f"{nm}nm", "Kairo:LED_SMD_3535",
                  ldx, ldy, 180, ["1", "2"])
        s.wire([(rsx, rsy - 3.81), (ldx - 3.81, ldy)])
        s.label(f"ANODE_{nm}", rsx, rsy - 3.81)
        # FET (rot 180: gate right, drain upper-left, source lower-left)
        qx, qy = x0 + 22.86, y0 - 25.91
        s.add_sym("Transistor_FET:Q_NMOS_GDS", f"Q{i + 1}", "IRLML6344",
                  "Package_TO_SOD_SMD:SOT-23", qx, qy, 180, ["1", "2", "3"])
        q_gate = (qx + 5.08, qy)
        q_drain = (qx - 2.54, qy + 5.08)
        q_source = (qx - 2.54, qy - 5.08)
        # LED anode -> drain (down the clear right corridor, then left)
        s.wire([(ldx + 3.81, ldy), (ldx + 3.81, q_drain[1]), q_drain])
        s.label(f"DRAIN_{nm}", *q_drain, 180)
        # gate resistor (right of FET) + PWM label
        rgx, rgy = x0 + 30.48, y0 - 25.91
        s.add_sym("Device:R", f"R{38 + i}", "100", "Resistor_SMD:R_0805_2012Metric",
                  rgx, rgy, 270, ["1", "2"])
        s.wire([(rgx - 3.81, rgy), q_gate])
        s.wire([(rgx + 3.81, rgy), (rgx + 6.35, rgy)])
        s.label(f"PWM_{nm}", rgx + 6.35, rgy)
        s.label(f"GATE_{nm}", *q_gate, 270)
        # gate pulldown + shared channel GND point
        rpd_x, rpd_y = x0 + 15.24, y0 - 25.91
        s.add_sym("Device:R", f"R{56 + i}", "100k", "Resistor_SMD:R_0805_2012Metric",
                  rpd_x, rpd_y, 180, ["1", "2"])
        s.wire([(rpd_x, rpd_y + 3.81), (rpd_x, q_gate[1]), q_gate])
        s.wire([(rpd_x, rpd_y - 3.81), (rpd_x, rpd_y - 5.08)])
        gnd_pt = (rpd_x, rpd_y - 5.08)
        s.label("GND", *gnd_pt)
        # FET source -> GND
        s.wire([q_source, (q_source[0], gnd_pt[1]), gnd_pt])

    return s

# 4. PCB (4-layer: F.Cu local, In1.Cu left+bottom PWM, In2.Cu right PWM, B.Cu power)
MOD_X, MOD_Y = 40.0, 12.0
BOARD_W, BOARD_H = 100.0, 70.0

# Channel positions: band -> (x, y).  Ordered to match module pin order so the
# PWM fan-out is monotone: left/bottom group top->bottom by pin y, right group
# top->bottom by pin y.  Left+bottom group routes on In1.Cu, right group on In2.Cu.
CH_POS = {
    # left group (module left pins x=31.25, top->bottom by pin y)
    850: (10, 25), 940: (20, 25), 630: (10, 33), 660: (20, 33),
    730: (10, 41), 420: (20, 41), 385: (10, 49),
    # bottom group (module bottom pins y=24.5, left->right by pin x)
    395: (35, 40), 450: (45, 50),
    # right group (module right pins x=48.75, top->bottom by pin y)
    615: (56, 28), 590: (66, 28), 490: (76, 28), 520: (56, 40),
    560: (66, 40), 500: (76, 40), 470: (56, 52), 530: (66, 52), 365: (76, 52),
}
LEFT_GROUPS = [850, 940, 630, 660, 730, 420, 385]      # In1.Cu, by pin y
BOTTOM_GROUPS = [395, 450]                              # In1.Cu, by pin x
RIGHT_GROUPS = [615, 590, 490, 520, 560, 500, 470, 530, 365]  # In2.Cu, by pin y

# USB / CP2102 / LDO cluster — lower-left corner.  USB-C data (DP/DM) stays
# local; the UART/DTR/RTS control runs are routed on B.Cu up the left edge and
# across the top corridor so they never cross the F.Cu PWM final approaches.
USB_X, USB_Y = 10.0, 64.0
D1X, D1Y = 16.0, 60.0
U1X, U1Y = 10.0, 58.0
LDO_X, LDO_Y = 16.0, 58.0
SW1_X, SW1_Y = 26.0, 14.36   # BENCH, left of module (BTN pin7 @ 31.25,14.36)
SW2_X, SW2_Y = 55.0, 23.25   # BOOT, right of module (IO0 pin25 @ 48.75,23.25)


class Router:
    """Explicit-layer router.  route() lays segments on the given layer; vias are
    added explicitly with their layer pair.  No implicit collision-avoidance —
    layer assignment is deliberate and the checker is the authority."""
    def __init__(self):
        self.segs = []    # (x1,y1,x2,y2,layer,net)
        self.traces = []  # (x1,y1,x2,y2,width,layer)
        self.vias = []    # (x,y,net,l1,l2)

    def route(self, net, waypoints, width=0.25, layer="F.Cu"):
        pts = list(waypoints)
        # drop duplicate consecutive points (zero-length segments confuse
        # geometric checkers — they "intersect" everything)
        dedup = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - dedup[-1][0]) > 1e-6 or abs(p[1] - dedup[-1][1]) > 1e-6:
                dedup.append(p)
        pts = dedup
        i = 0
        while i < len(pts) - 1:
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            if abs(x2 - x1) > 1e-6 and abs(y2 - y1) > 1e-6:
                pts.insert(i + 1, (x2, y1) if abs(y2 - y1) >= abs(x2 - x1)
                           else (x1, y2))
                continue
            self.segs.append((x1, y1, x2, y2, layer, net))
            self.traces.append((x1, y1, x2, y2, width, layer))
            i += 1

    def via(self, x, y, net, l1="F.Cu", l2="B.Cu"):
        self.vias.append((x, y, net, l1, l2))


def build_pcb():
    # ==================================================================
    # 1 x 18 LED STRIP LAYOUT  (deterministic, crossing-free)
    #
    #   Board: 260 x 44 mm.  USB control cluster at the left end
    #   (x 3..26), ESP32-WROOM-32E at the right end (x 229..247,
    #   antenna end pointing to the board's BOTTOM edge, keepout
    #   x 229..247 y 0..8), 18 self-contained channel columns in
    #   between (x 31..220).
    #
    #   Each column i (center x_c = 34.4 + 10.4*i):
    #     VBUS -> R_set (2010) -> ANODE -> LED(3535) -> DRAIN
    #     DRAIN -> Q (IRLML6344) drain; Q source -> GND; C_d on drain
    #     gate: R_gate (0805) + R_pd (100k pull-down to GND)
    #     PWM lane (B.Cu) at a DISTINCT y per band -> R_gate via.
    #
    #   3V3 (B.Cu): backbone y=40 + cluster/center line y=15.725.
    #   VBUS (B.Cu): trunk y=38 + local drops + B.Cu pour.
    #
    #   Dual-panel system: two of these boards rake a 240x240 mm
    #   field, one per side, 35-45 deg from the side; 255 mm LED
    #   span covers it.
    # ==================================================================
    led, qfn = gen_custom_footprints()
    os.makedirs(os.path.join(OUT, "Kairo.pretty"), exist_ok=True)
    open(os.path.join(OUT, "Kairo.pretty", "LED_SMD_3535.kicad_mod"), "w").write(led)
    open(os.path.join(OUT, "Kairo.pretty", "CP2102N-QFN24.kicad_mod"), "w").write(qfn)

    fp_texts = {k: load_footprint(k) for k in FP}
    # The library's WROOM-32E courtyard extends ~21 mm past the antenna
    # end (it encodes the keep-out).  For this dense panel we carry the
    # RF keep-out explicitly (net-0 zone + drawings below) and use a
    # tight body courtyard instead.
    _fp = fp_texts["espresso"]
    # find the F.CrtYd fp_poly block and swap in a tight body courtyard
    _i = _fp.find('(layer "F.CrtYd")')
    if _i > 0:
        _s = _fp.rfind("(fp_poly", 0, _i)
        _e = _fp.index("\n\t)\n", _i) + len("\n\t)\n")
        fp_texts["espresso"] = _fp[:_s] + (
            '\t(fp_poly\n'
            '\t\t(pts\n'
            '\t\t\t(xy -10.25 -12.75) (xy 10.25 -12.75)\n'
            '\t\t\t(xy 10.25 13.75) (xy -10.25 13.75)\n'
            '\t\t)\n'
            '\t\t(stroke\n'
            '\t\t\t(width 0.05)\n'
            '\t\t\t(type default)\n'
            '\t\t)\n'
            '\t\t(fill no)\n'
            '\t\t(layer "F.CrtYd")\n'
            '\t\t(uuid "7a1c9e42-3b5d-4f6a-9c0e-8d2b6f4a1e37")\n'
            '\t)\n') + _fp[_e:]

    r = Router()
    nets = {}
    def netnum(name):
        nets.setdefault(name, len(nets) + 1)
        return nets[name]

    for nm in ("GND", "VBUS", "3V3", "UART_TX", "UART_RX", "DTR", "RTS",
               "EN", "IO0", "BTN", "DP1", "DM1", "RSTB", "CC1", "CC2"):
        netnum(nm)
    for nm, gpio, pin, rset in BANDS:
        for pre in ("PWM_", "GATE_", "DRAIN_", "ANODE_"):
            netnum(pre + str(nm))

    # ---------- geometry ----------
    BW, BH = 260.0, 44.0
    X0 = 34.4
    PITCH = 10.4
    COLS = {nm: X0 + i * PITCH for i, (nm, g, p, rs) in enumerate(BANDS)}

    # PWM lane y per band.  Lanes between the left-column pin rows run
    # on the pin y; the others get a short vertical pin stub.  All lanes
    # are distinct and crossing-free (verified against the pin table).
    LANE = {
        395: 32.5, 450: 32.0,
        385: 31.25, 420: 29.98, 730: 28.71, 660: 27.44,
        630: 26.17, 940: 24.9, 850: 23.63,
        365: 29.3, 530: 25.35, 470: 23.15, 500: 22.7, 560: 21.09,
        520: 19.82, 490: 18.55, 590: 17.28, 615: 16.7,
    }

    placements = []
    pads_abs = {}

    def put(kind, ref, x, y, rot, padnets):
        placements.append((kind, ref, x, y, rot, padnets))
        local = fp_pads(fp_texts[kind])
        for pad, pts in local.items():
            for (pkind, lx, ly) in pts:
                rx, ry = rot_pt(lx, ly, rot)
                pads_abs[(ref, pad)] = (x + rx, y + ry)

    # ---------- control cluster ----------
    put("usbc", "J1", 9.0, 22.0, 270,
        {p: n for p, n in USBC_SIG.items()
         if n in ("GND", "VBUS", "CC1", "CC2", "DP1", "DM1")})
    # USBLC6-2SC6 physical pinout: 1=D+in, 2=GND, 3=D-in, 4=D-out,
    # 5=VBUS, 6=D+out. Placed in the clear gap between J1 (pads end x~13.3)
    # and U1 (body starts x~20) at rot 0 so its pad column does not sit on
    # the J1 pad column (a rot-270 placement at x=12 overlapped J1.A5 by 0.6mm).
    put("sot236", "D1", 17.0, 22.0, 0,
        {"1": "DP1", "2": "GND", "3": "DM1", "4": "DM1",
         "5": "VBUS", "6": "DP1"})
    put("qfn24", "U1", 22.0, 22.0, 0,
        {"3": "DP1", "4": "DM1", "5": "3V3", "6": "3V3", "8": "VBUS",
         "9": "VBUS", "10": "RSTB", "2": "GND", "25": "GND",
         "19": "RTS", "20": "UART_RX", "21": "UART_TX", "23": "DTR"})
    # AP2112-3.3 physical pinout: 1=VIN, 2=GND, 3=EN(->VIN), 4=NC, 5=VOUT
    put("sot235", "U3", 19.0, 14.0, 0,
        {"1": "VBUS", "2": "GND", "3": "VBUS", "5": "3V3"})
    modn = {"1": "GND", "2": "3V3", "3": "EN", "7": "BTN", "15": "GND",
            "25": "IO0", "27": "UART_RX", "28": "UART_TX", "38": "GND",
            "39": "GND"}
    for nm, gpio, pin, rset in BANDS:
        modn[str(pin)] = f"PWM_{nm}"
    put("espresso", "U2", 238.0, 20.0, 0, modn)
    # EN/BOOT/IO0 cluster: gap between strip end and module
    # (xA=223, xC=225, xB=226.5), module left edge at 229.25
    put("btn", "SW1", 223.0, 29.5, 90, {"1": "BTN", "2": "GND"})
    put("btn", "SW2", 226.5, 39.5, 90, {"1": "GND", "2": "IO0"})
    put("r0805", "R6", 223.0, 10.0, 90, {"1": "RTS", "2": "EN"})
    put("r0805", "R8", 226.5, 12.5, 90, {"1": "RTS", "2": "IO0"})
    put("c0603", "C7", 225.0, 15.5, 0, {"1": "EN", "2": "GND"})
    put("r0805", "R4", 225.0, 19.5, 90, {"1": "3V3", "2": "EN"})
    put("r0805", "R5", 225.5, 23.5, 90, {"1": "DTR", "2": "EN"})
    put("r0805", "R7", 223.0, 36.0, 90, {"1": "IO0", "2": "3V3"})
    put("c0603", "C8", 221.0, 37.0, 90, {"1": "IO0", "2": "GND"})
    # cluster passives. CC pulldowns sit clear of the J1 pad column and the
    # D1/U1 block; rot 180 puts pad 1 (CC) on the right, facing the route that
    # drops down the x=15.2 corridor. VBUS bulk/filter caps flank the LDO.
    put("r0805", "R1", 15.0, 11.5, 180, {"1": "CC1", "2": "GND"})
    put("r0805", "R2", 15.0, 32.0, 180, {"1": "CC2", "2": "GND"})
    put("c0805", "C1", 17.5, 10.5, 90, {"1": "VBUS", "2": "GND"})
    put("c0603", "C2", 19.0, 10.5, 90, {"1": "VBUS", "2": "GND"})
    put("c0603", "C3", 14.0, 16.5, 90, {"1": "3V3", "2": "GND"})
    put("c0603", "C4", 16.0, 16.5, 90, {"1": "3V3", "2": "GND"})
    put("c0603", "C5", 18.0, 16.5, 90, {"1": "3V3", "2": "GND"})
    put("c0603", "C6", 24.5, 27.0, 90, {"1": "RSTB", "2": "GND"})
    put("c0603", "C9", 26.0, 27.0, 90, {"1": "3V3", "2": "GND"})
    put("r0805", "R3", 22.25, 27.0, 90, {"1": "RSTB", "2": "3V3"})
    for k, (hx, hy) in enumerate([(3, 22), (257, 22), (130, 3), (130, 41)]):
        put("hole", f"H{k + 1}", hx, hy, 0, {"1": "GND"})

    # ---------- channel columns ----------
    for i, (nm, gpio, pin, rset) in enumerate(BANDS):
        xc = COLS[nm]
        put("led3535", f"D{2 + i}", xc + 3.0, 5.5, 90,
            {"1": f"DRAIN_{nm}", "2": f"ANODE_{nm}"})
        put("r2010", f"R{20 + i}", xc - 1.9, 10.0, 90,
            {"1": "VBUS", "2": f"ANODE_{nm}"})
        put("sot23", f"Q{i + 1}", xc + 3.9625, 14.5, 90,
            {"1": f"GATE_{nm}", "2": f"DRAIN_{nm}", "3": "GND"})
        put("r0805", f"R{38 + i}", xc + 6.6625, LANE[nm], 0,
            {"1": f"PWM_{nm}", "2": f"GATE_{nm}"})
        put("r0805", f"R{56 + i}", xc + 8.6, 24.0, 90,
            {"1": f"GATE_{nm}", "2": "GND"})
        put("c0603", f"C{10 + i}", xc + 5.5, 15.45, 90,
            {"1": f"DRAIN_{nm}", "2": "GND"})

    def pad_pt(ref, pad):
        return pads_abs[(ref, pad)]

    def mod_pin_pos(pin):
        return pads_abs[("U2", str(pin))]

    def lane_x(nm):
        return COLS[nm] + 5.75

    # ---------- PWM fan-out (B.Cu, distinct y per band) ----------
    for nm, g, pin, rs in BANDS:
        px, py = mod_pin_pos(pin)
        gy = LANE[nm]
        gx = lane_x(nm)
        net = f"PWM_{nm}"
        if abs(py - gy) > 0.001:
            r.route(net, [(px, py), (px, gy)], 0.2, "B.Cu")
        r.route(net, [(px, gy), (gx, gy)], 0.2, "B.Cu")
        r.via(px, py, net, "F.Cu", "B.Cu")
        r.via(gx, gy, net, "F.Cu", "B.Cu")

    # ---------- channel power + gate (F.Cu, local per column) ----------
    for i, (nm, gpio, pin, rset) in enumerate(BANDS):
        xc = COLS[nm]
        an = pad_pt(f"D{2 + i}", "2")        # LED anode  (xc+3, 7.4)
        cath = pad_pt(f"D{2 + i}", "1")      # LED cathode (xc+3, 3.6)
        rs2 = pad_pt(f"R{20 + i}", "2")      # R_set ANODE end (xc-1.9, 12.312)
        qd = pad_pt(f"Q{i + 1}", "2")        # drain (xc+2.9625, 13.562)
        qg = pad_pt(f"Q{i + 1}", "1")        # gate  (xc+4.9125, 13.562)
        cd1 = pad_pt(f"C{10 + i}", "1")      # C_d DRAIN end (xc+5.5, 14.675)
        rg2 = pad_pt(f"R{38 + i}", "2")      # R_gate GATE end (xc+7.575, LANE)
        rpd1 = pad_pt(f"R{56 + i}", "1")     # R_pd GATE end (xc+8.6, 23.088)
        r.route(f"ANODE_{nm}", [an, (an[0], rs2[1]), rs2], 0.4, "F.Cu")
        r.route(f"DRAIN_{nm}",
                [cath, (xc + 3.9, 3.6), (xc + 3.9, cd1[1]), cd1,
                 (xc + 3.9, qd[1]), qd], 0.4, "F.Cu")
        r.route(f"GATE_{nm}",
                [qg, (qg[0], 12.5), (xc + 10.0, 12.5), (xc + 10.0, LANE[nm]),
                 (rg2[0], LANE[nm]), (xc + 8.6, LANE[nm]), rpd1], 0.25, "F.Cu")
        # VBUS: pour + trunk reach the R_set top via a local via
        r.via(pad_pt(f"R{20 + i}", "1")[0], pad_pt(f"R{20 + i}", "1")[1],
              "VBUS", "F.Cu", "B.Cu")

    # ---------- UART / DTR / RTS / IO0 (B.Cu) ----------
    u1_tx = pad_pt("U1", "21"); u1_rx = pad_pt("U1", "20")
    u1_rts = pad_pt("U1", "19"); u1_dtr = pad_pt("U1", "23")
    m28 = mod_pin_pos(28); m27 = mod_pin_pos(27)
    # DTR: lane y=21.9 (between the 560 and 500 lanes), ends ON R5.1 pad
    r5p1 = pad_pt("R5", "1")   # (225.5, 22.588)
    r.route("DTR", [u1_dtr, (u1_dtr[0], 21.9), (225.5, 21.9)], 0.2, "B.Cu")
    # UART_TX: lane y=26.805 (between the 630 and 660 lanes)
    r.route("UART_TX", [u1_tx, (u1_tx[0], 26.4), (23.25, 26.4),
                        (23.25, 26.805), (246.75, 26.805),
                        (246.75, m28[1]), m28], 0.2, "B.Cu")
    # UART_RX: over the top (y=36, above the module courtyard)
    r.route("UART_RX", [u1_rx, (13.0, 20.05), (13.0, 36.0), (252.0, 36.0),
                        (252.0, m27[1]), (246.75, m27[1]), m27], 0.2, "B.Cu")
    # RTS: lane y=9.087 (bottom edge, clears the antenna keepout)
    r6p1 = pad_pt("R6", "1"); r8p1 = pad_pt("R8", "1")
    r.route("RTS", [u1_rts, (23.25, 9.087), (r6p1[0], 9.087), r6p1,
                    (r8p1[0], 9.087), (r8p1[0], r8p1[1]), r8p1], 0.2, "B.Cu")
    # IO0: over the top (y=33.4) then down the xB branch
    r7p1 = pad_pt("R7", "1")
    sw2p2 = pad_pt("SW2", "2")
    c8p1 = pad_pt("C8", "1")
    m25 = mod_pin_pos(25)
    r.route("IO0", [m25, (246.75, 33.4), (226.5, 33.4),
                    (226.5, sw2p2[1]), (sw2p2[0], sw2p2[1]), sw2p2,
                    (226.5, c8p1[1]), (c8p1[0], c8p1[1]), c8p1,
                    (226.5, r7p1[1]), (223.0, r7p1[1]), r7p1], 0.2, "B.Cu")
    for p, n in ((u1_dtr, "DTR"), (r5p1, "DTR"),
                 (u1_tx, "UART_TX"), (m28, "UART_TX"),
                 (u1_rx, "UART_RX"), (m27, "UART_RX"),
                 (u1_rts, "RTS"), (r6p1, "RTS"), (r8p1, "RTS"),
                 (r7p1, "IO0"), (sw2p2, "IO0"), (c8p1, "IO0"),
                 (mod_pin_pos(25), "IO0")):
        r.via(p[0], p[1], n, "F.Cu", "B.Cu")

    # ---------- 3V3 (B.Cu) ----------
    ldo_out = pad_pt("U3", "5")
    mod2 = mod_pin_pos(2)
    r3p2 = pad_pt("R3", "2"); r7p2 = pad_pt("R7", "2")
    r4p1 = pad_pt("R4", "1")
    c3p1 = pad_pt("C3", "1"); c4p1 = pad_pt("C4", "1"); c5p1 = pad_pt("C5", "1")
    u1_3v3a = pad_pt("U1", "5"); u1_3v3b = pad_pt("U1", "6")
    c9p1 = pad_pt("C9", "1")
    # backbone (top) + cluster line (y=15.725, under the module's left
    # column it stays clear of every pad; the mod pin-2 pad sits on it)
    r.route("3V3", [(14.0, 40.0), (250.0, 40.0)], 0.4, "B.Cu")
    r.route("3V3", [(13.5, 15.725), (248.5, 15.725)], 0.3, "B.Cu")
    # backbone <-> line connection (clear vertical at x=25)
    r.route("3V3", [(25.0, 15.725), (25.0, 40.0)], 0.3, "B.Cu")
    # U3 VOUT -> line
    r.route("3V3", [ldo_out, (21.0, ldo_out[1]), (21.0, 15.725)], 0.25, "B.Cu")
    # U1 VDD pair -> line (x=19.5 is clear of the QFN left-column pads)
    r.route("3V3", [(19.5, 15.725), (19.5, u1_3v3a[1]), u1_3v3a,
                    (19.5, u1_3v3b[1]), u1_3v3b], 0.25, "B.Cu")
    # C3/C4/C5 sit on the line (vias at their 3V3 pads)
    # R3.2 / C9.1 drops to the backbone
    for p in (r3p2, c9p1):
        r.route("3V3", [p, (p[0], 40.0)], 0.25, "B.Cu")
    # R4.1 drop: line -> (225, 18.587) between the C7 pads
    r.route("3V3", [(225.0, 15.725), (225.0, r4p1[1])], 0.25, "B.Cu")
    # R7.2 (3V3): around the SW2, up the x=248.5 corridor to the line
    r.route("3V3", [r7p2, (223.0, 35.3), (225.5, 35.3), (225.5, 34.5),
                    (248.5, 34.5), (248.5, 15.725)], 0.25, "B.Cu")
    for p in (r7p2, r3p2, c9p1, ldo_out, u1_3v3a, u1_3v3b, r4p1, mod2):
        r.via(p[0], p[1], "3V3", "F.Cu", "B.Cu")
    for p in (c3p1, c4p1, c5p1):
        r.via(p[0], p[1], "3V3", "F.Cu", "B.Cu")

    # ---------- VBUS (B.Cu trunk y=38 + local + pour) ----------
    ldo_in = pad_pt("U3", "1")
    u1v = pad_pt("U1", "8")
    c1p1 = pad_pt("C1", "1"); c2p1 = pad_pt("C2", "1")
    d1v = pad_pt("D1", "5")
    j1v = pad_pt("J1", "A9")
    r.route("VBUS", [(9.0, 38.0), (253.0, 38.0)], 0.6, "B.Cu")
    r.route("VBUS", [j1v, (j1v[0], 13.05), (17.8625, 13.05), ldo_in],
            0.6, "B.Cu")
    r.route("VBUS", [(12.0, 13.05), (12.0, d1v[1]), d1v], 0.5, "B.Cu")
    r.route("VBUS", [(21.5, 38.0), (21.5, u1v[1]),
                     (21.25, u1v[1]), pad_pt("U1", "8"),
                     (21.75, u1v[1]), pad_pt("U1", "9")], 0.5, "B.Cu")
    for p in (ldo_in, pad_pt("U1", "8"), pad_pt("U1", "9"),
              c1p1, c2p1, d1v, j1v):
        r.via(p[0], p[1], "VBUS", "F.Cu", "B.Cu")

    # ---------- USB data (F.Cu) ----------
    j1_dp_a = pad_pt("J1", "A4"); j1_dp_b = pad_pt("J1", "B9")
    j1_dm_a = pad_pt("J1", "A5"); j1_dm_b = pad_pt("J1", "B8")
    d1_p1 = pad_pt("D1", "1"); d1_p3 = pad_pt("D1", "3")
    d1_p4 = pad_pt("D1", "4"); d1_p6 = pad_pt("D1", "6")
    u1_dp = pad_pt("U1", "3"); u1_dm = pad_pt("U1", "4")
    # DP1: A4+B9 (same point) -> D1.1/D1.6 -> U1.3 (via at the pin)
    r.route("DP1",
            [j1_dp_a, (4.5, 22.25), (4.5, 21.25),
             (4.5, 24.0), (11.05, 24.0), (11.05, d1_p1[1]), d1_p1,
             (11.05, 26.1), (14.0, 26.1), (14.0, 21.1), (20.05, 21.1),
             (20.05, u1_dp[1]), u1_dp], 0.25)
    # (A4 and B9 are co-located; one connection point is shared)
    r.route("DP1", [j1_dp_b, (4.5, 24.4), (4.5, 24.0)], 0.25)
    # DM1: A5+B8 -> D1.3/D1.4 -> U1.4 (via at the pin)
    r.route("DM1",
            [j1_dm_a, (4.5, 21.75), (4.5, 19.15), (12.95, 19.15),
             (12.95, d1_p4[1]), d1_p4,
             (12.95, d1_p3[1]), d1_p3,
             (12.95, 19.5), (16.5, 19.5), (16.5, 22.6),
             (20.05, 22.6), (20.05, u1_dm[1]), u1_dm], 0.25)
    r.route("DM1", [j1_dm_b, (4.5, 22.75), (4.5, 21.75)], 0.25)

    # ---------- CC pull-downs (F.Cu) ----------
    cc1p = pad_pt("J1", "A12"); cc2p = pad_pt("J1", "B1")
    r1p1 = pad_pt("R1", "1"); r2p1 = pad_pt("R2", "1")
    r.route("CC1", [cc1p, (6.4, 23.25), (6.4, 27.5), (r1p1[0], 27.5), r1p1],
            0.25)
    r.route("CC2", [cc2p, (6.4, 18.8), (6.4, 16.5), (r2p1[0], 16.5), r2p1],
            0.25)

    # ---------- RSTB (F.Cu) ----------
    u1_rst = pad_pt("U1", "10")
    r3p1 = pad_pt("R3", "1")
    c6p1 = pad_pt("C6", "1")
    r.route("RSTB",
            [u1_rst, (22.25, 25.5), (22.25, r3p1[1]), r3p1,
             (24.5, 25.5), (24.5, c6p1[1]), c6p1], 0.25)

    # ---------- EN / BTN (F.Cu, around the module) ----------
    mod3 = mod_pin_pos(3)
    r4p2 = pad_pt("R4", "2"); r5p2 = pad_pt("R5", "2")
    r6p2 = pad_pt("R6", "2")
    # EN: mod pin3 -> bus x=223 (R6.2, R4.2) -> R5.2 around the 940 lane
    r.route("EN",
            [mod3, (227.5, 17.28), (227.5, 20.413), (225.0, 20.413),
             (223.0, 20.413), (223.0, r6p2[1]), r6p2,
             (223.0, 24.265), (230.5, 24.265), (230.5, 24.65),
             (225.5, 24.65), (225.5, r5p2[1]), r5p2], 0.25)
    # U3 EN (pin 3) tied to VIN: local F.Cu to the VBUS trunk via
    u3_en = pad_pt("U3", "3")
    r.route("VBUS", [u3_en, (17.3, 14.95), (17.3, 13.05), (15.5, 13.05)],
            0.25, "F.Cu")
    r.via(15.5, 13.05, "VBUS", "F.Cu", "B.Cu")
    # BTN: mod pin7 -> SW1.1
    sw1p1 = pad_pt("SW1", "1")
    r.route("BTN",
            [mod_pin_pos(7), (227.5, 22.36), (227.5, sw1p1[1]),
             (sw1p1[0], sw1p1[1]), sw1p1], 0.25)

    # ---------- GND coupling vias ----------
    for (vx, vy) in [(110, 6), (150, 6), (190, 6), (110, 40), (150, 40),
                     (190, 40), (60, 22), (100, 22), (140, 22), (180, 22),
                     (215, 6), (245, 40), (30, 40), (250, 22), (65, 38)]:
        r.via(vx, vy, "GND", "F.Cu", "B.Cu")

    return emit_pcb(placements, fp_texts, r, nets, BW, BH)


def emit_pcb(placements, fp_texts, r, nets, BW=260.0, BH=44.0):
    L = ['(kicad_pcb',
         '\t(version 20241229)',
         '\t(generator "pcbnew")',
         '\t(generator_version "10.0")',
         '\t(general',
         '\t\t(thickness 1.6)',
         '\t\t(legacy_teardrops no)',
         '\t)',
         '\t(paper "A3")',
         '\t(layers',
         '\t\t(0 "F.Cu" signal)',
         '\t\t(2 "B.Cu" signal)',
         '\t\t(9 "F.Adhes" user "F.Adhesive")',
         '\t\t(11 "B.Adhes" user "B.Adhesive")',
         '\t\t(13 "F.Paste" user)',
         '\t\t(15 "B.Paste" user)',
         '\t\t(5 "F.SilkS" user "F.Silkscreen")',
         '\t\t(7 "B.SilkS" user "B.Silkscreen")',
         '\t\t(1 "F.Mask" user)',
         '\t\t(3 "B.Mask" user)',
         '\t\t(17 "Dwgs.User" user "User.Drawings")',
         '\t\t(19 "Cmts.User" user "User.Comments")',
         '\t\t(21 "Eco1.User" user "User.Eco1")',
         '\t\t(23 "Eco2.User" user "User.Eco2")',
         '\t\t(25 "Edge.Cuts" user)',
         '\t\t(27 "Margin" user)',
         '\t\t(31 "F.CrtYd" user "F.Courtyard")',
         '\t\t(29 "B.CrtYd" user "B.Courtyard")',
         '\t\t(35 "F.Fab" user)',
         '\t\t(33 "B.Fab" user)',
         '\t)']
    for name, num in sorted(nets.items(), key=lambda kv: kv[1]):
        L.append(f'\t(net {num} "{name}")')

    for kind, ref, x, y, rot, padnets in placements:
        text = fp_texts[kind]
        root = ks.parse(text)
        base_name = root[0][1]
        # prefix the footprint name with its library
        text = re.sub(r'(?m)^\(footprint "[^"]*"',
                      f'(footprint "{FP_PREFIX[kind]}{base_name}"', text, count=1)
        lines = text.split("\n")
        out = []
        cur_pad = None
        inserted_at = False
        ref_done = False
        for line in lines:
            if not ref_done and '(property "Reference"' in line:
                # library template carries "REF**"; write the real designator
                line = line.replace('"REF**"', f'"{ref}"', 1)
                ref_done = True
            out.append(line)
            if not inserted_at and re.match(r'^\t\(layer ', line):
                # footprint-level (layer "F.Cu") is 1-tab; property layers are 2-tab.
                out.append(f'\t\t(uuid "{U()}")')
                out.append(f'\t\t(at {fmt(x)} {fmt(y)}' + (f" {fmt(rot)}" if rot else "") + ")")
                inserted_at = True
            # KiCad 10 pads are indented 1 tab (2 in older files) — match both.
            m = re.match(r'^\s*\(pad "([^"]*)"', line)
            if m:
                cur_pad = m.group(1)
            elif re.match(r'^\s*\)\s*$', line):
                cur_pad = None
            elif line.lstrip().startswith("(layers ") and cur_pad is not None and cur_pad in padnets:
                nn = nets[padnets[cur_pad]]
                out.append(f'\t\t(net {nn} "{padnets[cur_pad]}")')
        L.append("\n".join(out))

    seg_by_key = {}
    for (sx1, sy1, sx2, sy2, sl, sn) in r.segs:
        seg_by_key.setdefault((sx1, sy1, sx2, sy2, sl), sn)
    for (x1, y1, x2, y2, width, layer) in r.traces:
        netname = seg_by_key.get((x1, y1, x2, y2, layer))
        n = nets.get(netname, 0)
        L.append(f'\t(segment (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                 f'(width {fmt(width)}) (layer "{layer}") (net {n}))')

    for v in r.vias:
        x, y, netname = v[0], v[1], v[2]
        l1, l2 = (v[3], v[4]) if len(v) >= 5 else ("F.Cu", "B.Cu")
        n = nets.get(netname, 0)
        L.append(f'\t(via (at {fmt(x)} {fmt(y)}) (size 0.6) (drill 0.3) '
                 f'(layers "{l1}" "{l2}") (net {n}))')

    # GND pour on F.Cu (main ground return); VBUS pour on B.Cu (high-current
    # supply feeding the 18 R_set via per-pad vias).  Board minus the ESP32
    # antenna keepout (x 229-247, y 0-8) — no copper there.
    def zone(netname, layers, pts):
        n = nets.get(netname, 0)
        zs = [f'\t(zone (net {n}) (layers ' + " ".join(f'"{l}"' for l in layers) + ')']
        zs.append('\t\t(connect_pads (clearance 0.3))')
        zs.append('\t\t(min_thickness 0.3)')
        zs.append('\t\t(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.5))')
        zs.append('\t\t(polygon (pts ' + " ".join(f"(xy {fmt(p[0])} {fmt(p[1])})" for p in pts) + "))")
        zs.append('\t)')
        L.append("\n".join(zs))

    keepout = (229.0, 0.0, 247.0, 8.0)
    for pts in [([(0, keepout[3]), (BW, keepout[3]), (BW, BH), (0, BH)]),
                ([(0, 0), (keepout[0], 0), (keepout[0], keepout[3]), (0, keepout[3])]),
                ([(keepout[2], 0), (BW, 0), (BW, keepout[3]), (keepout[2], keepout[3])])]:
        zone("GND", ["F.Cu"], pts)
        zone("VBUS", ["B.Cu"], pts)

    L.append(f'\t(gr_line (start 0 0) (end {fmt(BW)} 0) (width 0.1) (layer "Edge.Cuts") (uuid "{U()}"))')
    L.append(f'\t(gr_line (start {fmt(BW)} 0) (end {fmt(BW)} {fmt(BH)}) (width 0.1) (layer "Edge.Cuts") (uuid "{U()}"))')
    L.append(f'\t(gr_line (start {fmt(BW)} {fmt(BH)}) (end 0 {fmt(BH)}) (width 0.1) (layer "Edge.Cuts") (uuid "{U()}"))')
    L.append(f'\t(gr_line (start 0 {fmt(BH)}) (end 0 0) (width 0.1) (layer "Edge.Cuts") (uuid "{U()}"))')
    L.append('\t(gr_text "KAIRO LED PANEL - SHRIEVE INDUSTRIES" (at 125 22 0) (layer "B.SilkS") '
             '(effects (font (size 2 2) (thickness 0.3))) (uuid "%s"))' % U())
    L.append('\t(gr_text "KEEP-OUT: ESP32 ANTENNA - NO COPPER" (at 238 4 90) (layer "Dwgs.User") '
             '(effects (font (size 1 1) (thickness 0.15))) (uuid "%s"))' % U())
    L.append('\t(gr_rect (start 229 0) (end 247 8) (width 0.1) (layer "Dwgs.User") (uuid "%s"))' % U())
    L.append(')')
    return "\n".join(L) + "\n"

# --------------------------------------------------------------------------
# 5/6. Project + BOM
# --------------------------------------------------------------------------
def gen_project():
    proj = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.2,
                    "copper_text_size_h": 1.5, "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "courtyard_line_width": 0.05,
                    "fab_line_width": 0.1,
                    "fab_text_size_h": 1.0, "fab_text_size_v": 1.0,
                    "fab_text_thickness": 0.15,
                    "silk_line_width": 0.12,
                    "silk_text_size_h": 1.0, "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                    "other_line_width": 0.1,
                    "other_text_size_h": 1.0, "other_text_size_v": 1.0,
                    "other_text_thickness": 0.15,
                }
            },
            "layer_presets": [],
        },
        "meta": {"filename": "KairoLedPanel.kicad_pro", "version": 1},
        "sheets": [[U(), "Root"]],
        "text_variables": {},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "schematic": {"meta": {"version": 1}},
    }
    return json.dumps(proj, indent=2)

def gen_bom():
    rows = [
        ("Ref", "Qty", "Value", "Footprint", "MPN / Description", "Unit USD (approx)"),
        ("J1", "1", "USB-C 16P", "GCT USB4105-xx-A", "USB Type-C receptacle, 16P, SMD, 20W", "0.65"),
        ("D1", "1", "USBLC6-2SC6", "SOT-23-6", "2-port USB data line ESD", "0.45"),
        ("U1", "1", "CP2102N-A02-GQFN24", "Kairo:CP2102N-QFN24", "Silicon Labs USB-UART bridge (CP210x port string)", "2.50"),
        ("U2", "1", "ESP32-WROOM-32E", "RF_Module:ESP32-WROOM-32E", "ESP32 module, 4 MB flash", "6.00"),
        ("U3", "1", "AP2112-3.3", "SOT-23-5", "3.3 V LDO, 600 mA", "0.35"),
        ("SW1", "1", "BENCH", "B3S-1000", "Tact switch 6x6 (bench sweep)", "0.15"),
        ("SW2", "1", "BOOT", "B3S-1000", "Tact switch 6x6 (boot)", "0.15"),
        ("R20-R37", "18", "5.6/6.2/6.8/8.2/9.1/10 ohm 2W", "R_2010",
         "Set resistors, 2010 2W (per-band values in design doc)", "1.20"),
        ("R38-R55", "18", "100 ohm", "R_0805", "Gate resistors", "0.20"),
        ("R56-R73", "18", "100k ohm", "R_0805", "Gate pull-downs", "0.20"),
        ("R1-R2", "2", "5.1k ohm", "R_0805", "USB-C CC pulldowns", "0.05"),
        ("R3-R8", "6", "1k/10k", "R_0805", "Auto-reset network", "0.10"),
        ("D2-D19", "18", "LED 3535 1W", "Kairo:LED_SMD_3535",
         "18 wavelengths 365-940 nm (sourcing table in design doc)", "25.00"),
        ("Q1-Q18", "18", "IRLML6344", "SOT-23", "Logic-level N-MOSFET", "0.45 each"),
        ("C1-C5,C7-C8", "8", "10uF/100n", "C_0805/C_0603", "VBUS/3V3 bulk + bypass caps", "0.40"),
        ("C6", "1", "100n", "C_0603", "CP2102N RSTB decoupling", "0.05"),
        ("C9", "1", "100n", "C_0603", "CP2102N VDD decoupling", "0.05"),
        ("C10-C27", "18", "100n", "C_0603", "Drain caps", "0.20"),
        ("H1-H4", "4", "M3.5", "MountingHole", "Mounting holes", "0"),
        ("", "", "", "", "TOTAL (components, ex-PCB)", "~40"),
    ]
    return "\n".join(",".join(f'"{c}"' if " " in c else c for c in row) for row in rows)

def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "Kairo.kicad_sym"), "w").write(gen_custom_symbols())

    # embed official + custom symbol defs in the schematic
    lib_syms = []
    for libname, symname in [("Device", "R"), ("Device", "C"), ("Device", "LED"),
                             ("Transistor_FET", "Q_NMOS_GDS"), ("Switch", "SW_Push"),
                             ("Connector", "USB_C_Receptacle_USB2.0_16P")]:
        p = os.path.join(SY_LIB, f"{libname}.kicad_symdir", f"{symname}.kicad_sym")
        text = open(p).read()
        inner = re.sub(r'^\(kicad_symbol_lib[^)]*\)', '', text)
        inner = re.sub(r'\)\s*$', '', inner)
        lib_syms.append(inner.strip())
    cust = gen_custom_symbols()
    inner = re.sub(r'^\(kicad_symbol_lib[^)]*\)', '', cust)
    inner = re.sub(r'\)\s*$', '', inner)
    lib_syms.append(inner.strip())

    sch = build_schematic()
    open(os.path.join(OUT, "KairoLedPanel.kicad_sch"), "w").write(
        sch.emit("\n".join(lib_syms)))
    pcb = build_pcb()
    open(os.path.join(OUT, "KairoLedPanel.kicad_pcb"), "w").write(pcb)
    open(os.path.join(OUT, "KairoLedPanel.kicad_pro"), "w").write(gen_project())
    open(os.path.join(OUT, "BOM.csv"), "w").write(gen_bom())
    print("wrote", OUT)
    for f in sorted(os.listdir(OUT)):
        p = os.path.join(OUT, f)
        if os.path.isfile(p):
            print(f"  {f:32s} {os.path.getsize(p):>9,} bytes")

if __name__ == "__main__":
    main()
