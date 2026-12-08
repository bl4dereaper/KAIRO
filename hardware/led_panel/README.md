# Kairo LED Panel

Hardware for Kairo's multispectral lighting: two 16-band (365–940 nm)
LED panels. Kairo talks to the panel exactly as before — the
`wavelength,intensity\n` / `0,0\n` protocol — so the capture code is
untouched; the firmware translates to the PWM hardware.

**Primary build: off-the-shelf** (no custom PCB) —
[`docs/OFF_THE_SHELF_BUILD.md`](docs/OFF_THE_SHELF_BUILD.md):
ESP32-S3 DevKitC + 2× PCA9685 (16-ch 12-bit PWM) + constant-current LED
drivers on a 12 V Mean Well rail, with OE output-enable interlocks that
hold the panels dark on boot/hang.

| | |
|---|---|
| Bands | 16 (365, 385, 395, 420, 450, 470, 500, 530, 560, 590, 615, 630, 660, 730, 850, 940 nm) per panel |
| Transport | ESP32-S3 DevKitC native USB-Serial-JTAG @ 115200 (Kairo auto-detects; `KAIRO_LED_PORT` overrides) |
| Protocol | `NNN,II\n` on, `0,0\n` off, `OK`/`ERR` replies (Kairo ignores them); plus `PING`/`SET`/`PANEL`/`BOTH`/`OE`/`SAVE`/`STATUS` for the harness |
| Control | 2× PCA9685 (0x40/0x41) on I²C, 1000 Hz, 12-bit duty; OE_A/OE_B safety interlock |
| Power | 12 V / 16.6 A (Mean Well LRS-200-12) for LEDs + fans; S3 from PC USB |
| Cost | ≈ $150–250 (excl. the existing MCPCB panels) |

- **Design doc + BOM:** [`docs/OFF_THE_SHELF_BUILD.md`](docs/OFF_THE_SHELF_BUILD.md)
- **Firmware:** [`firmware/kairo_led_panel_s3/`](firmware/kairo_led_panel_s3/)
  (ESP32-S3, Arduino) — flashing steps in [`firmware/README.md`](firmware/README.md)
- **Tools:**
  - `tools/panel_test.py` — protocol harness (`--auto --baud 115200 --ping --sweep --verify --status`)
  - `tools/fake_panel.py` — virtual S3 panel (pty) for testing without hardware

**Superseded (kept for reference):** the original custom-PCB design —
ESP32-WROOM-32E + CP2102N + 18× on-board PWM channels, 9600 baud — lives
in [`docs/HARDWARE_DESIGN.md`](docs/HARDWARE_DESIGN.md) and
[`firmware/kairo_led_panel.ino`](firmware/kairo_led_panel.ino). The
off-the-shelf build above replaces it.

## Quick check (no hardware)

```bash
# in one terminal:
.venv/bin/python hardware/led_panel/tools/fake_panel.py
# prints e.g. /dev/ttys000

# in another:
.venv/bin/python hardware/led_panel/tools/panel_test.py --port /dev/ttys000 --baud 115200 --ping --sweep --verify --status
```

All 16 bands should report `[ok]`.
