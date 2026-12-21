#!/bin/bash
# Kairo Puck controller board: generate -> fill zones -> KiCad DRC -> fab files.
set -euo pipefail
cd "$(dirname "$0")"
KICAD="/Applications/KiCad.kicad/KiCad.app/Contents"
CLI="$KICAD/MacOS/kicad-cli"
PY="$KICAD/Frameworks/Python.framework/Versions/3.9/bin/python3"
BOARD=KairoPuckCtl.kicad_pcb

rm -f "$BOARD"      # a crashed generator must not leave the old board to be checked
"$PY" generate_controller.py 2> >(grep -v "wxApp\|assert \"" >&2) || echo "GENERATOR REPORTED UNROUTED NETS"
[ -f "$BOARD" ] || { echo "GENERATOR FAILED: no board written"; exit 1; }
"$CLI" pcb drc --refill-zones --save-board --severity-all --format report -o drc_report.txt "$BOARD" >/dev/null
grep -E "^\*\* Found" drc_report.txt
"$CLI" pcb drc --severity-all --format json -o drc_report.json "$BOARD" >/dev/null
"$PY" check_drc.py drc_report.json
"$PY" check_netlist.py 2>/dev/null | grep -E "MISMATCH|netlist trace"

rm -rf gerbers && mkdir gerbers
"$CLI" pcb export gerbers -o gerbers/ -l F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.SilkS,B.SilkS,Edge.Cuts "$BOARD" >/dev/null
"$CLI" pcb export drill -o gerbers/ --format excellon --excellon-units mm "$BOARD" >/dev/null
"$CLI" pcb export pos -o gerbers/KairoPuckCtl-pos.csv --format csv --units mm --side front "$BOARD" >/dev/null
"$CLI" pcb export svg -o controller.svg -l F.Cu,B.Cu,F.SilkS,F.Fab,Edge.Cuts --mode-single \
  --page-size-mode 2 --exclude-drawing-sheet "$BOARD" >/dev/null
rm -f kairo_puck_ctl_fab.zip && (cd gerbers && zip -q ../kairo_puck_ctl_fab.zip *)
