#!/usr/bin/env python3
"""Kairo LED panel — virtual (no hardware).

Emulates the S3 firmware protocol (hardware/led_panel/firmware/
kairo_led_panel_s3/) on a pseudo-terminal pair:

  MISHA lines (what Kairo sends):
      "NNN,II\n"   light band NNN at II% on both panels, reply "OK"
      "0,0\n"      all off (duties zeroed), reply "OK"
  Panel commands (harness / future app use):
      "PING\n"     -> "OK KAIRO-LED 1.0"
      "SET p c d\n" / "PANEL p d0..d15\n" / "BOTH d0..d15\n"
      "OE 0|1\n"   kill (zero duties) / kill released
      "SAVE\n"     -> "OK"
      "STATUS\n"   -> "STAT <32 duties>"
  anything else    -> "ERR ..."

Prints the device path on stdout and runs until Ctrl-C. Every command the
panel "acts on" is logged to stderr as visible test evidence.

Use it to test tools/panel_test.py (or Kairo itself) without the panel:

    python3 tools/fake_panel.py            # prints e.g. /dev/ttys00X
    python3 tools/panel_test.py --port /dev/ttys00X --baud 115200 --sweep --verify
"""
import os
import pty
import sys
import threading
import time

# Must match the firmware BAND_NM table / Kairo's wavelength_list (V2).
BAND_NM = [365, 385, 395, 420, 450, 470, 500, 530,
           560, 590, 615, 630, 660, 730, 850, 940]
NUM_PANELS = 2
NUM_CHANNELS = 16
MAX_DUTY = 4095


class FakePanel:
    """The device-side state machine — mirrors the firmware exactly."""

    def __init__(self, fd):
        self.fd = fd
        self.duty = [[0] * NUM_CHANNELS for _ in range(NUM_PANELS)]
        self.saved = None

    def log(self, msg):
        print(f"[fake-panel] {msg}", file=sys.stderr, flush=True)

    def reply(self, s):
        os.write(self.fd, s.encode())

    def all_off(self):
        for p in range(NUM_PANELS):
            self.duty[p] = [0] * NUM_CHANNELS
        self.log("all off (duties zeroed)")

    def light_band(self, band, d):
        for p in range(NUM_PANELS):
            for c in range(NUM_CHANNELS):
                self.duty[p][c] = d if c == band else 0
        self.log(f"band {BAND_NM[band]} nm @ {d}/{MAX_DUTY} both panels")

    def set_panel(self, p, vals):
        for c in range(NUM_CHANNELS):
            self.duty[p][c] = min(int(vals[c]), MAX_DUTY)
        self.log(f"panel {p} duties {vals}")

    def handle_line(self, line):
        if "," in line:                       # MISHA style
            self.handle_misha(line)
        else:                                 # LUMO-MS style
            self.handle_lumo(line)

    def handle_misha(self, line):
        parts = line.split(",", 1)
        try:
            w, inten = int(parts[0]), int(parts[1])
        except (ValueError, IndexError):
            self.reply("ERR bad line\n")
            return
        if w == 0 and inten == 0:
            self.all_off()
            self.reply("OK\n")
            return
        if w not in BAND_NM:
            self.reply("ERR unknown wavelength\n")
            return
        if not 0 <= inten <= 100:
            self.reply("ERR intensity range\n")
            return
        self.light_band(BAND_NM.index(w), inten * MAX_DUTY // 100)
        self.reply("OK\n")

    def handle_lumo(self, line):
        tok = line.split()
        if not tok:
            self.reply("ERR empty\n")
            return
        cmd = tok[0]
        if cmd == "PING":
            self.reply("OK KAIRO-LED 1.0\n")
        elif cmd == "SET":
            if len(tok) != 4:
                self.reply("ERR SET usage\n")
                return
            p, c, d = (int(x) for x in tok[1:4])
            if not (0 <= p < NUM_PANELS and 0 <= c < NUM_CHANNELS
                    and 0 <= d <= MAX_DUTY):
                self.reply("ERR range\n")
                return
            self.duty[p][c] = d
            self.log(f"panel {p} ch {c} ({BAND_NM[c]} nm) duty {d}")
            self.reply("OK\n")
        elif cmd == "PANEL":
            if len(tok) != 1 + 1 + NUM_CHANNELS:
                self.reply("ERR PANEL usage\n")
                return
            p = int(tok[1])
            if not 0 <= p < NUM_PANELS:
                self.reply("ERR panel 0/1\n")
                return
            vals = [int(x) for x in tok[2:]]
            if any(not 0 <= v <= MAX_DUTY for v in vals):
                self.reply("ERR duty 0-4095\n")
                return
            self.set_panel(p, vals)
            self.reply("OK\n")
        elif cmd == "BOTH":
            if len(tok) != 1 + NUM_CHANNELS:
                self.reply("ERR BOTH usage\n")
                return
            vals = [int(x) for x in tok[1:]]
            if any(not 0 <= v <= MAX_DUTY for v in vals):
                self.reply("ERR duty 0-4095\n")
                return
            for p in range(NUM_PANELS):
                self.set_panel(p, vals)
            self.reply("OK\n")
        elif cmd == "OE":
            if len(tok) != 2:
                self.reply("ERR OE usage\n")
                return
            if tok[1] == "0":
                self.all_off()
            else:
                self.log("OE arm (kill released; lighting needs a new line)")
            self.reply("OK\n")
        elif cmd == "SAVE":
            if len(tok) != 1:
                self.reply("ERR SAVE usage\n")
                return
            self.saved = [row[:] for row in self.duty]
            self.log("duties saved to NVS")
            self.reply("OK\n")
        elif cmd == "STATUS":
            if len(tok) != 1:
                self.reply("ERR STATUS usage\n")
                return
            vals = []
            for p in range(NUM_PANELS):
                vals.extend(str(d) for d in self.duty[p])
            self.reply("STAT " + " ".join(vals) + "\n")
        else:
            self.reply("ERR unknown command\n")


def main():
    master, slave = pty.openpty()
    path = os.ttyname(slave)
    panel = FakePanel(master)

    def run():
        buf = b""
        while True:
            try:
                data = os.read(master, 256)
            except OSError:
                return
            if not data:
                continue
            buf += data
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode(errors="replace").strip()
                if line:
                    panel.handle_line(line)
        time.sleep(0.001)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    print(path, flush=True)
    try:
        while t.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        os.close(master)
        os.close(slave)


if __name__ == "__main__":
    main()
