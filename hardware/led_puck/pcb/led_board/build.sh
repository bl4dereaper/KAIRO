#!/bin/bash
# Kairo Puck LED board: generate -> KiCad DRC -> fab files.
# The DRC result is the only authority on whether the board is clean.
set -euo pipefail
cd "$(dirname "$0")"
KICAD="/Applications/KiCad.kicad/KiCad.app/Contents"
CLI="$KICAD/MacOS/kicad-cli"
PY="$KICAD/Frameworks/Python.framework/Versions/3.9/bin/python3"
BOARD=KairoPuckLed.kicad_pcb

if [ "${1:-}" != "--no-generate" ]; then
  "$PY" generate_led_board.py 2> >(grep -v "wxApp\|assert" >&2)
fi

"$CLI" pcb drc --severity-all --format report -o drc_report.txt "$BOARD" || true
grep -E "^\*\* Found" drc_report.txt

rm -rf gerbers && mkdir gerbers
"$CLI" pcb export gerbers -o gerbers/ -l F.Cu,F.Mask,F.Paste,F.SilkS,Edge.Cuts "$BOARD" >/dev/null
"$CLI" pcb export drill -o gerbers/ --format excellon --excellon-units mm "$BOARD" >/dev/null
"$CLI" pcb export pos -o gerbers/KairoPuckLed-pos.csv --format csv --units mm --side front "$BOARD" >/dev/null
"$CLI" pcb export svg -o led_board.svg -l F.Cu,F.SilkS,F.Fab,Edge.Cuts --mode-single \
  --page-size-mode 2 --exclude-drawing-sheet "$BOARD" >/dev/null
rm -f kairo_puck_led_fab.zip && (cd gerbers && zip -q ../kairo_puck_led_fab.zip *)
ls gerbers
