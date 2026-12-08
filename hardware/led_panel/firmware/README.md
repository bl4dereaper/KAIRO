# Kairo LED Panel — firmware

Two firmwares in this directory:

- **`kairo_led_panel_s3/`** — current. ESP32-S3 DevKitC + 2× PCA9685
  (off-the-shelf build). Protocol: Kairo's `wavelength,intensity\n` @
  115200 on the S3's native USB, translated to PCA9685 channels; the
  interlock is hardware (PSU keyed to USB 5 V) plus `OE 0` = software
  kill (zeroes all duties). Plus `PING`/`SET`/`PANEL`/`BOTH`/`OE`/`SAVE`/
  `STATUS`. See the `.ino` header and `docs/OFF_THE_SHELF_BUILD.md`.
- **`kairo_led_panel.ino`** — superseded. ESP32-WROOM-32E + CP2102N,
  18× on-board PWM @ 9600 (custom-PCB design, `docs/HARDWARE_DESIGN.md`).
  Kept for reference.

## Flashing the S3 firmware (arduino-cli — recommended)

```bash
cd hardware/led_panel/firmware
arduino-cli compile --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" kairo_led_panel_s3
arduino-cli upload  --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" \
    --port /dev/cu.usbmodemXXXX kairo_led_panel_s3
```

Port discovery:

```bash
ls /dev/cu.usbmodem-*
# or: system_profiler SPUSBDataType | grep -A2 "JTAG-serial"
```

- **No buttons, no driver**: the S3's USB-Serial-JTAG is the serial
  port itself (data + power on one USB-C cable to the PC), and flashing
  goes over the same port.
- The FQBN options `USBMode=hwcdc,CDCOnBoot=cdc` are required — the
  plain `esp32:esp32:esp32s3` default (USB-OTG/TinyUSB) exposes no
  serial port, and Kairo would find nothing.
- Requires the **Adafruit PWM Servo Driver Library** (Arduino Library
  Manager, or `arduino-cli lib install "Adafruit PWM Servo Driver Library"`).

## Flashing the S3 firmware (Arduino IDE)

Boards menu → **ESP32S3 Dev Module**; port → `cu.usbmodemXXXX`.
Tools menu: **USB CDC On Boot: Enabled**, **USB Mode: Hardware CDC and
JTAG**. Install the *Adafruit PWM Servo Driver* library. Upload.

## After flashing

```bash
python3 ../tools/panel_test.py --port /dev/cu.usbmodemXXXX --baud 115200 \
    --ping --sweep --verify --status
```

Expect `ping [ok]` (`OK KAIRO-LED 1.0`), all 16 bands `[ok]`, `off
[ok]`, `status [ok] 32 duties`. No LEDs attached yet? The panel
commands still work and `STATUS` reflects the internal duty table;
`ERR` replies indicate a missing PCA9685 (check I²C addressing and
pull-ups).

## Legacy (superseded) WROOM-32 firmware

```bash
arduino-cli compile --fqbn esp32:esp32:esp32 kairo_led_panel
arduino-cli upload  --fqbn esp32:esp32:esp32 --port /dev/cu.usbserial-XXXX kairo_led_panel
```

CP210x port discovery: `ls /dev/cu.usbserial-*`. No buttons: the
CP2102N DTR/RTS auto-reset circuit handles download mode.

## Changing the band list

The channel map lives in the firmware's `BAND_NM[]` table (channel i =
band i, identical on both panels). Keep it in sync with
`controllers/led_interface.py` (`wavelength_list`) and
`tools/fake_panel.py` (`BAND_NM`).
