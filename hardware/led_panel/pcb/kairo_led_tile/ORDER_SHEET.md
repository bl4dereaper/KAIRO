# Kairo LED Tile — PCB order sheet

**Part:** KSL-01 — 20 × 20 mm, 1-layer aluminum MCPCB, 1 LED per tile.
**Role:** one tile = one LED = thermal module for one wavelength band.
The LDD-350L sits on the panel behind it; the tile's 3-pin header takes
three jumpers (+V, −V, DIM).

Files in `gerbers/` (zip as-is for upload):

| File | Layer |
|---|---|
| `kairo_led_tile_top_copper.gbr` | G45, F.Cu (copper attribute) |
| `kairo_led_tile_top_silkscreen.gbr` | G45, top silkscreen |
| `kairo_led_tile_board_outline.gbr` | G45, board outline (Edge.Cu) |
| `kairo_led_tile_drill.drl` | Excellon drill (10 vias ⌀0.3, 3 header holes ⌀0.9, 4 mounting ⌀2.0) |

Regenerate anytime: `python3 generate_tile_mpcb.py` (runs geometry +
clearance checks before writing).

## Quantity

Per panel: 10 single-band tiles + 6 series-pair bands × 2 tiles = **22**.
Two panels = **44**. Order **48** (4 spares — UV and IR bands get
replaced the most often).

## Order specs (PCBWay or JLCPCB — both fab it)

| Option | Value |
|---|---|
| Board material | **Aluminum (MCPCB)** — not FR4 |
| Layers | 1 |
| Thickness | 1.0 mm (choose **1.6 mm** if bands run warm; thermal margin, ~+15 % cost) |
| Copper weight | 1 oz top |
| Insulation (dielectric) | standard (0.1–0.15 mm) — both fabs offer a thermal-resistance choice; default is fine for 350 mA |
| Surface finish | **ENIG** (best for the 0.9 mm header holes) or HASL |
| Silkscreen | top, white |
| Solder mask | bottom only (top is mostly bare copper; if the fab requires a top mask, **open the mask over the hub copper** — it must stay solderable for the LED cathode) |
| Plating | ENIG (matches finish) |
| Shape | as gerbers (20 × 20 square) |

### PCBWay
Upload the zip → the layer map should auto-assign: `top_copper` =
G45/Topper, `top_silkscreen` = G45/TOP SILK, `board_outline` = outline,
`.drl` = drill. Set material **aluminum**, 1 layer, 1.0 mm, 1 oz.
Small-quantity aluminum runs roughly **$4–8 per board** at ~48 pcs
(quote at checkout; the star shape from the 2026-11-20 mockup was
retired because it wasted ~40 % of the area).

### JLCPCB
Same options under "PCB Type → Aluminum". JLCPCB's aluminum quote is
usually the cheaper of the two at this size/quantity; compare both
side-by-side before ordering.

## Header pinout (right edge of tile, +X side)

```
        DIM  (isolated pad — jumper to LDD pin 3)
         |
V+  ---  o   o  ---   2.54 mm pitch
         |
       -V   (on copper — direct solder joint to the -V rail)
```

- **V+** → LDD-350L **+Vout** (pin 6). The V+ pad sits in a
  copper-free channel; it is isolated from the -V copper by 0.4 mm.
- **-V** → LDD-350L **-Vout** (pin 5) for a single-LED channel, or
  **-Vin** (pin 4) where it joins the panel's 12 V return. The
  aluminum backside is also -V (via the 10 thermal vias) — the LDD
  body can be bolted to the backside with a thin insulating washer on
  the screws only if you want the LDD case floating; otherwise the
  LDD case is -V too (normal, that's the return).
- **DIM** → LDD-350L **DIM** (pin 3), from the PCA9685 channel.
  The DIM pad is isolated from the copper; DIM is referenced to
  -Vin by the LDD internally.
- 12 V (+Vin, pin 1) feeds the LDD from the panel rail directly —
  it never touches the tile.

### Series-pair channels (615/630/660/730/850/940 nm)

Two identical tiles in series, one LDD:

```
LDD +Vout ──► tile A: V+ pin        (LED A anode)
tile A: -V pin/backside (midpoint) ──► tile B: V+ pin   (LED B anode)
LDD -Vout ──► tile B: -V pin/backside (LED B cathode)
LDD DIM ──► both DIM pins (or one — the LDD's DIM is one line)
```

Keep the two tiles adjacent on the panel (short midpoint jumper).

## Mounting / insulation

- The tile backside is at **-V potential** (12 V rail). It must be
  insulated from the panel base plate: **~1 mm PTFE sheet** per tile
  (the silkscreen says so), or PTFE tape rings around the 4 mounting
  holes if the base plate is metal.
- Thermal path: LED cathode → top copper → 10 vias → aluminum →
  PTFE → base plate/air. 1.0 mm aluminum + the base plate is plenty
  for 350 mA per the firmware's `MAX_DUTY` thermal clamp; step up to
  1.6 mm boards only if a band runs warm.
- Mounting screws: ⌀2.0 holes, small M2 or 4-40 with a nyloc; the
  screw is electrically -V (it's in the aluminum) — PTFE washer to
  the base plate.
- LED: 5 mm body, anode lead toward the tan pad (marked "+"),
  cathode lead onto the copper (anywhere on the hub). Solder the
  leads; a drop of thermal epoxy around the body improves the path
  and holds the LED.

## Panel assembly

- 22 tiles per panel, arranged however the imaging geometry wants
  (ring/box around the object) — the tiles are self-contained modules
  with no panel-copper connections; only jumpers to the 16 LDDs.
- 16 LDD-350L per panel (32 total), each on its perfboard strip per
  the main build doc §4, mounted behind its tile(s).
