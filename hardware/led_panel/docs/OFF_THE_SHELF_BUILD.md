# Kairo LED Panel — Off-the-Shelf Build (primary)

The lighting rig for Kairo's two multispectral panels. Replaces the
custom-PCB design ([`HARDWARE_DESIGN.md`](HARDWARE_DESIGN.md) — superseded,
kept for reference): no KiCad, no custom board design, no CP2102N. The
LED modules are a generic 1-layer aluminum tile (20 × 20 mm,
[`pcb/kairo_led_tile/ORDER_SHEET.md`](../pcb/kairo_led_tile/ORDER_SHEET.md)
— the only fab item); everything else is socket/breadboard-friendly;
the complete BOM in §4 is **one DigiKey order** (all items were in
stock and ship in 1–3 days at time of writing).

Kairo still talks to the panel the way it always has —
`wavelength,intensity\n` / `0,0\n` — the translation to PWM channels
lives in the S3 firmware. **Zero changes to Kairo's capture code**; only
port detection and baud changed in `controllers/led_controller.py`
(115200, ESP32-S3 native USB).

---

## 1. System wiring

```
PC (Python app)
   │  USB-C (data + 5 V)
   ▼
ESP32-S3 DevKitC
   ├─ GPIO8  ── SDA ──┬─────────────────
   ├─ GPIO9  ── SCL ──┤                  (4.7 kΩ pull-ups to 3V3)
   ├─ 3V3 ────────────┤
   └─ 5 V (USB) ──┬──────────────────────┐ (V+ for both PCA9685s,
              │                  │       and the PSU key below)
   ┌───────────▼────────┐   ┌────▼──────────────┐
   │ PCA9685 #0         │   │ PCA9685 #1        │
   │ addr 0x40          │   │ addr 0x41         │
   │ (A0…A5 → GND)      │   │ (A0 → V+)         │
   │ VDD = 3V3, V+ = 5V │   │ VDD = 3V3, V+ = 5V│
   │ ch0–ch15           │   │ ch0–ch15          │
   └──┬─┬─…─┬───────────┘   └──┬─┬─…─┬──────────┘
   16 × PWM (0–5 V)           16 × PWM (0–5 V)
   to 16 × LDD-350L           to 16 × LDD-350L
   (pin 3 "PWM DIM" each)     (pin 3 "PWM DIM" each)
         │                            │
   ┌─────▼─────────────┐      ┌──────▼───────────┐
   │ PANEL A           │      │ PANEL B          │
   │ 16 × 350 mA CC    │      │ 16 × 350 mA CC   │
   │ driver channels   │      │ driver channels  │
   │ 10 A blade fuse   │      │ 10 A blade fuse  │
   └─────▲─────────────┘      └──────▲───────────┘
         │           12 V rail        │
   ┌─────┴───────────────────────────┴──────────┐
   │ Mean Well LRS-200-12 (AC mains → 12 V, 17 A)│
   │ ON/OFF terminal ── 2N2907 (emitter)          │
   │                  ├─ 1 kΩ ── 5 V (USB)        │
   │                  └─ collector ── GND          │
   │ → 12 V rail only exists while USB is attached │
   └──────────────────────────────────────────────┘
```

**Band → channel map** (identical on both panels; channel i = Kairo's
`wavelength_list[i]`, `controllers/led_interface.py`):

```
ch  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
nm 365 385 395 420 450 470 500 530 560 590 615 630 660 730 850 940
```

Each panel is a full 16-band copy; Kairo's one-band-at-a-time commands
light the same channel on both panels (symmetry by construction — the
firmware's MISHA handler always writes both panels, and the `BOTH`
protocol command mirrors a frame explicitly).

## 2. Wiring rules

1. **Address the boards.** PCA9685 #1: solder the A0 jumper to V+ →
   responds at 0x41. #0: all address pins GND → 0x40. Same two-wire I²C
   bus; the second panel costs no extra S3 pins at all.
2. **PCA9685 power: VDD = 3V3, V+ = 5 V, board's V+→VDD jumper OPEN.**
   The I²C lines stay 3.3 V (S3 GPIOs are not 5 V-tolerant), but the
   LDD-350L's DIM input specifies **3.5–8 V highs**, so the open-drain
   PWM outputs must swing to 5 V. Feed the board's 5 V / V+ pin from the
   DevKitC's 5 V (USB) pin; leave VDD on 3V3. **No LED current flows
   through the PCA9685** — V+ only sets the output swing; all LED
   current comes from the 12 V supply through the LDD-350L drivers.
3. **LDD-350L wiring (pin style, bottom view; DigiKey 1866-3109-ND):**

   | Pin | Name | To |
   |---|---|---|
   | 1 | +Vin | 12 V (fused panel rail) |
   | 2 | N.C. | leave open |
   | 3 | PWM DIM | one PCA9685 channel (0–5 V PWM) |
   | 4 | −Vin | GND |
   | 5 | −Vout | LED string − |
   | 6 | +Vout | LED string + |

   DIM is referenced to −Vin (GND in this wiring). There is **no
   separate enable pin** — DIM low (< 0.5 V) = off, DIM open or
   3.5–8 V = on, 100 Hz–1 kHz PWM = dimming. We always drive DIM from
   the PCA9685, so duty 0 is the off state.
4. **LED string rule.** The LDD-350L regulates at 350 mA with input
   9–36 V and output 2–32 V, but the output must sit at least 3 V below
   the input: at 12 V in, the string Vf at 350 mA must land in
   **≈ 2–9 V**. Check each LED's Vf at 350 mA; anything below ~2.2 V
   (typically 615/630/660/730 nm reds and the 850/940 nm IR) goes in
   **series, two per channel** — one driver, double the emitters,
   channel count stays 16.
5. **Safety interlock (hardware).** The LRS-200-12 has a remote
   ON/OFF terminal (open = on, short to − = off). Key it to USB 5 V
   with one 2N2907 PNP: emitter → ON/OFF terminal, base → 1 kΩ → 5 V
   (USB), collector → GND. While the PC is connected, 12 V exists;
   unplug USB and the 12 V rail dies → **no control means no light**
   (important with 385 nm UV in the mix). Layers on top: PCA9685
   outputs default LOW at power-up; the firmware boots dark (saved
   duties are persisted, never auto-applied); `OE 0` / `0,0` zero all
   duties; the PSU's mains switch is the E-stop.
6. **Common ground, star-ground at the PSU** terminal: 12 V supply GND,
   S3 GND, both PCA9685 GNDs meet at the LRS-200-12 minus terminal to
   keep switching noise off the I²C lines.
7. **12 V per panel through a ~10 A blade fuse.** Keep the LED wire
   runs equal length on both panels so impedance is symmetric.
8. **Pull-ups.** 4.7 kΩ to 3V3 on SDA and SCL only. (PCA9685 boards
   also carry internal pull-ups — parallel is fine.)

## 3. Power budget

| Load | @ 12 V |
|---|---|
| All 16 bands full duty, both panels (worst case; 6 channels are series pairs ≈ 6 W) | ≈ 165 W incl. driver losses |
| Typical capture (one or a few bands) | a few W |
| Fans (2 × 12 V) | ≈ 4–8 W |
| S3 DevKitC (from PC USB, 5 V) | ≈ 0.5–1 W |

The LRS-200-12 (200 W, 17 A) covers the worst case; all-bands is a
commissioning test, not a working condition — normal capture draws a
few watts. The S3 itself is powered from the PC's USB port (data + 5 V,
one cable).

## 4. Bill of materials — one DigiKey order

Checked in stock at DigiKey (ships 1–3 days) on 2026-11-19:

| # | Part | Qty | DigiKey P/N | Unit | Ext |
|---|------|-----|-------------|------|-----|
| 1 | Mean Well **LDD-350L** — 350 mA CC LED driver, 9–36 V in, PWM dim + remote on/off | 32 | 1866-3109-ND | $3.25 | $104.00 |
| 2 | Mean Well **LRS-200-12** — 12 V / 17 A / 204 W enclosed PSU | 1 | 1866-3330-ND | $26.00 | $26.00 |
| 3 | Adafruit **815** — 16-ch 12-bit PWM/Servo (PCA9685) board | 2 | 1528-815-ND | $14.95 | $29.90 |
| 4 | Espressif **ESP32-S3-DevKitC-1** (N8R8 shown; any N8/N16 variant works) | 1 | search “ESP32-S3-DevKitC-1” | ≈ $15.00 | ≈ $15.00 |
| 5 | **2N2907** PNP TO-92 (PSU key, rule 5) | 1 | 497-2N2907-ND | ≈ $0.40 | ≈ $0.40 |
| 6 | 4.7 kΩ ¼ W (SDA/SCL pull-ups) | 4 | — | — | ≈ $1.00 |
| 7 | 1 kΩ ¼ W (PSU key base) | 1 | — | — | ≈ $0.50 |
| 8 | 10 A ATC blade fuse + holder | 2 | — | — | ≈ $6.00 |
| 9 | Terminal blocks (2/4-pos), 2.54 headers, wire, ferrules, heat-shrink | 1 set | — | — | ≈ $15.00 |
| 10 | USB-C to USB-C cable (data), 1 m | 1 | — | — | ≈ $8.00 |
| | **Total (excl. existing panels/LEDs/fans)** | | | | **≈ $206 + shipping** |

Notes:
- The LDD-350L is the genuine Mean Well part (LDD-L series), not an
  unbranded clone — buy it from a distributor, not a marketplace,
  because the DIM high-level (3.5–8 V) and 100 Hz–1 kHz range are what
  the design relies on.
- The LDD-350L is a pin-style device, not a board: mount each on a
  small perfboard strip with terminal posts for +Vin/−Vin/+Vout/−Vout
  (32 × a few minutes).
- The 12 V fans are existing. The 16-LED-per-panel optics are
  **KSL-01 aluminum tiles** (20 × 20 mm, one LED each): 22 per panel
  (10 single bands + 6 series-pair bands × 2 tiles), 48 ordered with
  spares — see
  [`pcb/kairo_led_tile/ORDER_SHEET.md`](../pcb/kairo_led_tile/ORDER_SHEET.md).
  A series-pair channel is two identical tiles wired in series, one
  LDD (the midpoint is tile A's backside to tile B's V+ pin).
- Alternatives: Mouser carries the LRS-200-12 (~$82) and the ESP32-S3
  DevKitC; AliExpress has cheaper clones of everything, saving maybe
  $40 while adding weeks and unverified driver specs — not worth it for
  a rig that shines UV at objects.

## 5. Firmware

`firmware/kairo_led_panel_s3/kairo_led_panel_s3.ino` (Arduino, ESP32-S3,
Adafruit PWM Servo Driver library). Behavior:

- **115200, native USB-Serial-JTAG.** Kairo's MISHA lines (`NNN,II\n`
  on, `0,0\n` off) are translated to the correct channels on **both**
  panels; intensity 0–100 scales to 12-bit duty (Kairo sends 100; the
  harness exercises the rest).
- Panel commands for the harness / future app use: `PING`,
  `SET p c d`, `PANEL p d0…d15`, `BOTH d0…d15`, `OE 0/1`, `SAVE`
  (NVS), `STATUS` — see the firmware header for the full table.
  `OE 0` = kill (zero all duties); `OE 1` = kill released (no-op).
- **PWM: `setPWMFreq(800)` → prescale 6 → 871 Hz, full 12-bit** —
  inside the LDD-350L's 100 Hz–1 kHz dimming range with margin.
  OCH=0 (chip default) commits output changes at the I²C STOP, so a
  multi-register write lands cleanly — no mid-frame glitches on band
  switches.
- **Safety model:** boots dark even if duties were `SAVE`d (persisted,
  never auto-applied); `0,0` and `OE 0` zero all duties; the 12 V rail
  only exists while USB is attached (PSU key); the PSU mains switch is
  the E-stop. No auto-off/watchdog (Kairo sits on a band for minutes
  while picking an exposure). `MAX_DUTY` compile-time clamp is the
  thermal backstop (default 4095 = unclamped).
- A missing PCA9685 is detected at boot (I²C ACK probe); PWM writes to
  an offline panel are skipped (duties still track in memory).

**Flashing** (arduino-cli, no buttons — native USB):

```bash
cd hardware/led_panel/firmware
arduino-cli compile --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" kairo_led_panel_s3
arduino-cli upload  --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" \
    --port /dev/cu.usbmodemXXXX kairo_led_panel_s3
```

`USBMode=hwcdc,CDCOnBoot=cdc` is what makes `Serial` the USB-Serial-JTAG
CDC port (the plain `esp32:esp32:esp32s3` default is USB-OTG/TinyUSB and
has no serial port). Arduino IDE equivalent: board “ESP32S3 Dev Module”,
USB CDC On Boot: **Enabled**, USB Mode: **Hardware CDC and JTAG**.
Library: *Adafruit PWM Servo Driver Library* (Arduino Library Manager).

Verified: compiles clean against ESP32 Arduino core 3.3.12, and the
protocol is exercised end-to-end against the pty fake
(`tools/fake_panel.py` mirrors the firmware parser; see
`tools/panel_test.py`).

## 6. Commissioning

1. **Port check.** Flash, plug the S3 into the PC. macOS shows
   `/dev/cu.usbmodemXXXX` with description “USB JTAG-serial port”
   (no driver needed for the native port).
2. **Protocol (no LEDs needed):**
   ```bash
   python3 tools/panel_test.py --port /dev/cu.usbmodemXXXX --baud 115200 \
       --ping --sweep --verify --status
   ```
   Expect `ping [ok]`, all 16 bands `[ok]`, `off [ok]`, `status [ok]
   32 duties`.
3. **PSU key bench check (no firmware needed):** mains in, USB in →
   12 V present at the PSU output. Pull USB → 12 V disappears (measure
   at a terminal, don't rely on the panel yet).
4. **Light bench check:** `OE 1` then `BOTH 4095 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0`
   lights ch0 (365 nm — UV! wear glasses) on both panels; `OE 0` kills
   instantly; `0,0` kills and zeroes. Invisible bands (850/940, mostly
   730) are confirmed with a camera, not the eye.
5. **Kairo:** launch → top-bar LED chip reads *Panel connected* (not
   *Test mode*). Open **Window ▸ Kairo Control**, click bands. Then run
   the **Light** operation — thumbnails should track the band.
6. **Calibration:** confirm each LED's actual peak matches its band
   (update `wavelength_list` if a part differs) and that every string
   sits inside the 2–9 V rule. Kairo's per-band exposure step is the
   brightness calibration — no power meter needed.

## 7. Kairo integration (what changed on the app side)

- `controllers/led_controller.py`: port detection now matches the S3
  native-USB description (`USB JTAG-serial` / `USB-Serial-JTAG` /
  `USB Serial`), baud 115200. **`KAIRO_LED_PORT` env var overrides**
  auto-detect (useful for testing and multi-panel rigs).
- Protocol, `LEDInterface`, operations, and UI: unchanged.
- Optional future work (protocol is ready): read `OK` replies in
  `turn_on` (fail fast on a dead panel), live panel presence via `PING`,
  an explicit `OE 0` kill-switch button in Kairo Control, per-band
  intensity from the exposure UI (duty 0–4095 already supported).

## 8. Files

```
hardware/led_panel/
├── README.md                  ← start here
├── docs/
│   ├── OFF_THE_SHELF_BUILD.md ← this document (primary)
│   ├── HARDWARE_DESIGN.md     ← superseded custom-PCB design (reference)
│   └── diagrams/              ← diagrams for the old design
├── firmware/
│   ├── kairo_led_panel_s3/    ← current S3 firmware (this build)
│   ├── kairo_led_panel.ino    ← superseded WROOM-32 firmware (reference)
│   └── README.md
├── pcb/
│   ├── kairo_led_tile/        ← KSL-01 LED tile: generator, gerbers, ORDER_SHEET.md
│   └── kairo_star_led/        ← superseded star shape (reference, do not order)
└── tools/
    ├── panel_test.py          ← protocol harness (S3 + legacy + fake)
    └── fake_panel.py          ← virtual S3 panel (pty), no hardware
```

## 9. 16-band lineup and per-band trim (uniform optical output)

Goal: every band delivers the same radiant flux at full MISHA intensity,
so frames are comparable across the spectrum. LDD-350L fixes current at
350 mA, so matching is done by **bin selection + per-channel PWM trim**.

Target: **~250 mW radiant flux per band at full intensity (±20 %)**.
Trim = target ÷ (flux @ 350 mA), clamped at 100 %. Flux figures are
datasheet typicals (lm→mW where the maker only specifies lumens) —
re-measure each channel with the power meter at assembly and overwrite
the table; it is one row per channel.

| Band (nm) | Part | Part no. (bin) | Flux @ 350 mA | Trim (duty at full intensity) | 12-bit duty |
|---|---|---|---|---|---|
| 365 | Luminus SST-10-UV | SST-10-UV-B130-E365-00 (E bin) | ~550 mW | 45 % | 1843 |
| 385 | Luminus SST-10-UV | SST-10-UV-B130-G385-00 | ~700 mW | 36 % | 1474 |
| 395 | Luminus SST-10-UV | SST-10-UV-B130-G395-00 | ~700 mW | 36 % | 1474 |
| 410 ¹ | ams OSRAM / LED Engin LuxiGen LZ1 | LZ1-00UB0R-00U8 (U8 bin 405–410 nm) | ~630 mW | 40 % | 1638 |
| 450 | Luminus SST-10-B | SST-10-B-B130 | ~690 mW | 36 % | 1474 |
| 470 | Luminus SST-10-SB | SST-10-SB-B130 | ~690 mW | 36 % | 1474 |
| 500 | Cree XLamp XQ-E HD Cyan | XQEACY-00-...-000000D01 (kit 01, 490–510 nm, Q5 top bin) | ~220 mW (107 lm, lm→mW) | 100 % | 4095 |
| 530 | Luminus SST-10-G | SST-10-G-B130 | ~310 mW | 81 % | 3317 |
| 560 | Luminus SFT-10-CG (converted green, PC, 545–565 nm) | SFT-10-CG-F35-MPE | ~240 mW (170 lm @ 350 mA, lm→mW) | 100 % | 4095 |
| 590 | Cree XLamp XQ-E HD PC Amber | XQEAPA-H0-... (top flux group, ~100 lm) | ~248 mW (lm→mW) | 100 % | 4095 |
| 615 | Luminus SST-10-R | SST-10-R-B130-G615 | ~290 mW (G bin 615–620 nm) | 86 % | 3523 |
| 630 | Luminus SST-10-R | SST-10-R-B130-G630 | ~360 mW (G bin 625–630 nm) | 69 % | 2826 |
| 660 | Luminus SST-10-DR | SST-10-DR-B130 | ~350 mW | 71 % | 2908 |
| 730 | Luminus SST-10-FR | SST-10-FR-B130 | ~310 mW | 81 % | 3317 |
| 850 | Luminus SST-10-IR (not -IRD) | SST-10-IR-B130-K850-00 | ~295 mW (K bin 265–325 mW) | 85 % | 3481 |
| 940 | Luminus SST-10-IR (not -IRD) | SST-10-IR-B130-K940-00 | ~235 mW (K bin 205–265 mW) | 100 % | 4095 |

¹ **420 nm is not orderable at high power.** The preliminary LZ1
datasheet (rev 0.2) had a 410–420 nm bin; the production datasheet
(rev 2.0, verified 2026-11-30) only bins 385–410 nm (U4/U5/U6/U7/U8),
and Mouser stock is U4–U8. Closest part is the U8 bin, λp ≈ 405–410 nm.
**Decision needed:** shift the contract band 420 → 410 (one-line change
in the app's `wavelength_list` + `BAND_NM` in the firmware).

Spectral caveat: 500 (PC cyan), 560 (PC green) and 590 (PC amber) are
phosphor-converted — ~15–20 nm FWHM instead of the narrow lines of the
other bands. 420/410 (LZ1 U8) is also broader (~30 nm to 420 nm).

Firmware implementation (one array, scales MISHA intensity before the
4095 mapping):

```c
// TRIM_PCT[band]: 100 = full PWM duty; computed from the table above
// (target 250 mW / flux @ 350 mA). Recalibrate per unit at assembly.
static const uint8_t TRIM_PCT[NUM_CHANNELS] = {
  45, 36, 36, 40, 36, 36, 100, 81,   // 365 385 395 420 450 470 500 530
  100, 100, 86, 69, 71, 81, 85, 100  // 560 590 615 630 660 730 850 940
};
// in the MISHA handler, replacing  (inten * 4095L / 100):
lightBand(band, (uint16_t)(((uint32_t)inten * TRIM_PCT[band] * 4095UL) / 10000UL));
```
