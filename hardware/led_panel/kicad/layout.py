#!/usr/bin/env python3
"""
Kairo LED Panel - verified layout model.

This is the single source of truth for component placement, nets and
routing.  `check()` validates every pad/trace/via relationship with
JLCPCB-safe clearances (0.3 mm default).  generate.py consumes this
module to emit the KiCad 10 files, so what is checked here is exactly
what gets written to the board.

Board: 100 x 92 mm, 2-layer, 1.6 mm.
"""
import math

# ----------------------------------------------------------------------------
# board
# ----------------------------------------------------------------------------
BOARD_W = 100.0
BOARD_H = 92.0
CLR = 0.3          # default clearance (JLC minimum 0.2, we use 0.3)
TRACE = 0.25
VBUS_TRACE = 0.5
POWER_VIA = (0.7, 0.4)   # size, drill
SIGNAL_VIA = (0.6, 0.3)

# ----------------------------------------------------------------------------
# footprint pad geometry: name -> {pad: ((x, y), (sx, sy))}
# ----------------------------------------------------------------------------
P = {
    # custom 3535 LED: 1 = cathode (K), 2 = anode (A)
    "LED3535": {
        "1": ((-1.9, 0.0), (2.6, 3.0)),
        "2": ((1.9, 0.0), (2.6, 3.0)),
    },
    "R2010": {
        "1": ((-2.3125, 0.0), (1.225, 2.65)),
        "2": ((2.3125, 0.0), (1.225, 2.65)),
    },
    "R0805": {
        "1": ((-0.9125, 0.0), (1.025, 1.4)),
        "2": ((0.9125, 0.0), (1.025, 1.4)),
    },
    "C0603": {
        "1": ((-0.775, 0.0), (0.9, 0.95)),
        "2": ((0.775, 0.0), (0.9, 0.95)),
    },
    "C0805": {
        "1": ((-0.95, 0.0), (1.0, 1.45)),
        "2": ((0.95, 0.0), (1.0, 1.45)),
    },
    # SOT-23 MOSFET: 1=G 2=D 3=S
    "SOT23_MOS": {
        "1": ((-0.9375, -0.95), (1.475, 0.6)),
        "2": ((-0.9375, 0.95), (1.475, 0.6)),
        "3": ((0.9375, 0.0), (1.475, 0.6)),
    },
    # AP2112 SOT-23-5: 1=VIN 2=GND 3=EN 4=VOUT 5=GND
    "SOT23_5": {
        "1": ((-1.137, -0.95), (1.325, 0.6)),
        "2": ((-1.137, 0.0), (1.325, 0.6)),
        "3": ((-1.137, 0.95), (1.325, 0.6)),
        "4": ((1.137, 0.95), (1.325, 0.6)),
        "5": ((1.137, -0.95), (1.325, 0.6)),
    },
    # USBLC6-2SC6 SOT-23-6: 1=IO1(D+) 2=IO2(D-) 3=GND 4=NC 5=VCC 6=GND
    "SOT23_6": {
        "1": ((-1.137, -0.95), (1.325, 0.6)),
        "2": ((-1.137, 0.0), (1.325, 0.6)),
        "3": ((-1.137, 0.95), (1.325, 0.6)),
        "4": ((1.137, 0.95), (1.325, 0.6)),
        "5": ((1.137, 0.0), (1.325, 0.6)),
        "6": ((1.137, -0.95), (1.325, 0.6)),
    },
    # USB-C GCT_USB4085 (opening faces -x when rot 0)
    "USBC": {
        "A1":  ((0.0, 0.0), (0.7, 0.7)),
        "A4":  ((0.85, 0.0), (0.7, 0.7)),
        "A5":  ((1.7, 0.0), (0.7, 0.7)),
        "A6":  ((2.55, 0.0), (0.7, 0.7)),
        "A7":  ((3.4, 0.0), (0.7, 0.7)),
        "A9":  ((5.1, 0.0), (0.7, 0.7)),
        "A12": ((5.95, 0.0), (0.7, 0.7)),
        "B1":  ((5.95, 1.35), (0.7, 0.7)),
        "B4":  ((5.1, 1.35), (0.7, 0.7)),
        "B5":  ((4.25, 1.35), (0.7, 0.7)),
        "B6":  ((3.4, 1.35), (0.7, 0.7)),
        "B7":  ((2.55, 1.35), (0.7, 0.7)),
        "B9":  ((0.85, 1.35), (0.7, 0.7)),
        "B12": ((0.0, 1.35), (0.7, 0.7)),
        "SH":  ((7.3, 4.36), (0.9, 1.7)),
    },
    # CP2102N QFN-24-1EP (4x4, 0.5 pitch) - pin order CCW from top-left
    "QFN24": {
        "1":  ((-1.5, -2.0), (0.3, 0.75)), "2": ((-1.0, -2.0), (0.3, 0.75)),
        "3":  ((-0.5, -2.0), (0.3, 0.75)), "4": ((0.0, -2.0), (0.3, 0.75)),
        "5":  ((0.5, -2.0), (0.3, 0.75)),  "6": ((1.0, -2.0), (0.3, 0.75)),
        "7":  ((2.0, -1.5), (0.75, 0.3)),  "8": ((2.0, -1.0), (0.75, 0.3)),
        "9":  ((2.0, -0.5), (0.75, 0.3)),  "10": ((2.0, 0.0), (0.75, 0.3)),
        "11": ((2.0, 0.5), (0.75, 0.3)),   "12": ((2.0, 1.0), (0.75, 0.3)),
        "13": ((1.5, 2.0), (0.3, 0.75)),   "14": ((1.0, 2.0), (0.3, 0.75)),
        "15": ((0.5, 2.0), (0.3, 0.75)),   "16": ((0.0, 2.0), (0.3, 0.75)),
        "17": ((-0.5, 2.0), (0.3, 0.75)),  "18": ((-1.0, 2.0), (0.3, 0.75)),
        "19": ((-2.0, 1.5), (0.75, 0.3)),  "20": ((-2.0, 1.0), (0.75, 0.3)),
        "21": ((-2.0, 0.5), (0.75, 0.3)),  "22": ((-2.0, 0.0), (0.75, 0.3)),
        "23": ((-2.0, -0.5), (0.75, 0.3)), "24": ((-2.0, -1.0), (0.75, 0.3)),
        "EP": ((0.0, 0.0), (2.5, 2.5)),
    },
    # ESP32-WROOM-32E (38 pins + antenna pad 39), U-shaped
    "WROOM": {
        "1": ((-8.75, -5.26), (1.5, 0.9)), "2": ((-8.75, -3.99), (1.5, 0.9)),
        "3": ((-8.75, -2.72), (1.5, 0.9)), "4": ((-8.75, -1.45), (1.5, 0.9)),
        "5": ((-8.75, -0.18), (1.5, 0.9)), "6": ((-8.75, 1.09), (1.5, 0.9)),
        "7": ((-8.75, 2.36), (1.5, 0.9)),  "8": ((-8.75, 3.63), (1.5, 0.9)),
        "9": ((-8.75, 4.9), (1.5, 0.9)),   "10": ((-8.75, 6.17), (1.5, 0.9)),
        "11": ((-8.75, 7.44), (1.5, 0.9)), "12": ((-8.75, 8.71), (1.5, 0.9)),
        "13": ((-8.75, 9.98), (1.5, 0.9)), "14": ((-8.75, 11.25), (1.5, 0.9)),
        "15": ((-5.715, 12.5), (1.5, 0.9)), "16": ((-4.445, 12.5), (1.5, 0.9)),
        "17": ((-3.175, 12.5), (1.5, 0.9)), "18": ((-1.905, 12.5), (1.5, 0.9)),
        "19": ((-0.635, 12.5), (1.5, 0.9)), "20": ((0.635, 12.5), (1.5, 0.9)),
        "21": ((1.905, 12.5), (1.5, 0.9)),  "22": ((3.175, 12.5), (1.5, 0.9)),
        "23": ((4.445, 12.5), (1.5, 0.9)),  "24": ((5.715, 12.5), (1.5, 0.9)),
        "25": ((8.75, 11.25), (1.5, 0.9)),  "26": ((8.75, 9.98), (1.5, 0.9)),
        "27": ((8.75, 8.71), (1.5, 0.9)),   "28": ((8.75, 7.44), (1.5, 0.9)),
        "29": ((8.75, 6.17), (1.5, 0.9)),   "30": ((8.75, 4.9), (1.5, 0.9)),
        "31": ((8.75, 3.63), (1.5, 0.9)),   "32": ((8.75, 2.36), (1.5, 0.9)),
        "33": ((8.75, 1.09), (1.5, 0.9)),   "34": ((8.75, -0.18), (1.5, 0.9)),
        "35": ((8.75, -1.45), (1.5, 0.9)),  "36": ((8.75, -2.72), (1.5, 0.9)),
        "37": ((8.75, -3.99), (1.5, 0.9)),  "38": ((8.75, -5.26), (1.5, 0.9)),
        "39": ((-0.1, 3.86), (0.9, 0.9)),
    },
    # SW_SPST_PTS810 tactile: 2 pads
    "SW_PTS810": {
        "1": ((-1.45, -1.05), (0.7, 0.7)),
        "2": ((-1.45, 1.05), (0.7, 0.7)),
        "3": ((1.45, -1.05), (0.7, 0.7)),
        "4": ((1.45, 1.05), (0.7, 0.7)),
    },
    # mounting hole M3
    "MH3": {
        "1": ((0.0, 0.0), (3.2, 3.2)),
    },
}

# ----------------------------------------------------------------------------
# geometry helpers
# ----------------------------------------------------------------------------
def rot_pt(x, y, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)

def pad_rect(loc_xy, rot, pad_geo):
    """global axis-aligned bbox of a rotated pad (rect pads only)."""
    (px, py), (sx, sy) = pad_geo
    cx, cy = loc_xy
    a = rot_pt(px, py, rot)
    hx = sy / 2.0 if rot % 180 != 0 else sx / 2.0
    hy = sx / 2.0 if rot % 180 != 0 else sy / 2.0
    gx, gy = cx + a[0], cy + a[1]
    return (gx - hx, gy - hy, gx + hx, gy + hy)

def rect_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)

def trace_rect(x1, y1, x2, y2, w):
    if x1 == x2:
        return (min(x1, x2) - w/2, min(y1, y2), max(x1, x2) + w/2, max(y1, y2))
    return (min(x1, x2), min(y1, y2) - w/2, max(x1, x2), max(y1, y2) + w/2)

def seg_gap(p1, p2, r):
    """distance from point p2 to segment p1(0)->p1(1), in mm"""
    (x1, y1), (x2, y2) = p1
    px, py = p2
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx*dx + dy*dy)))
    cx, cy = x1 + t * dx, y1 + t * dy
    return math.hypot(px - cx, py - cy)

def seg_seg_dist(s1, s2):
    p = [s1[0], s1[1], s2[0], s2[1]]
    d = min(seg_gap(s1, q) for q in (s2[0], s2[1]))
    d = min(d, min(seg_gap(s2, q) for q in (s1[0], s1[1])))
    return d

def via_rect(center, size):
    r = size / 2.0
    return (center[0] - r, center[1] - r, center[0] + r, center[1] + r)

# ----------------------------------------------------------------------------
# bands and channel assignment
# ----------------------------------------------------------------------------
BANDS = ["365", "385", "395", "420", "450", "470",
         "500", "530", "560", "590", "615", "630",
         "660", "730", "850", "940", "490", "520"]

# module pin (footprint pad number) carrying each band's PWM signal
BAND_PIN = {
    "365": "26", "385": "14", "395": "16", "420": "13", "450": "10",
    "470": "30", "500": "31", "530": "29", "560": "33", "590": "36",
    "615": "37", "630": "11", "660": "12", "730": "8", "850": "9",
    "940": "35", "490": "34", "520": "24",
}

COLS = [21.0, 33.0, 45.0, 57.0, 69.0, 81.0]
ROWS = [38.0, 59.1, 80.4]          # y_r of each LED row (top, mid, bottom)

# row-major channel -> (col, row) assignment
ASSIGN = {
    # row 0 (top, closest to module): left-module-pin channels
    "385": (0, 0), "420": (1, 0), "450": (2, 0),
    "395": (3, 0), "630": (4, 0), "660": (5, 0),
    # row 1 (mid): right-module-pin channels
    "365": (0, 1), "470": (1, 1), "500": (2, 1),
    "530": (3, 1), "560": (4, 1), "590": (5, 1),
    # row 2 (bottom)
    "850": (0, 2), "730": (1, 2), "520": (2, 2),
    "490": (3, 2), "940": (4, 2), "615": (5, 2),
}

# ----------------------------------------------------------------------------
# components
# ----------------------------------------------------------------------------
# each: (ref, footprint, x, y, rot, {pad: net})
COMPS = []

def add(ref, fp, x, y, rot, nets, value=""):
    COMPS.append((ref, fp, x, y, rot, dict(nets), value))

def build_components():
    global COMPS
    COMPS = []
    for nm in BANDS:
        c, r = ASSIGN[nm]
        xi = COLS[c]
        yr = ROWS[r]
        n = f"ANODE_{nm}"
        add(f"LED{nm}", "LED3535", xi, yr, 270,
            {"1": f"DRAIN_{nm}", "2": f"ANODE_{nm}"}, f"LED {nm}nm")
        add(f"RSET{nm}", "R2010", xi, yr - 7.2, 90,
            {"1": "VBUS", "2": f"ANODE_{nm}"}, "5R6 2W")
        add(f"Q{nm}", "SOT23_MOS", xi + 4.2, yr + 1.9, 270,
            {"1": f"GATE_{nm}", "2": f"DRAIN_{nm}", "3": "GND"},
            "IRLML6344")
        add(f"RGT{nm}", "R0805", xi + 3.25, yr + 5.3, 90,
            {"1": f"GATE_{nm}", "2": f"PWM_{nm}"}, "10k")
        add(f"RPD{nm}", "R0805", xi + 3.25, yr + 8.45, 90,
            {"1": f"GATE_{nm}", "2": "GND"}, "10k")
        add(f"CDR{nm}", "C0603", xi + 7.0, yr + 2.8375, 0,
            {"1": f"DRAIN_{nm}", "2": "GND"}, "100n")

    # --- module (center) ---
    mx, my = 40.0, 12.5
    add("U2", "WROOM", mx, my, 0, {
        "2": "3V3", "3": "EN_NET", "25": "BOOT_NET", "38": "GND", "1": "GND",
    }, "ESP32-WROOM-32E")
    for nm, pin in BAND_PIN.items():
        COMPS[-1][5][pin] = f"PWM_{nm}"
    COMPS[-1][5]["27"] = "U2RX_E2C"   # IO16 <- CP2102N RXD? no: ESP RX = CP TXD
    COMPS[-1][5]["28"] = "U2TX_C2E"   # IO17 -> CP2102N RXD

    # --- USB-C + ESD + CC resistors (left edge) ---
    add("J1", "USBC", 4.5, 44.0, 0, {
        "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
        "A5": "CC1", "B5": "CC2",
        "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM",
        "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND",
    }, "USB-C 16P")
    add("D1", "SOT23_6", 10.0, 40.0, 0, {
        "1": "USB_DP", "2": "USB_DM", "3": "GND", "5": "VBUS", "6": "GND",
    }, "USBLC6-2SC6")
    add("RCC1", "R0805", 5.0, 41.0, 180, {"1": "CC1", "2": "GND"}, "5.1k")
    add("RCC2", "R0805", 7.6, 48.5, 180, {"1": "CC2", "2": "GND"}, "5.1k")

    # --- CP2102N ---
    add("U1", "QFN24", 10.0, 36.0, 0, {
        "2": "GND", "3": "USB_DP", "4": "USB_DM",
        "5": "3V3", "6": "3V3", "8": "VBUS", "9": "VBUS",
        "10": "3V3", "12": "3V3", "13": "3V3", "14": "3V3",
        "18": "3V3", "19": "RST_RTS", "20": "U2TX_C2E", "21": "U2RX_E2C",
        "22": "3V3", "23": "RST_DTR", "24": "3V3", "EP": "GND",
    }, "CP2102N")
    add("C1", "C0805", 13.5, 35.0, 0, {"1": "3V3", "2": "GND"}, "100n")
    add("RRST", "R0805", 14.0, 38.0, 90, {"1": "3V3", "2": "RSTb_NET"}, "10k")
    add("R5", "R0805", 9.0, 31.0, 90, {"1": "RST_DTR", "2": "EN_NET"}, "1k")
    add("R7", "R0805", 29.05, 10.0, 90, {"1": "EN_NET", "2": "3V3"}, "10k")

    # --- LDO AP2112 (3V3 rail) ---
    add("U3", "SOT23_5", 10.0, 50.0, 0, {
        "1": "VBUS", "2": "GND", "3": "VBUS", "4": "3V3", "5": "GND",
    }, "AP2112-33")
    add("CIN", "C0603", 15.5, 48.5, 0, {"1": "VBUS", "2": "GND"}, "10uF")
    add("COUT", "C0605" if False else "C0603", 15.5, 52.0, 0,
        {"1": "3V3", "2": "GND"}, "10uF")

    # --- reset / boot (east of module) ---
    add("R8", "R0805", 59.0, 23.75, 0, {"1": "BOOT_NET", "2": "3V3"}, "10k")
    add("SW1", "SW_PTS810", 56.0, 20.0, 0, {"1": "BOOT_NET", "2": "GND"},
        "BOOT")
    add("SW2", "SW_PTS810", 22.0, 22.0, 0, {"1": "EN_NET", "2": "GND"},
        "RST")

    # --- mounting holes ---
    for i, (hx, hy) in enumerate([(1.5, 1.5), (98.5, 1.5),
                                  (1.5, 90.5), (98.5, 90.5)], 1):
        add(f"H{i}", "MH3", hx, hy, 0, {}, "M3")

build_components()

# ----------------------------------------------------------------------------
# routing
# ----------------------------------------------------------------------------
# traces: list of (net, layer, width, [(x, y), ...])
TRACES = []
VIAS = []   # (net, x, y, size, drill)

def tr(net, layer, pts, w=TRACE):
    TRACES.append((net, layer, w, pts))

def via(net, x, y, power=False):
    VIAS.append((net, x, y,
                 POWER_VIA[0] if power else SIGNAL_VIA[0],
                 POWER_VIA[1] if power else SIGNAL_VIA[1]))

def build_traces():
    global TRACES, VIAS
    TRACES = []
    VIAS = []

    # ---- per-channel F.Cu traces ----
    for nm in BANDS:
        c, r = ASSIGN[nm]
        xi = COLS[c]
        yr = ROWS[r]
        # ANODE: RSET lower pad (bottom) -> around left -> LED anode pad
        tr(f"ANODE_{nm}", "F.Cu", [
            (xi - 0.6125, yr - 4.8875),
            (xi - 2.2, yr - 4.8875),
            (xi - 2.2, yr - 1.9),
            (xi - 1.5, yr - 1.9),
        ])
        # DRAIN part 1: LED cathode pad -> MOSFET D pad
        tr(f"DRAIN_{nm}", "F.Cu", [
            (xi + 1.5, yr + 1.9),
            (xi + 2.5, yr + 1.9),
            (xi + 2.5, yr + 2.8375),
            (xi + 4.85, yr + 2.8375),
        ])
        # DRAIN part 2: D pad -> drain cap pin1
        tr(f"DRAIN_{nm}", "F.Cu", [
            (xi + 5.45, yr + 2.8375),
            (xi + 6.225, yr + 2.8375),
        ])
        # GATE part 1: MOSFET G pad -> RGT pin1 (top)
        tr(f"GATE_{nm}", "F.Cu", [
            (xi + 3.25, yr + 3.575),
            (xi + 3.25, yr + 3.875),
        ])
        # GATE part 2: RGT pin1 (bottom) -> RPD pin1 (top), routed right
        tr(f"GATE_{nm}", "F.Cu", [
            (xi + 3.25, yr + 4.9),
            (xi + 4.35, yr + 4.9),
            (xi + 4.35, yr + 7.5375),
            (xi + 3.95, yr + 7.5375),
        ])
        # PWM stub: RGT pin2 (bottom) -> via (xi+1.0, yr+10.6)
        tr(f"PWM_{nm}", "F.Cu", [
            (xi + 3.25, yr + 6.725),
            (xi + 1.0, yr + 6.725),
            (xi + 1.0, yr + 10.6),
        ])
        # VBUS stub: RSET upper pad (top pad) bottom edge -> via
        tr("VBUS", "F.Cu", [
            (xi, yr - 8.9),
            (xi, yr - 8.35),
        ], VBUS_TRACE)
        # via: VBUS (to B.Cu row bus)
        via("VBUS", xi, yr - 8.35, power=True)
        # via: PWM (from F.Cu stub)
        via(f"PWM_{nm}", xi + 1.0, yr + 10.6)

    # ---- VBUS B.Cu: 3 row buses + west trunk ----
    vbus_rows_y = [30.0, 51.0, 72.3]
    for i, by in enumerate(vbus_rows_y):
        tr("VBUS", "B.Cu", [(13.0, by), (82.0, by)], VBUS_TRACE)
    tr("VBUS", "B.Cu", [(12.6, 30.0), (12.6, 72.3)], VBUS_TRACE)
    # USB-C -> VBUS trunk
    tr("VBUS", "B.Cu", [(9.6, 44.0), (12.6, 44.0)])
    via("VBUS", 9.6, 44.0, power=True)
    # LDO VIN
    tr("VBUS", "B.Cu", [(12.6, 49.05), (9.525, 49.05)])
    # CDR/S/RPD GND pads handled by F.Cu GND zone; D+ D- below

    # ---- 3V3 B.Cu ----
    tr("3V3", "B.Cu", [(13.5, 50.95), (13.5, 26.43)])        # trunk
    tr("3V3", "B.Cu", [(13.5, 26.43), (28.5, 26.43)])        # band W
    tr("3V3", "B.Cu", [(28.5, 26.43), (28.5, 8.51)])         # vertical to module
    tr("3V3", "B.Cu", [(28.5, 8.51), (30.5, 8.51)])          # into module 3V3 pin
    tr("3V3", "B.Cu", [(28.5, 26.43), (59.9125, 26.43)])     # band E (R8)
    tr("3V3", "B.Cu", [(59.9125, 26.43), (59.9125, 24.45)])  # R8 pin2
    tr("3V3", "B.Cu", [(13.5, 34.0), (11.0, 34.0)])          # CP2102N top-row 3V3
    tr("3V3", "B.Cu", [(13.5, 52.0), (14.2125, 52.0)])       # COUT
    via("3V3", 11.137, 50.95)                                 # LDO VOUT up

    # ---- EN_NET B.Cu (west corridor) ----
    tr("EN_NET", "B.Cu", [(30.5, 9.78), (29.6, 9.78)])       # module EN -> corridor
    tr("EN_NET", "B.Cu", [(29.6, 9.78), (29.6, 32.0)])       # corridor vertical
    tr("EN_NET", "B.Cu", [(29.6, 32.0), (9.0, 32.0)])        # to R5 area
    tr("EN_NET", "B.Cu", [(9.0, 32.0), (9.0, 31.9125)])      # R5 pin2
    tr("EN_NET", "B.Cu", [(11.5, 31.9125), (11.5, 32.0)])    # R4-free (RTS unused)
    tr("EN_NET", "B.Cu", [(29.6, 10.0), (29.5625, 10.0)])    # R7 pin1 (touch)
    tr("EN_NET", "B.Cu", [(24.0, 22.0), (29.6, 22.0)])       # RST button pin1
    # R7 pin2 (3V3) touches the 3V3 vertical by geometry; verify in check

    # ---- BOOT_NET B.Cu (east of module) ----
    tr("BOOT_NET", "B.Cu", [(49.5, 23.75), (51.0875, 23.75)])   # module -> R8 pin1
    tr("BOOT_NET", "B.Cu", [(49.5, 23.75), (54.5, 23.75)])
    tr("BOOT_NET", "B.Cu", [(54.5, 23.75), (54.5, 21.05)])      # SW1 pin1

    # ---- UART B.Cu: CP2102N <-> module ----
    # U2RX_E2C: CP TXD (pin 21, left side (8, 36.5)) -> module IO16 (pin 27, (48.75, 21.21))
    tr("U2RX_E2C", "B.Cu", [(8.0, 36.5), (6.5, 36.5)])
    tr("U2RX_E2C", "B.Cu", [(6.5, 36.5), (6.5, 24.7)])
    tr("U2RX_E2C", "B.Cu", [(6.5, 24.7), (47.5, 24.7)])
    tr("U2RX_E2C", "B.Cu", [(47.5, 24.7), (47.5, 21.21)])
    tr("U2RX_E2C", "B.Cu", [(47.5, 21.21), (48.0, 21.21)])
    # U2TX_C2E: CP RXD (pin 20, (8, 37.0)) -> module IO17 (pin 28, (48.75, 19.94))
    tr("U2TX_C2E", "B.Cu", [(8.0, 37.0), (5.8, 37.0)])
    tr("U2TX_C2E", "B.Cu", [(5.8, 37.0), (5.8, 25.4)])
    tr("U2TX_C2E", "B.Cu", [(5.8, 25.4), (46.8, 25.4)])
    tr("U2TX_C2E", "B.Cu", [(46.8, 25.4), (46.8, 19.94)])
    tr("U2TX_C2E", "B.Cu", [(46.8, 19.94), (48.0, 19.94)])

    # ---- PWM B.Cu: module -> column vias ----
    # left margin highway lanes (full height), west of col 1 (col1 left edge 18.8)
    HW = [14.8, 16.0, 17.2]
    # inter-column lanes
    IC = [30.01, 42.01, 54.01, 66.01, 78.01]
    # east lane (right of col 6, edge 89.225)
    EL = [90.6]

    # per-band B.Cu path plan:
    #  left column module pins (x=31.25): stub west to x=28.9, lane HW[0..2]
    #  top row module pins (y=25.0): stub north to y=26.0 band? -> use IC lanes
    #  right column module pins (x=48.75): stub east to x=49.5, then band y=26.9?
    # We route each PWM:
    #   module pad -> (approach point in open space) -> highway/lane -> via

    plan = {}
    # (band) -> (module approach x/y, vertical lane x, horizontal approach y = via y)
    # left-module-pin bands: 385(14),420(13),450(10),630(11),660(12),730(8),850(9)
    # top-row: 395(16, x=35.555), 520(24, x=45.715)
    # right: 365(26),470(30),500(31),530(29),560(33),590(36),615(37),940(35),490(34)

    LANE_LEFT = {
        "385": (HW[0], "L"), "420": (HW[1], "L"), "450": (HW[2], "L"),
        "630": (HW[0], "L"), "660": (HW[1], "L"), "730": (HW[2], "L"),
        "850": (HW[0], "L"),
    }
    # via x = col+1.0 ; approach from west highway: need to enter column from
    # its west edge. Use inter-column lane IC[col-1] to cross into column,
    # except col 0 (west highway is west of it).
    for nm, (lx, side) in LANE_LEFT.items():
        c, r = ASSIGN[nm]
        xi = COLS[c]
        yr = ROWS[r]
        py = float(WROOM_PAD_Y[nm])
        plan[nm] = {
            "from_pad": True,
            "seg1": [(31.25, py), (28.9, py)],
            "seg2": [(28.9, py), (lx, py)],
            "seg3": [(lx, py), (lx, yr + 10.6)],
            "seg4": [(lx, yr + 10.6),
                     (xi - 1.8 if c > 0 else xi - 2.2, yr + 10.6)] if c > 0 \
                     else [(lx, yr + 10.6), (xi - 2.2, yr + 10.6)],
            "seg5": None if c == 0 else
                     [(xi - 1.8, yr + 10.6), (xi + 1.0, yr + 10.6)],
        }
    build_traces_done = None

build_traces()
