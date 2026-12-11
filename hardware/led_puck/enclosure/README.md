# Kairo Puck Enclosure — First Pass

Two-part, clamp-closed enclosure for the 164 mm two-board puck
(`../README.md`). This is a concept model for fit and form, not a
print-ready part. It is built from the actual controller and LED board
GLBs, so the board outlines, connector positions and component heights
come from the KiCad exports.

## Files

| File | What it is |
|---|---|
| `enclosure.py` | Parametric Blender build script (source of truth for the first pass) |
| `puck_enclosure.stl` | The two printed parts: base cup + top cup/ears/lip, 180 × 180 × 30 mm |
| `puck_enclosure.blend` | Working Blender scene with the boards, LEDs and fasteners |
| `puck_enclosure_assembled.png` | 3/4 assembled view |
| `puck_enclosure_top.png` | 3/4 top view through the open top |
| `puck_enclosure_rear.png` | Rear 3/4 view (cable-gate side) |
| `puck_enclosure_bottom.png` | Underside: flat 2 mm plate, central 1/4-20 hole |
| `puck_bracket_45.png` | Concept render: puck on a studio-light yoke, 45° rake |
| `puck_pair_table_45.png` | Concept render: two pucks either side of a document on a table |
| `bracket.py` | Parametric Blender build of the studio-light bracket (source of truth) |
| `puck_cradle.stl` | Printed cradle part: 160° saddle + back plate + fork, mm |
| `puck_bracket.blend` | Working scene: puck + cradle posed at 45° |
| `puck_bracket_assembly.png` | Assembly render: cradle clamped on the rim, knuckle, stud |
| `enclosure_v2.py` | Parametric v2 build: integrated bracket base + snap faceplate (source of truth for v2) |
| `puck_base_v2.stl` | Printed part: base cup with integrated rear bracket, Ø180 + boss/stud to 144 mm, mm |
| `puck_faceplate_v2.stl` | Printed part: snap-on faceplate, Ø188 × 8 mm, mm |
| `puck_enclosure_v2.blend` | v2 working scene: base + faceplate + boards, posed 45° |
| `puck_v2_all_angles.png` | v2 downward-lit assembly: 8 azimuths + top + document-side views |
| `puck_v2_assembled_all.png` | v2 face-down assembly (bracket at bottom): 8 azimuths + face + underside |
| `puck_v2_exploded_all.png` | v2 exploded stack: base → controller → LED board → faceplate |
| `puck_v2_assembly_anim.mp4` | v2 assembly animation (4.6 s, 24 fps): base → controller → LED → faceplate snap |
| `anim_assembly.py` | Animation build: keyframed drops + camera sweep on the saved blend |
| `puck_v2_assembly.html` | Interactive three.js viewer: drag to orbit 360°, scroll to zoom, slider to scrub the assembly (0 = base, 100% = assembled), pose toggle for the 45° mount |
| `puck_v2_stl_view.html` | Interactive STL check of the two printed parts (base / faceplate / both), mm scale |
| `puck_v2_board_stack.html` | Interactive board-stack viewer: how the two PCBs connect — standoffs, screws, J1/J2 ribbon harnesses through the LED board's cable slots, explode slider |
| `puck_v2_pcb_unit.html` | Photoreal bare-PCB unit: both boards assembled with each other (standoffs, M3 screws, J1/J2 harnesses through the slots) and every PCB part, no enclosure, studio lighting |

## Concept

A deep base cup holds the controller board. A lid-like top cup holds the
LED board down and clamps to the base with four M3 screws. The top is open
so the LED board and lenses can emit; the top cup is a ring with a
perimeter lip, not a solid cover.

```
z = -8.5   base bottom plate
z = -6.5   base cavity starts / controller standoffs end
z =  0.0   controller board bottom
z =  1.6   controller board top
z = 12.1   tallest controller component (XIAO)
z = 14.0   LED board bottom / base tabs / top cup lip starts
z = 15.5   LED board top / top cup bottom
z = 21.5   top cup top
```

- **Base:** 180 mm OD, 7.8 mm wall, 22.5 mm tall, 2 mm bottom plate.
  Controller board sits on four 3.5 mm standoffs at (±53, ±53). Six
  13 × 12 mm tabs at r = 76 mm, 60° apart, support the LED board at
  z = 13–14 mm. Two 12 × 4 mm cable gates on the front edge for the two
  4-pin chain connectors. Centered 9 mm mounting hole in the bottom plate.
- **Bottom:** flat 2 mm plate, 180 mm across, one centered 9 mm
  through-hole for a 1/4-20 stand bolt (clearance, not a thread). No
  feet, vents or cable glands; it sits flat. The controller standoffs
  and back-side components are inside the cup, with 0.4 mm clearance
  under the J1/J2 connectors.
- **Top cup:** 180 mm OD, 6 mm ring, 81.8 mm ID, 1.5 mm edge lip
  (81.9–82.5 mm) that overlaps the LED board rim by ~0.1 mm. Four clamp
  ears (82–90 mm radius, 11–21.5 mm tall) with M3 clearance holes at
  45/135/225/315°. Four screw-head recesses at the same locations.
- **Stack:** controller board 0–1.6 mm; LED board 14.0–15.5 mm. The
  12.4 mm gap between the controller top and LED bottom is the
  connector/wire bay. The tallest controller component is at 12.1 mm,
  leaving 1.9 mm clearance to the LED board.

## Fit notes / assumptions

1. **Gap:** the 14 mm LED-board height is a first-pass value. The
   controller components run to 12.1 mm in the GLB; the old 15 mm
   standoff guess is not directly measured. If the connector plugs need
   more length, raise the LED board and the top cup together.
2. **Cable gates:** placed on the front edge at the J3/J4 location
   (board y = −79 mm rim, x = −5.7 / +14.3 mm; J5 NTC at x = −72, y = +34). The exact connector
   orientation, plug length and cable exit need checking against the
   board. The gates are 12 × 4 mm slots; enlarge or relocate them as
   needed.
3. **Board rim:** the top lip and ring overlap the 156.0 mm (r78) LED board by
   0.1–0.2 mm. That is a slip-fit starting point; a 3D print may need
   0.2–0.4 mm clearance. The base cavity is 82.2 mm radius (0.2 mm
   clearance on the 82.0 mm board).
4. **Fasteners:** the model shows four M3 screws and head recesses, but
   the base wall has clearance holes only. Add heat-set inserts or tapped
   holes for production. Screw length is not verified against the ear +
   wall stack.
5. **Service:** the boards are captured by the top cup, not removed by a
   single screw. If you need to replace a board without separating the
   puck, add a top screw per board or a latch.
6. **Light:** the top is open. If the LEDs need a diffuser, retainer or
   lens cover, that is a third part or a change to the top cup; the
   current model has none.

## Flat mounting (bottom hole)

> **Not for the raked document light.** This bottom hole is a flat-mount
> interface. For 45° document work, see **Raked light mount** below.

The bottom hole is a **9 mm clearance for a 1/4-20 bolt**, not a tapped
1/4-20 hole. For a standard light stand or tripod plate with a female
1/4-20 receiver, use a 1/4-20 bolt through the hole with a washer and
bolt head retained under the puck; the puck hangs on the bolt. The
2 mm plate is thin, so use a large washer or a thin metal reinforcement
plate under the head. For a 3/8-16 stand, use a 3/8-16-to-1/4-20
adapter or enlarge the hole to ~10 mm; the 9 mm hole is too small for a
3/8-16 shank (9.525 mm).

If you want a female 1/4-20 thread on the puck (to screw a stud from
the stand/tripod), the 2 mm plate is too thin for a heat-set insert.
Add a local boss (e.g. 8–10 mm diameter × 5 mm) or a metal mounting
plate, then install the insert/plate. A single central stud is fine
for a static stand; for a tripod, use a plate with a lip/stop or a
clamp so the puck cannot rotate.

## Raked light mount (45° document use)

The bottom hole is not the right interface for the raked document
lighting. That use needs the puck face normal at ~45° to the document
plane, long axis vertical, with the pucks left/right of the document
and aimed at the far edge. The attachment should be a standard
studio-light yoke/bracket: a rim saddle/C-clamp around the 180 mm base
wall, below the top-cup ears and clear of the front cable gates, with
the usual 1/4-20 or 3/8-16 stud into the stand receiver and a
friction/knuckle tilt joint set to 45° and locked. The puck is the
light head; the bracket is the accessory. The wall is a plain cylinder,
so a flat pad/rail (or a clamp with a soft liner) is needed for a
positive grip. This is a bracket/rig accessory; the enclosure STL is
unchanged. The bottom hole can stay as a foot/spare or be removed.

### Bracket model (first pass)

![Puck + cradle bracket assembly at 45°](puck_bracket_assembly.png)

`bracket.py` builds the bracket around the imported puck and poses the
assembly at 45°. The printed part is the **cradle** (`puck_cradle.stl`,
mm):

- **Saddle** — a 160° split shell around the 180 mm base wall:
  inner Ø 179.6 mm (1 mm liner allowance), outer Ø 200 mm, 30 mm tall.
  It grips the wall below the top-cup ears and clears the front cable
  gates (opening faces the gates' side).
- **Back plate + M5 clamp screw** — draws the saddle onto the wall
  (the wall is a plain cylinder, so use a soft liner or adhesive pad
  for positive grip).
- **Fork + tilt knuckle** — two ears carry a Ø38 mm knuckle with a set
  screw to lock the rake; the stud block beyond it takes a standard
  1/4-20 stud (Ø12.8 mm × 18 mm) into the stand receiver. For a 3/8-16
  stand, use a brass adapter or bore the block.

Hardware (knuckle screw, set screw, 1/4-20 stud) is not in the STL.
This is a first-pass fit-check part, not print-ready: no fillets,
print orientation, or material callouts, and the clamp grip on a plain
cylinder is unverified.

![Puck on a standard studio-light yoke, raked 45°](puck_bracket_45.png)

The render is a clay concept, not a print-ready bracket. It shows the rim
saddle gripping the 180 mm base wall below the top-cup ears, the knuckle/
tilt joint, and the 1/4-20 stud to the stand; the puck is the light head.
The bracket is a separate accessory, so the enclosure STL is unchanged.

## Enclosure v2 — integrated bracket + snap faceplate

![Puck enclosure v2: assembled all angles, face down, bracket at bottom](puck_v2_assembled_all.png)

The bracket is now **part of the enclosure**, not a clamp-on accessory.
`enclosure_v2.py` builds two printed parts:

- **Base** (`puck_base_v2.stl`) — the base cup with the studio-light
  bracket grown in as one piece: a rear boss (64 mm wide) fused to the
  wall/plate, carrying a Ø18 mm knuckle bore for the metal tilt pin and
  an integral **1/4-20 stud** (Ø12.8 × 18 mm) pointing rearward into the
  stand receiver. Solid 2 mm bottom plate (no foot hole). Stack drops in
  from the face side as **one board unit** (see below); the four
  (±53, ±53) bosses take M3 screws. Four Ø5 face-screw posts (Ø2.2
  pilots) rise from the wall top at r = 91.5 mm, 45/135/225/315°, clear
  of the +X cable gates and the −X bracket. For a 3/8-16 stand, bore
  the boss or use a brass adapter.
- **Faceplate** (`puck_faceplate_v2.stl`) — a rim ring + skirt (Ø179.6
  ID, 0.2 mm pinch on the 180 mm wall OD) with four relief slits at
  45/135/225/315° so it snaps on by hand, **plus four Ø4.2 screw
  holes** at the same r = 91.5 bolt circle: M3 self-tappers through the
  rim into the base's posts clamp it firm. The face is open (LEDs
  exposed, Godox-R1 style) — a dome diffuser, if wanted, is a future
  add-on.

**Board unit:** the two PCBs share the M3 hole pattern at (±53, ±53),
so they bolt together as one sub-assembly — four **12.4 mm metal
standoffs** between controller top (1.6 mm) and LED board bottom
(14 mm) — then the whole unit drops into the base and four M3 screws
run down through the stack into the bosses. The J1/J2 PH16 ribbon
connectors sit parts-up on the controller, rim-to-rim with the LED
board's J1/J2; the 16-wire harnesses rise through the LED board's two
cable-slot pairs and plug in between the boards
(`puck_v2_board_stack.html` shows exactly this).

**Cable gates** (cut in the +X wall — the board is rotated 90° CCW, so
its J3/J4/XIAO edge faces +X):

- Two **12 × 8 mm slots** at y = −5.7 / +14.3 mm for the J3/J4 MC-4
  power + RS-485 daisy-chain connectors (board edge y = −66 mm).
- One **11 × 4.5 mm USB slot** at y = −22 mm for the XIAO ESP32-S3
  USB-C (board position −22, −62). Slot height is a guess — check
  against the XIAO foot- print before printing.

Assembly: bolt the two boards into one unit (standoffs + 4 M3), drop
the unit into the base, run four M3 screws down into the bosses, snap
the faceplate on and drive four M3 self-tappers through the rim into
the posts — everything is screwed firm as one piece. Service = 4
faceplate screws + a spudger at a slit.

**Pose:** the puck is rendered face-down at 45° (rot-Y 225°) so the
face normal is (−0.707, 0, −0.707) and the boss/stud sits at the
BOTTOM (0.707, 0, −0.707) — the light shines down with the bracket
underneath. Component placement is verified in-script: controller disc
at z = 0 (r = 82), LED disc at z = 14 (r = 82), gates per the table
above. The two contact sheets
(`puck_v2_assembled_all.png`, `puck_v2_exploded_all.png`) collect the
still renders; the interactive viewers (`puck_v2_assembly.html`,
`puck_v2_stl_view.html`, `puck_v2_board_stack.html`) supersede the
per-azimuth PNG set.

First-pass caveats (same as v1): the 14 mm LED-board height is
unverified, the 0.2 mm snap pinch needs a print test, the knuckle bore
expects a Ø17.2 mm metal pin + set screw (not in the STLs), the USB
slot height is unverified against the XIAO footprint, and there are
no fillets, vents, strain relief, or print-orientation callouts.

## Two-puck table rig

![Two Kairo pucks either side of a document on a table](puck_pair_table_45.png)

Concept view for table/document use: a T-shaped stand holds two pucks at
the ends of its crossbar, angled down/inward toward a document on the
table. A central camera/sensor sits on the vertical post, and cables run
down to the base. The pucks are the light heads; the stand/arms are a
separate rig. This is a concept render, not a print-ready bracket or
stand model.

## Regenerate

The script exports the board meshes itself with `kicad-cli pcb export
glb` straight from the two `.kicad_pcb` files (controller + LED board),
so the boards always come in current and correct-side-up; no manual GLB
step is needed. Then:

```bash
blender --background --factory-startup --python enclosure_v2.py
```

It rebuilds the scene and writes the two STLs (millimetres; the Blender
scene is metres).

## Not included

No stand/trivet beyond the mounting hole, no bracket/yoke or T-stand/rig
model or print files, no threads/inserts, no vent holes, no cable strain
relief, no diffuser, no knurling/fillets, no print orientation or material
callouts. Treat the STL as a fit-check artifact.