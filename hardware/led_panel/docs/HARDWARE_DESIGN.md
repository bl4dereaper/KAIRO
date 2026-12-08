# Kairo LED Panel — Hardware Design

> **SUPERSEDED.** This custom-PCB design (ESP32-WROOM-32E + CP2102N,
> 18× on-board PWM channels, 9600 baud) has been replaced by the
> off-the-shelf build: ESP32-S3 DevKitC + 2× PCA9685 + constant-current
> drivers on 12 V, 115200 baud. See
> [`OFF_THE_SHELF_BUILD.md`](OFF_THE_SHELF_BUILD.md). Kept here for
> reference (LED sourcing notes and the per-band table are still
> useful).

Custom multispectral illumination panel for Project Kairo. Drop-in
replacement for the MISHA-style panel: **zero changes to Kairo** are needed
— same CP210x serial transport, same 9600 baud, same
`wavelength,intensity\n` protocol, same 16-band list.

Built by Shrieve Industries for Kairo (multispectral imaging of cultural
heritage objects). Target: flat archival material imaged face-on inside a
dark tent, one monochrome frame per band.

---

## 1. Design constraints (from Kairo)

Kairo's `controllers/led_controller.py` defines the contract:

| Item | Value |
|---|---|
| Port detection | first serial port whose description contains `Silicon Labs CP210x USB to UART Bridge` |
| Baud | 9600, 8N1 |
| Turn on | `<wavelength>,<intensity>\n` — Kairo always sends intensity `100` |
| Turn off | `0,0\n` |
| Bands (V2, default capture flow) | 365, 385, 395, 420, 450, 470, 500, 530, 560, 590, 615, 630, 660, 730, 850, 940 nm |
| Bands (V1, Kairo Control window) | V2 + 490, 520 nm (18 total) |
| Behavior | one band at a time; a new command switches bands; Kairo never reads the port |

Consequences for the panel:

- Use a **CP2102N** USB-UART so the port description matches Kairo's
  search string verbatim.
- Firmware must parse `NNN,II\n`, map wavelength → LED channel, drive that
  channel at `II` %, switch off the others. `0,0` = all off.
- Intensity 0–100 is accepted (Kairo only uses 100, but the harness and
  future app versions can dim).
- Replies (`OK\n`/`ERR\n`) are sent for verification; Kairo ignores them
  (it never calls `read()`), so they are safe.
- **No auto-off / watchdog**: Kairo can sit on one band for minutes while
  the user picks an exposure level; a timeout would kill the light.

## 2. Architecture

```
        USB (single USB-C port: data + 5 V)
            │
   ┌────────┴─────────┐     ┌────────────────────────────┐
   │   CP2102N        │     │  ESP32-WROOM-32E           │
   │ USB-UART bridge  │◄───►│  protocol parser + 18 PWM  │
   └────────┬─────────┘ 9600│  16× LEDC, 2× RMT          │
            │               └──────┬─────────────────────┘
            │ DTR/RTS → auto-reset │ 18 × PWM (20 kHz)
            │                      ▼
   VBUS 5 V ──────────────► 18 × channel driver (R + N-MOSFET)
                                   │
                         18 × 1 W 3535 SMD LEDs
                  365…940 nm on the aluminum face
```

See `docs/diagrams/block.svg`.

**Why ESP32 + CP2102N:**
- 18 simultaneous PWM outputs (16 hardware LEDC channels + 2 RMT channels).
  The classic 51/328/2560 family cannot do 18 channels of hardware PWM.
- The CP2102N carries **both** the Kairo protocol **and** firmware flashing
  (esptool/Arduino upload over the same port, via the auto-reset circuit) —
  no second port, no programming header, no buttons.
- The CP2102N is what makes Kairo's port detection work with no code change.
- Total current at full brightness ≈ 0.5 A @ 5 V — one USB-C cable.

## 3. Electrical design

### 3.1 Per-channel LED driver

Low-side switching, one per band (`docs/diagrams/channel.svg`):

```
 5V ── R_set(2 W) ──►│ LED ──┤◄ drain (D)   IRLML6344, SOT-23
                                  gate  (G) ◄── 100 Ω ── GPIO
                                  GND ◄── 100 kΩ (gate)
                                 source (S) ── GND
```

- **R_set** sets current: `R = (5 V − Vf − 0.1 V) / I`. Design current
  **300 mA** (85 % of the 350 mA 1-W rating — cooler, same visible result).
  Per-band values in §3.3.
- **IRLML6344**: logic-level N-MOSFET, fully on at 3.3 V gate drive,
  R_DS(on) ≈ 15 mΩ → V_DS ≈ 5 mV-class at 300 mA (negligible heat).
  4.8 A rating gives 16× headroom for a future 3-W/700 mA IR upgrade.
- The 100 kΩ gate pull-down guarantees "off" before and after power-up,
  independent of the ESP32 boot state.
- Resistor dissipation: `(5 − Vf) × 0.3 A` ≈ 0.5 W (visible) to 1.2 W (IR) —
  use **2 W** metal-oxide or wirewound parts. Only one channel is on at a
  time, so total panel heat at full brightness ≈ 1.5–2 W.
- LEDs: **1 W 3535 SMD, 350 mA, 140° beam**, soldered on the PCB face
  (exposed copper pad, no solder mask) so the light exits straight on.
  The board face *is* the light-emitting face; a 3 mm 6061 aluminum back
  plate (M3 standoffs) is the heatsink and case mount.

### 3.2 USB-C, CP2102N, auto-reset

- USB-C receptacle (UFP): **CC1 and CC2 → 5.1 kΩ → GND** (required Rd
  pulldowns — without them the port negotiates to 0 V).
- D+/D− → USBLC6-2SC6 ESD → CP2102N.
- VBUS → 10 µF + 100 nF (near CP2102N), 10 µF + 100 nF (near ESP32).
- Protocol UART = ESP32 **UART2**: GPIO17 (TX2) → CP2102N RXD,
  GPIO16 (RX2) ← CP2102N TXD. 9600 baud.
- Auto-reset (flashing without buttons; ESP32's EN has an **internal
  pulldown**, so an external pull-up is required or the chip never boots):
  - EN: 10 kΩ pull-up to 3 V3, 100 nF to GND, DTR —1 kΩ— EN node,
    RTS —10 kΩ— EN node
  - GPIO0: 10 kΩ pull-up to 3 V3, 100 nF to GND, RTS —1 kΩ— GPIO0 node,
    boot button to GND
  The CP210x VCP driver's DTR/RTS toggle sequence pulses EN low and holds
  GPIO0 low through the reset — the ESP32 reboots straight into download
  mode. (esptool / Arduino upload work with no button press.)

### 3.3 Per-band resistor values (5 V rail, 300 mA target)

| nm  | typical Vf @350 mA | R_set (2 W) | dissipation |
|-----|--------------------|-------------|-------------|
| 365 | 3.2–3.4 V | 5.6 Ω | ≈ 0.55 W |
| 385 | 3.2–3.3 V | 5.6 Ω | ≈ 0.55 W |
| 395 | 3.2–3.3 V | 5.6 Ω | ≈ 0.55 W |
| 420 | 3.2 V | 5.6 Ω | ≈ 0.55 W |
| 450 | 3.0–3.1 V | 5.6 Ω | ≈ 0.6 W |
| 470 | 3.0 V | 5.6 Ω | ≈ 0.6 W |
| 490 | 3.0 V | 5.6 Ω | ≈ 0.6 W |
| 500 | 3.0 V | 5.6 Ω | ≈ 0.6 W |
| 520 | 2.9–3.0 V | 5.6 Ω | ≈ 0.65 W |
| 530 | 2.9 V | 6.2 Ω | ≈ 0.65 W |
| 560 | 2.9 V | 6.2 Ω | ≈ 0.65 W |
| 590 | 2.8 V | 6.8 Ω | ≈ 0.7 W |
| 615 | 2.1–2.2 V | 8.2 Ω | ≈ 0.9 W |
| 630 | 2.1 V | 8.2 Ω | ≈ 0.9 W |
| 660 | 2.0–2.1 V | 8.2 Ω | ≈ 0.9 W |
| 730 | 1.9–2.0 V | 9.1 Ω | ≈ 1.0 W |
| 850 | 1.3–1.5 V | 10 Ω | ≈ 1.2 W |
| 940 | 1.2–1.35 V | 10 Ω | ≈ 1.2 W |

These are starting points: **measure Vf of your actual parts at 300 mA and
pick the nearest E24 value** to hit 300 mA. Kairo's per-band exposure step
absorbs small brightness differences — what matters is that each band is
*stable and repeatable*, which this topology gives you.

### 3.4 Channel → GPIO map

| ch | nm  | GPIO | driver | | ch | nm  | GPIO | driver |
|----|-----|------|--------|-|----|-----|------|--------|
| 0  | 365 | 4    | LEDC 0 | | 9  | 590 | 22   | LEDC 9 |
| 1  | 385 | 12   | LEDC 1 | | 10 | 615 | 23   | LEDC 10 |
| 2  | 395 | 13   | LEDC 2 | | 11 | 630 | 25   | LEDC 11 |
| 3  | 420 | 14   | LEDC 3 | | 12 | 660 | 26   | LEDC 12 |
| 4  | 450 | 15   | LEDC 4 | | 13 | 730 | 27   | LEDC 13 |
| 5  | 470 | 18   | LEDC 5 | | 14 | 850 | 32   | LEDC 14 |
| 6  | 500 | 19   | LEDC 6 | | 15 | 940 | 33   | LEDC 15 |
| 7  | 530 | 5    | LEDC 7 | | 16 | 490 | 1    | RMT 0 |
| 8  | 560 | 21   | LEDC 8 | | 17 | 520 | 3    | RMT 1 |

Avoided: flash pins 6–10, strapping GPIO0, reset pin GPIO2, protocol UART2
(16/17). GPIO1/3 (UART0 TX/RX) are free because the protocol runs on UART2.
Note: on standard ESP32-WROOM-32 modules (4 MB SPI flash) GPIO12 is not
used by the flash and is safe; verify if you source a non-standard 8 MB
OPI module.

### 3.5 Power budget

| Consumer | Current @ 5 V |
|---|---|
| ESP32-WROOM-32E (WiFi off) | 80–120 mA |
| CP2102N | 10–30 mA |
| One LED channel @ 300 mA | 300 mA |
| **Total, full brightness** | **≈ 0.45–0.5 A (2.5 W)** |

A standard 5 V/2 A USB-C supply is ample. From a bare laptop port
(500 mA budget) the panel still runs; expect to keep the 300 mA default.
Worst-case panel heat ≈ 2 W, handled by the 3 mm Al back plate.

## 4. LEDs — sourcing table

1 W 3535 SMD (350 mA, 140°), e.g. from LEDSupply, OptoSupply, Mouser,
Digi-Key (ams OSRAM Oslon, Luminus, Seoul Semiconductor, Everlight).
**Verify each datasheet peak before ordering** — Kairo writes the band
list into the cube metadata, so the physical LED must match the number
Kairo sends (or the list gets updated to match reality).

| nm | notes |
|----|-------|
| 365 | UV-A. Faint violet glow; look at an angle, never stare. |
| 385 | **Rarest part on the list.** If 385 is unavailable, 380–390 nm parts exist; otherwise swap the band (e.g. to 405) and update `LEDInterface.wavelength_list` accordingly. |
| 395 | Common UV-A. |
| 420 | Violet, common. |
| 450 / 470 | Blue, very common. |
| 490 / 520 | V1 extras (blue-cyan / green). Optional channels — omit the LEDs and the firmware ignores their commands. |
| 500 / 530 | Blue-green / green. |
| 560 | Yellow-green. |
| 590 | Amber, common. |
| 615 / 630 | Orange / red-orange. |
| 660 | Red, very common. |
| 730 | Deep red (barely visible). |
| 850 / 940 | NIR. Invisible to the eye — verify with Kairo's camera or any IR-sensitive phone camera. The 850/940 bands are the weakest in practice; this is where a 3 W/700 mA upgrade (IRLML6344 already has the headroom) buys the most. |

Budget: roughly **$1–3 per LED**, $15–45 for 18.

## 5. Bill of materials (1-off)

| # | Part | Qty | ~USD |
|---|------|-----|------|
| 1 | ESP32-WROOM-32E module | 1 | 5–8 |
| 2 | CP2102N (module or bare + QFN socket/breakout) | 1 | 3–6 |
| 3 | USB-C receptacle, 16-pin SMD | 1 | 0.30 |
| 4 | USBLC6-2SC6 ESD | 1 | 0.50 |
| 5 | 1 W 3535 SMD LEDs, 18 wavelengths (§4) | 18 | 15–45 |
| 6 | IRLML6344, SOT-23 | 18 | 2 |
| 7 | 2 W metal-oxide/wirewound resistors (§3.3) | 18 | 3 |
| 8 | 100 Ω, 1/4 W (gate) | 18 | 1 |
| 9 | 100 kΩ, 1/4 W (gate pull-down) | 18 | 1 |
| 10 | 5.1 kΩ, 1/4 W (USB-C CC) | 2 | 0.10 |
| 11 | 10 kΩ, 1/4 W (auto-reset) | 4 | 0.10 |
| 12 | 100 nF MLCC (×6), 10 µF (×2) | 8 | 1 |
| 13 | PCB, 100 × 60 mm, 2-layer, ENIG | 1 | 10–25 |
| 14 | 6061 Al back plate, 110 × 70 × 3 mm (machined/laser-cut) | 1 | 10–20 |
| 15 | Case, 3D-printed PETG | 1 | ≈ 2 (filament) |
| 16 | 5 V/2 A USB-C supply | 1 | 10 |
| | **Total** | | **≈ 65–125** |

**Prototype shortcut (no PCB):** ESP32-DevKitC/V1 + CP2102N breakout +
18× "1 W LED driver board with PWM input" modules (≈ $1–2 ea.) on
perfboard. Same firmware (remap the `CH_PIN` table to the DevKit pins),
same protocol, a day of wiring — good for validating the concept before
committing to the PCB.

## 6. Mechanical

- **Face**: the PCB *is* the light-emitting face — 18× 3535 pads in a
  2 × 9 grid, 10 mm pitch, ~80 × 28 mm, exposed copper.
- **Back**: 3 mm 6061 aluminum plate, M3 × 4 standoff mount (heatsink +
  rig interface).
- **Case**: PETG shell, open front, clips over the plate. Optional
  **diffuser**: 2 mm frosted polycarbonate sheet clipped 10 mm in front of
  the LED rows — turns 18 point sources into an even panel (better for
  flat documents; ~20–30 % peak loss). Without it, the panel behaves like
  18 directed spot sources (better for texture/raking light).
- **Mounting**: M3 tabs for a tent rod or 45° stand. MISHA-style usage:
  panel facing flat material at 30–60 cm inside the dark tent; a 45° tilt
  gives raking light for surface texture.
- **UV note**: 365 nm LEDs — no special optics needed, but avoid direct
  eye exposure (same caution as any UV-A source) and use a UV-rated cable
  if you route one near the panel.

## 7. Firmware

`firmware/kairo_led_panel.ino` (Arduino, ESP32). Behavior:

- 9600 baud, parses `NNN,II\n` → lights channel for band NNN at II %
  (0–100), all others off. `0,0` → all off. `OK`/`ERR` replies.
- 20 kHz PWM on 16 channels (LEDC), 8 kHz on the two V1 extras (RMT).
- 20 kHz is well above camera shutter sensitivity — no band-to-exposure
  timing interaction with Kairo's single-frame captures.
- Bench button (GPIO35 → GND): flashes all 18 channels, 150 ms each —
  test the whole panel with no computer.
- No watchdog/auto-off (see §1).

Flashing: `firmware/README.md`.

Verified: the firmware compiles clean against ESP32 Arduino core 3.3.12
(`arduino-cli compile --fqbn esp32:esp32:esp32`, 21 % flash / 6 % RAM,
one expected deprecation warning for the legacy RMT driver).

## 8. Test & commissioning

1. **Port check (firmware only, no LEDs):** flash, plug in. macOS must
   show a `Silicon Labs CP210x USB to UART Bridge` port (install the
   [Silicon Labs CP210x driver](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers)
   for macOS; Linux has in-kernel support).
2. **Bench sweep:** press the button → 18 flashes. Invisible bands
   (850/940, mostly 730) are confirmed with a camera, not the eye.
3. **Protocol:** `python3 tools/panel_test.py --auto --sweep --verify`
   → all 16 bands `[ok]` + `off [ok]`. Try `--board V1`.
4. **Kairo:** launch → top-bar **LED** chip reads *Panel connected* (not
   *Test mode*). Open **Window ▸ Kairo Control**, click bands.
5. **Capture flow:** run the **Light** operation — thumbnails should
   reflect the band (UV/NIR thumbnails will look dark/empty on a normal
   object: expected). Pick exposure per band as usual.
6. **Calibration:** confirm each part's datasheet peak matches its band
   (update `wavelength_list` if a part differs). Kairo's per-band exposure
   step is the calibration for brightness — no power meter needed, but a
   cheap one makes band-to-band consistency checks easy.

## 9. Kairo integration

**Zero code changes.** The panel appears as the CP210x Kairo already
searches for; the protocol is byte-identical. If you ever want more from
the app side, small optional additions (not required for v1):

- Read the `OK` reply in `LEDController.turn_on` (fail fast on a dead
  panel mid-capture).
- Pass per-band intensity from the exposure UI (the panel already accepts
  0–100; the protocol is ready).
- Report panel presence live in the LED chip (poll `0,0` + `OK`).

## 10. Files

```
hardware/led_panel/
├── README.md                  ← start here
├── docs/
│   ├── HARDWARE_DESIGN.md     ← this document
│   └── diagrams/
│       ├── block.svg          ← system block diagram
│       └── channel.svg        ← per-channel driver circuit
├── firmware/
│   ├── kairo_led_panel.ino    ← ESP32 firmware (protocol + 18× PWM)
│   └── README.md              ← flashing instructions
└── tools/
    ├── panel_test.py          ← protocol test harness (sweep/band/off/verify)
    └── fake_panel.py          ← virtual panel (pty) for no-hardware testing
```
