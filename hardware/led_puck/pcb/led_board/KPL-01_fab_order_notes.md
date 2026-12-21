# KPL-01 (Kairo Puck LED board) - fab order notes

Prepared from the files in `pcb/led_board/` (board, generator, DRC report,
Gerbers exported 2026-12-17 10:43). Not a substitute for the fab's own data
entry form - use it to fill that in.

## Order specification

| Item | Value |
|---|---|
| Board | KairoPuckLed (KPL-01), Rev "rev?" (unset in the .gbrjob) |
| Shape | Disc dia 164.0 mm (Edge.Cuts circle, centre 100,100 mm in the file) |
| Layers | 1 copper (top) |
| Substrate | Aluminium-core MCPCB, total thickness 1.6 mm |
| Copper weight | 1 oz (35 um) |
| Isolation | Dielectric between copper and aluminium; LED thermal pads are electrically isolated - ask for the breakdown voltage (>= 2 kV is typical) |
| Surface finish | ENIG (flat pads for the 3535 LED land) |
| Solder mask | White, top; no mask on bottom copper needed (there is none) |
| Legend | Black, top only (band labels, "+" polarity, board name, J1/J2) |
| Holes | 32 x 0.80 mm PTH (J1/J2, 16 + 16), 64 x 2.20 mm NPTH (lens pins), 6 x 3.20 mm NPTH (M3 mounting) |
| Vias | None |
| Stencil | Top side, F_Paste provided (pad-sized openings, no aperture reduction) |

## Files in the package (gerbers/, zipped in kairo_puck_led_fab.zip, 11 files)

- KairoPuckLed-F_Cu.gtl - top copper: 32 LED land sets, thermal spreaders, all tracks
- KairoPuckLed-F_Mask.gts - mask openings
- KairoPuckLed-F_Paste.gtp - paste
- KairoPuckLed-F_Silkscreen.gto - legend
- KairoPuckLed-Edge_Cuts.gm1 - 164.0 mm circle (0.1 mm line)
- KairoPuckLed.drl - Excellon, mm: 32 x 0.800 plated, 64 x 2.200 NPTH, 6 x 3.200 NPTH
- KairoPuckLed-pos.csv - placement (mm, front); D1..D32, J1, J2
- KairoPuckLed-job.gbrjob - job file (see warning below)
- KairoPuckLed-B_Cu.gbl / -B_Mask.gbs / -B_Silkscreen.gbo - see warning below

## Warning: the .gbrjob describes a 2-layer FR4 board

Because the KiCad project carries both F.Cu and B.Cu layers (the through-hole
headers force B.Cu to exist), the exported job file says:

  LayerNumber 2, BoardThickness 1.6, Finish None,
  dielectric "FR4" 1.51 mm between F.Cu and B.Cu

and the package includes a bottom copper Gerber (KairoPuckLed-B_Cu.gbl),
bottom mask and an empty bottom legend. The B_Cu Gerber contains nothing but
the 32 through-hole pads of J1/J2 - no tracks, no planes.

If the house quotes from the .gbrjob automatically it will quote 2-layer FR4.
Enter the order as a single-sided aluminium MCPCB by hand, and either delete
B_Cu / B_Mask / B_Silkscreen / the .gbrjob from the upload or state in the
notes that only F_Cu, F_Mask, F_Paste, F_Silkscreen, Edge.Cuts and the drill
file are to be used.

## Open questions before hitting submit

1. PTH in an aluminium MCPCB. J1/J2 are 32 plated 0.8 mm holes (the 32 pins
   of the two 2.0 mm 16-pin pin headers). Confirm the house plates through
   holes in an Al-core board; many low-cost MCPCB services are single-sided
   with NPTH only. If not available: order the holes NPTH and solder the
   headers on the top side, or move to an SMD connector.
2. 560 nm band (D17, D18). No Lumixtar datasheet: land pattern, polarity and
   max current are unpublished. The board uses the XP land (1.05-1.70 mm,
   thermal 1.3 mm) at 500 mA. Settle this before the emitters and the board
   are ordered together.
3. Anode side. The footprint assumes anode on the left seen from the lens
   side for every band. Confirm per part (Luminus SST-10, Cree XP-E2, Nichia
   NCSE219B-V1, Lumixtar).
4. Lens: order the "-PIN" variant of the ROSE-UV-G3 (only the PIN parts have
   the location pins that use the 64 x 2.2 mm holes). The beam variant must
   match the emitter shape: LEDiL lists S / SS for 3535 with dome (and 7575
   flat), M for 3535 with dome, W2 for 3535 flat. 32 lenses per board.
   Holder is 21.57 mm square on a 22 mm pitch -> 0.43 mm between holders.
5. SST-10 land is larger than Luminus's recommended pad (board: electrode
   0.85 x 3.30, thermal 1.00 x 3.30; datasheet recommendation as read from
   the pad drawing: electrode about 0.50 x 1.70, thermal 1.00 x 1.70, gap
   0.37). Inner gap is the same; the pads just extend further out. Check this
   is acceptable before the board is made - a FAB note or a smaller land is
   easy to do in generate_led_board.py.
6. BOM_order.csv connector lines are stale: they list JST PH parts
   (B16B-PH-SM4-TB on the LED board, B16B-PH-K on the controller) but the
   boards now use a 2.0 mm pin header (PCB: PinHeader_1x16_P2.00mm_Vertical)
   mating a 2.0 mm pin socket (PCB: PinSocket_1x16_P2.00mm_Vertical).
   The auto-generated pcb/controller/bom.csv is right; BOM_order.csv is not.
   Also pick real header/socket parts so the pin length matches the standoff
   height.
7. Stock and pricing of the specialty emitters (Nichia, Cree, Lumixtar) not
   checked.
8. DRC report in the folder is dated 17 Dec 09:32, the Gerbers 10:43 - they
   are not from the same run. Re-run pcb/led_board/build.sh once so DRC and
   Gerbers come out of the same pass before uploading.

## Checks that already pass

- KiCad DRC: 0 violations, 0 unconnected pads, 0 footprint errors
  (report dated 2026-12-17, see item 8).
- Pin map: J1 pin 1..16 = A850 A940 A630 A660 A730 A560 A590 A615 A530 A500
  A470 A450 A420 A395 A385 A365; J2 pin 1..16 = K365 K385 K395 K420 K450
  K470 K500 K530 K615 K590 K560 K730 K660 K630 K940 K850. Identical on both
  boards; each J2 pin's group matches band_map.json.
- Drill: 32 x 0.80 PTH, 64 x 2.20 NPTH (two per LED at +/-7.5 mm), 6 x 3.20
  NPTH at (-53,53) (53,53) (-53,-53) (53,-53) (0,74) (0,-74).
- Edge cuts: circle dia 164.0 mm centred on the board origin.
- Lens pin pitch 15 mm agrees with LEDiL's ROSE-UV drawing (15 mm).
