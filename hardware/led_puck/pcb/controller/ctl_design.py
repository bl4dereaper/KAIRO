"""Kairo Puck controller board (KPC-01): parts, placement and netlist.

Coordinates are mm, board centre = origin, y up, seen from the component
(rear) side.  Two LED drivers (groups A and B); each lights one of its 8
bands at a time, so any A band can be lit together with any B band.
"""
R_BOARD = 82.0
HOLES = [(-53, 53), (53, 53), (-53, -53), (53, -53)]

# LED board connector pinouts (pin 1..16), from generate_led_board.py
BANDS_J1 = [850, 940, 630, 660, 730, 560, 590, 615, 530, 500, 470, 450, 420, 395, 385, 365]
BANDS_J2 = [365, 385, 395, 420, 450, 470, 500, 530, 615, 590, 560, 730, 660, 630, 940, 850]


def group(band):
    """Odd J1 pins are group B, even pins group A."""
    return "B" if BANDS_J1.index(band) % 2 == 0 else "A"


FP = {  # key -> (library, footprint)
    "R": ("Resistor_SMD", "R_0603_1608Metric"), "R1206": ("Resistor_SMD", "R_1206_3216Metric"),
    "C": ("Capacitor_SMD", "C_0603_1608Metric"), "C1206": ("Capacitor_SMD", "C_1206_3216Metric"),
    "C1210": ("Capacitor_SMD", "C_1210_3225Metric"), "CP": ("Capacitor_SMD", "CP_Elec_8x10"),
    "SOT23": ("Package_TO_SOT_SMD", "SOT-23"), "TSOT5": ("Package_TO_SOT_SMD", "TSOT-23-5"),
    "SOIC8": ("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm"), "SOIC18": ("Package_SO", "SOIC-18W_7.5x11.6mm_P1.27mm"),
    "SOIC28": ("Package_SO", "SOIC-28W_7.5x17.9mm_P1.27mm"), "L": ("Inductor_SMD", "L_Bourns_SRR1260"),
    "SMA": ("Diode_SMD", "D_SMA"), "SMB": ("Diode_SMD", "D_SMB"), "SOD123": ("Diode_SMD", "D_SOD-123"),
    "FUSE": ("Fuse", "Fuse_1812_4532Metric"), "R78": ("Converter_DCDC", "Converter_DCDC_RECOM_R-78E-0.5_THT"),
    "MC4": ("Connector_Phoenix_MC", "PhoenixContact_MC_1,5_4-G-3.81_1x04_P3.81mm_Horizontal"),
    "PH16": ("Connector_JST", "JST_PH_B16B-PH-K_1x16_P2.00mm_Vertical"),
    "PS16": ("Connector_PinSocket_2.00mm", "PinSocket_1x16_P2.00mm_Vertical"),
    "PH2": ("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical"),
    "LED": ("LED_SMD", "LED_0603_1608Metric"), "JP": ("Jumper", "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"),
    "XIAO": ("Kairo", "XIAO-ESP32-S3-DIP"),
}
P = {}  # ref -> dict(fp, value, x, y, rot, nets{pad: net})


def add(ref, fp, value, x, y, rot=0, nets=None):
    P[ref] = dict(fp=fp, value=value, x=x, y=y, rot=rot, nets={str(k): v for k, v in (nets or {}).items()})


# --- LED board connectors ------------------------------------------------
# Snap-together: 2.0 mm 16-pin sockets on the FRONT (parts-up side, facing the
# LED board above) that the LED board's PinHeader_1x16_P2.00mm pins drop
# straight into -- no cable harness, no cable slots.  J1 (anodes) on the LEFT,
# J2 (cathodes) on the RIGHT, both on the equator; placement (and pin 1
# direction) matches generate_led_board.py exactly, so pin n of the socket
# mates with pin n of the header and the pad->band map is unchanged.
# (An earlier rev had these on the BACK for a parts-down mount that no
# longer clears the base plate -- the assembly is parts-up now.)
BACK = ()
add("J1", "PS16", "2.0mm 16P socket, anodes", -73.35, -15, 180, {n + 1: "A%d" % b for n, b in enumerate(BANDS_J1)})
add("J2", "PS16", "2.0mm 16P socket, cathodes", 73.35, 15, 0, {n + 1: "K" + group(b) for n, b in enumerate(BANDS_J2)})

# --- 16 band switches: P-FET + gate pull-up + gate series resistor --------
BANDMAP = {}  # band -> dict(group, port, bit)
for pin in range(1, 17):
    band, y = BANDS_J1[pin - 1], -15 + 2 * (pin - 1)
    odd = pin % 2 == 1
    x, grp = (67.0, "B") if odd else (56.4, "A")
    k = (15 - pin) // 2 + 1 if odd else (16 - pin) // 2 + 1    # channel 1..8, top to bottom
    drv = "DA%d" % k if odd else "DB%d" % k                    # ULN output net
    add("Q%d" % pin, "SOT23", "DMP3099L", x, y, 0, {1: "G%d" % pin, 2: "LEDP_" + grp, 3: "A%d" % band})
    add("RA%d" % pin, "R", "10k", x - 3.4, y, 90, {1: "LEDP_" + grp, 2: "G%d" % pin})
    add("RB%d" % pin, "R", "10k", x - 6.2, y, 0, {1: drv, 2: "G%d" % pin})
    BANDMAP[band] = dict(group=grp, port="A" if odd else "B", bit=8 - k)

# --- port expander + open-collector drivers -------------------------------
# U3/U4: Toshiba TBD62083AFWG (18-pin: 1-8 in, 9 GND, 10 COMMON, 11-18 = O8..O1).
# TI's 18-pin ULN2803ADW is gone; its successor ULN2803CDW is 20-pin with another pinout.
# pin 11 and 14 are NC on the MCP23017-E/SO package: leave them unconnected
mcp = {9: "3V3", 10: "GND", 12: "SCL", 13: "SDA", 15: "GND", 16: "GND", 17: "GND", 18: "MRST"}
ua, ub = {9: "GND"}, {9: "GND"}
for k in range(1, 9):
    mcp[29 - k], ua[k], ua[19 - k] = "PA%d" % k, "PA%d" % k, "DA%d" % k   # GPA(8-k) -> U3 ch k
    mcp[9 - k], ub[k], ub[19 - k] = "PB%d" % k, "PB%d" % k, "DB%d" % k    # GPB(8-k) -> U4 ch k
add("U2", "SOIC28", "MCP23017-E/SO", 20, 0, 270, mcp)
add("U3", "SOIC18", "TBD62083AFWG", 40, -10, 0, ua)
add("U4", "SOIC18", "TBD62083AFWG", 40, 10, 0, ub)
add("C1", "C", "100n", 18, 9, 0, {1: "3V3", 2: "GND"})
add("R1", "R", "10k", 14, -9, 90, {1: "3V3", 2: "MRST"})
add("R2", "R", "4k7", 9, 9, 90, {1: "3V3", 2: "SDA"})
add("R3", "R", "4k7", 6, 9, 90, {1: "3V3", 2: "SCL"})

# --- two constant-current drivers (AL8860, 1 A max, analog dimming) -------
for g, cx, cy, n in (("A", 28, 38, 1), ("B", 44, -38, 2)):   # B sits clear of the chain parts
    add("U%d" % (5 + n), "TSOT5", "AL8860WT-7", cx, cy, 0,
        {1: "SW" + g, 2: "GND", 3: "CT" + g, 4: "LEDP_" + g, 5: "V24"})
    add("RS%d" % n, "R1206", "0R1 1%", cx + 3.8, cy, 90, {1: "LEDP_" + g, 2: "V24"})
    add("C%d" % (10 + n), "C1210", "10u 50V X7R", cx + 0.5, cy + 5.2, 0, {1: "V24", 2: "GND"})
    add("D%d" % n, "SMA", "B240A", cx - 6.8, cy + 2.0, 0, {1: "V24", 2: "SW" + g})
    # 100 uH (top of the datasheet's 33-100 uH range): lowest switching frequency when dimmed
    add("L%d" % n, "L", "SRR1260-101M", cx - 13.5, cy - 9.5, 0, {1: "K" + g, 2: "SW" + g})
    add("C%d" % (12 + n), "C1206", "1u 50V", cx + 6.5, cy - 5.5, 0, {1: "LEDP_" + g, 2: "K" + g})
    add("R%d" % (10 + n), "R", "1k", cx - 4.6, cy - 1.6, 0, {1: "PWM" + g, 2: "CT" + g})
    add("C%d" % (14 + n), "C", "1u", cx - 1.3, cy - 3.8, 0, {1: "CT" + g, 2: "GND"})
    add("R%d" % (12 + n), "R", "10k", cx - 7.9, cy - 1.6, 0, {1: "PWM" + g, 2: "GND"})

# --- controller module, power, chain link ---------------------------------
add("U1", "XIAO", "XIAO ESP32-S3", -22, -62, 270,
    {1: "PWMA", 2: "PWMB", 4: "NTC", 5: "SDA", 6: "SCL", 7: "TX", 8: "RX", 9: "DE", 11: "STAT",
     12: "3V3", 13: "GND", 14: "VUSB"})
chain = {1: "VBUS24", 2: "GND", 3: "RSA", 4: "RSB"}
add("J3", "MC4", "MC 1,5/4-G-3,81 chain", -5.715, -75, 0, chain)
add("J4", "MC4", "MC 1,5/4-G-3,81 chain", 14.285, -75, 0, chain)
add("F1", "FUSE", "PTC 2A 33V", -2, -54.5, 0, {1: "VBUS24", 2: "V24"})
add("D3", "SMB", "SMBJ26A", 6.2, -53, 0, {1: "V24", 2: "GND"})
add("C20", "CP", "100u 35V", 16.5, -49.5, 0, {1: "V24", 2: "GND"})
add("PS1", "R78", "R-78E5.0-0.5", -18, -45, 0, {1: "V24", 2: "GND", 3: "5V"})
add("C21", "C1210", "10u 50V X7R", -5.5, -46.5, 0, {1: "V24", 2: "GND"})
add("C22", "C1206", "10u 16V", -26.5, -44, 0, {1: "5V", 2: "GND"})
add("D4", "SOD123", "B5819W", -36.5, -52, 0, {1: "VUSB", 2: "5V"})
add("U5", "SOIC8", "THVD1420 / MAX3485", 8, -39, 0,
    {1: "RX", 2: "DE", 3: "DE", 4: "TX", 5: "GND", 6: "RSA", 7: "RSB", 8: "3V3"})
add("C23", "C", "100n", 8, -34.5, 0, {1: "3V3", 2: "GND"})
add("R20", "R", "10k", 1.5, -39, 90, {1: "DE", 2: "GND"})
add("R21", "R1206", "120R", 17, -35.5, 0, {1: "RSA", 2: "TERM"})
add("JP1", "JP", "terminate", 17, -40.5, 0, {1: "TERM", 2: "RSB"})
add("J5", "PH2", "B2B-PH-K NTC 10k", -72, 34, 0, {1: "NTC", 2: "GND"})
add("R22", "R", "10k 1%", -45, 25, 0, {1: "3V3", 2: "NTC"})
add("LED1", "LED", "green", -42, -38, 0, {1: "GND", 2: "STATK"})
add("R23", "R", "1k", -42, -41.5, 0, {1: "STAT", 2: "STATK"})

# Wide pre-placed tracks for the chain pass-through: (net, layer, width, points)
PRE = [("VBUS24", "F", 2.0, [(-5.715, -66), (-5.715, -60), (14.285, -60), (14.285, -66)]),
       ("GND", "B", 2.0, [(-1.905, -66), (-1.905, -57), (18.095, -57), (18.095, -66)])]
