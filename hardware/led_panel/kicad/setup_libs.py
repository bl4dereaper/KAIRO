#!/usr/bin/env python3
"""Write KiCad 10 user-level library tables pointing at the cloned official
libraries (no sudo needed). Run once."""
import json, os

BASE = os.path.expanduser("~/Library/Application Support/kicad")
CFG = os.path.join(BASE, "10.0")
os.makedirs(CFG, exist_ok=True)

KICAD_FOOTPRINTS = os.path.join(BASE, "kicad-footprints")
KICAD_SYMBOLS = os.path.join(BASE, "kicad-symbols")

def table(name, nick, uri, descr=""):
    return {
        "name": name,
        "nickname": nick,
        "uri": uri,
        "options": {},
        "descr": descr,
    }

# Footprint libraries: every *.pretty dir in the cloned repo
fp_tables = []
for d in sorted(os.listdir(KICAD_FOOTPRINTS)):
    if d.endswith(".pretty"):
        fp_tables.append(table(d[:-7], d[:-7], f"file://{os.path.join(KICAD_FOOTPRINTS, d)}"))

# Symbol libraries: every *.kicad_symdir in the cloned repo
sym_tables = []
for d in sorted(os.listdir(KICAD_SYMBOLS)):
    if d.endswith(".kicad_symdir"):
        sym_tables.append(table(d[:-12], d[:-12],
                                f"file://{os.path.join(KICAD_SYMBOLS, d)}"))

footprint_libs = {
    "version": 3,
    "plugins": {},
    "tables": fp_tables,
}
symbol_libs = {
    "version": 3,
    "plugins": {},
    "tables": sym_tables,
}

with open(os.path.join(CFG, "footprint-libraries.json"), "w") as f:
    json.dump(footprint_libs, f, indent=2)
with open(os.path.join(CFG, "symbol-libraries.json"), "w") as f:
    json.dump(symbol_libs, f, indent=2)

print(f"wrote {len(fp_tables)} footprint libs, {len(sym_tables)} symbol libs -> {CFG}")
