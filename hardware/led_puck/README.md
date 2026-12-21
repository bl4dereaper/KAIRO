# Kairo Puck (in progress)

Round two-board LED light unit. One puck carries all 16 bands, two lensed emitters per band.
Default rig is 2 pucks, up to 6 on one chain.

## Status

| Part | State |
|---|---|
| LED board `pcb/led_board/` | Laid out. KiCad DRC clean. Not ordered, see "Before ordering". |
| Controller board `pcb/controller/` | Electrically routed: 0 unconnected items and 0 dangling tracks; 16 band mappings checked. J3/J4 moved to y=-69.2 to clear the three connector courtyard overlaps; regeneration running, fab export pending the clean DRC. Not ordered or bench-tested. |
| Firmware `firmware/kairo_puck/` | Written. Compiles, protocol logic tested on the PC. Never run on hardware. |
| Enclosure | Not started. |

## LED board (KPL-01)

- Dia 164 mm, 1-layer aluminium MCPCB, 32 x 3535 LEDs on a 22 mm grid.
- Each band is a series pair: LED A at (-x, y), LED B at (+x, y).
- J1 (left edge) carries the 16 anode feeds, J2 (right edge) the 16 cathode
  returns. Both are 2.0 mm 16-pin through-hole headers (`PinHeader_1x16
  _P2.00mm_Vertical`): the pins drop through this board and snap straight
  into the matching `PinSocket_1x16_P2.00mm` on the controller below -- no
  crimped leads, no harness. Every band is separately accessible, so the
  controller decides how many bands can be lit at once.
- Pin 1 of J1 is at the south end, J2 at the north end; pin n of each socket
  mates pin n of each header, so the pad->band map is identical on both
  boards (see `pcb/controller/ctl_design.py`).
- One LEDiL ROSE-UV-G3 silicone lens per LED (21.57 mm square holder, two
  location pins at +-7.5 mm).
- LED thermal pads are electrically isolated. No live backside, no gasket.
- 6 x M3 mounting holes.
- The 4 cable slots are gone with the harness: the boards connect
  pin-to-pin through the stack.
- Two land patterns: Luminus SST-10 (thermal pad 1.0 mm wide) and Cree XP /
  Nichia 219 (thermal pad 1.3 mm wide) for the 500, 560, 590 and 615 nm bands.

### Emitters

| Band | Part | Notes |
|---|---|---|
| 365, 385, 395, 420 | Luminus SST-10-UV | 365 nm max 1 A, the others 1.5 A |
| 450 / 470 / 530 | Luminus SST-10-B / -SB / -G | |
| 500 | Nichia NCSE219B-V1 (bluish green) | Dominant wavelength about 505 nm at 350 mA, 500 nm at 700 mA. Max 1.2 A |
| 560 | Lumixtar WL-3P3535EP120YG-560 | Peak 560-563 nm, about 38 nm wide (maker's test report, measured at 60 mA). Not a distributor part. Land pattern and maximum current not published |
| 590 | Cree XP-E2 amber, XPEBAM-L1-0000-00B03 | Dominant 590-595 nm. Max 1.5 A |
| 615 | Cree XP-E2 red-orange, XPEBRO-L1-0000-00C01 | Dominant 610-620 nm. Max 1.5 A |
| 630 / 660 / 730 | Luminus SST-10-R / -DR / -FR | |
| 850, 940 | Luminus SST-10-IR | Max 1.5 A |

No narrow 560 nm emitter was found from Cree, Nichia, Luminus, Lumileds or
Osram. Their nearest parts are phosphor-converted (lime, about 100 nm wide)
or true green at about 525 nm.

Rebuild and check: `pcb/led_board/build.sh` (generates the board, runs KiCad
DRC, plots gerbers, drill, placement file and `led_board.svg`).

## Controller board (KPC-01)

- Dia 164 mm, 2-layer FR4, same 4 x M3 hole pattern (+-53, +-53) as the LED board.
- XIAO ESP32-S3 (USB), MCP23017 + 2 x TBD62083AFWG driving 16 DMP3099L band switches.
- Two AL8860 (TSOT25) constant-current drivers, groups A and B, 0.1 ohm sense
  = 1 A nominal, dimmed by a filtered PWM on CTRL.
  - A: 365, 395, 450, 500, 560, 615, 660, 940 nm
  - B: 385, 420, 470, 530, 590, 630, 730, 850 nm
  - One A band and one B band can be lit together. Two bands of the same group cannot.
- 24 V in and RS-485 on two paralleled 4-pin 4.20 mm Mini-Fit Jr single-row
  chain connectors (24V, GND, A, B), solder jumper JP1 for the 120 ohm
  terminator.
- Snap-together: J1/J2 are 2.0 mm 16-pin sockets (`PinSocket_1x16_P2.00mm
  _Vertical`) on the front, in the exact same x/y and rotation as the LED
  board's pin headers, so the puck assembly drops the LED board straight
  onto this board -- pin n into pin n -- and the six M3 standoffs hold the
  stack. No crimped leads, no cable slots, nothing passes round the outside.
- The board mounts parts-up, front facing the LED board's back.
- The gap between the boards is now set by the connector stack, not the
  standoffs: pick header pin length and socket height so the pins engage
  fully at the chosen standoff height (the M3 holes are clearance for
  this, not spacers in tension). 15 mm standoffs were the old guess.
- `band_map.json` gives group, MCP23017 port and bit per band for the firmware.

Rebuild and check: `pcb/controller/build.sh`. Parts and netlist live in
`ctl_design.py`; `generate_controller.py` places, routes and writes the board,
`bom.csv`, `band_map.json` and the firmware's `band_map.h`.

`build.sh` runs two checks: KiCad DRC, and `check_netlist.py`, which reads the
routed board and follows every band from its MCP23017 pin through the driver chip
and gate resistor to its switch and J1 pin, then compares that with the band
map, the LED board connectors and the driver groups.

Checked against datasheets: AL8860 pinout and CTRL range, DMP3099L pinout and
gate rating (about -11.5 V applied, +-20 V allowed), inductor SRR1260-101M
(100 uH, 1.7 A rated against 1.2 A peak), MCP23017 (SOIC-28 pins, address
0x20), THVD1420 (pins, 3.3 V supply), R-78E5.0-0.5 (pins, 7-28 V in), XIAO
ESP32-S3 pin order and GPIO numbers, TBD62083AFWG (pins, switches on at 2.5 V).
Diode and LED polarity follow the KiCad footprints (pad 1 = cathode).

The switch-driver chip was changed on paper from ULN2803ADW to Toshiba
TBD62083AFWG. TI no longer lists the 18-pin ULN2803A; its successor
ULN2803CDW is 20-pin with a different pinout and does not fit this board.

Open before ordering the controller:

1. No ERC has been run. The netlist lives in `ctl_design.py`.
2. TBD62083AFWG: check Toshiba's land pattern against the SOIC-18W footprint
   (same pitch and lead span, body may be about 1 mm longer), that it is in
   stock, and that its inputs hold the switches off while the MCP23017 pins
   are still inputs at power-up. The datasheet shows input current to ground,
   which implies a pull-down, but does not state it.
3. A first schematic is generated by `kicad/controller/generate_schematic.py`
   and checked by opening `KPC-01.kicad_sch` in KiCad. Run ERC there.
4. Driver heat is an estimate only: about 0.1 W conduction loss at 1 A,
   switching loss not included. The datasheet prefers the larger package at
   high current.
5. Supply must be a regulated 24 V. The 5 V converter is rated to 28 V and
   the surge diode only clamps at about 42 V.
6. With 6 pucks, all the 24 V current passes through the chain
   connectors and the 2 mm pass-through track. Six pucks draw about 4 A;
   check the connector and track rating before ordering.
7. `bom.csv` has rough distributor notes (value, footprint, part number / stock
   note), not verified against live stock or pricing.

## Firmware (`firmware/kairo_puck/`)

- Same lines Kairo already sends (`NNN,II`, `0,0`), so the app needs no change.
  `ON NNN II` / `OFF NNN` add or remove a band for two-at-once use.
- 100 % means the band's own current limit, `MAX_MA` in `puck_logic.h`: 500 or
  700 mA, below every datasheet maximum found so far. The 420-470, 530 and
  630-730 nm parts are still unchecked and sit at 500 mA.
- Lowest current is 150 mA. Below that the driver would switch faster than
  its 1 MHz limit (calculated from the datasheet equations, not measured).
- The puck with a PC on its USB port leads; the others copy it over RS-485 and
  go dark after 2 s of silence.
- Over 70 C on the LED board sensor everything goes off. With no sensor
  fitted there is no thermal cut-out.

Build: `arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3 firmware/kairo_puck`
Logic test: `clang++ -std=c++17 -o /tmp/puck_test firmware/test_logic.cpp && /tmp/puck_test`

Not done: bench calibration of current against the CTRL signal, and any test
on real hardware.

## Before ordering

1. 560 nm: get the Lumixtar datasheet (land pattern, polarity mark, maximum
   current) and check it against the XP land pattern, or pick another part.
2. Stock and price of the Nichia, Cree and Lumixtar parts were not checked.
3. Check the anode side of each part against its datasheet. The footprint
   assumes anode on the left seen from the lens side.
4. Check the lens holder pin spacing (15 mm) against LEDiL's 3D model. It was
   read off the datasheet drawing, which does not label it clearly.
5. Confirm a distributor stocks the ROSE-UV lenses in small quantities, and
   that the lens suits the Cree and Nichia dome shapes.
6. Pick real 2.0 mm header and socket parts (pin length, socket height,
   current rating) so the J1/J2 stack mates at the chosen standoff height;
   the board footprints are the KiCad library nominal.
