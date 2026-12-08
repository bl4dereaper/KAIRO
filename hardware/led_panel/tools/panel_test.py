#!/usr/bin/env python3
"""Kairo LED panel — test harness.

Speaks the Kairo panel protocol over pyserial. Works against:
  - the S3 panel (ESP32-S3 DevKitC, native USB, 115200 baud):
      --auto --baud 115200 --ping --sweep --verify --status
    (protocol: MISHA "wavelength,intensity\\n" lines PLUS PING/SET/PANEL/
     BOTH/OE/SAVE/STATUS — see the S3 firmware header)
  - the legacy CP210x panel (9600 baud, MISHA lines only)
  - tools/fake_panel.py (no hardware needed)

Examples
  python3 tools/panel_test.py --auto --baud 115200 --ping --sweep --verify --status
  python3 tools/panel_test.py --auto --sweep                 # legacy panel @ 9600
  python3 tools/panel_test.py --auto --sweep --board V1      # legacy 18-band panel
  python3 tools/panel_test.py --auto --band 660 --intensity 50 --hold 5
  python3 tools/panel_test.py --auto --off
  python3 tools/panel_test.py --port /dev/ttys00X --baud 115200 --sweep --verify
"""
import argparse
import sys
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    sys.exit("pyserial is required: pip install pyserial")

# Same band lists as Kairo (controllers/led_interface.py, V1 in led_control_window.py)
BANDS_V2 = ['365', '385', '395', '420',
            '450', '470', '500', '530',
            '560', '590', '615', '630',
            '660', '730', '850', '940']
BANDS_V1 = ['365', '385', '395', '420',
            '450', '470', '490', '500', '520', '530',
            '560', '590', '615', '630',
            '660', '730', '850', '940']
BOARDS = {'V2': BANDS_V2, 'V1': BANDS_V1}


def find_panel():
    """Auto-detect a panel port: S3 native USB first, then legacy CP210x.

    Same search the app does (controllers/led_controller.py): the ESP32-S3
    DevKitC shows up with a description containing 'USB JTAG-serial'.
    """
    for marker, label in (("USB JTAG-serial", "ESP32-S3"),
                          ("USB-Serial-JTAG", "ESP32-S3"),
                          ("CP210x", "CP210x (legacy)")):
        for p in serial.tools.list_ports.comports():
            if marker.lower() in (p.description or "").lower():
                return p.device, label
    return None, None


class Panel:
    def __init__(self, port, baud=9600):
        self.ser = serial.Serial(port, baud, timeout=1.0)
        self.ser.reset_input_buffer()

    def close(self):
        self.ser.close()

    def ping(self, timeout=2.0):
        """S3 panels only: expect 'OK KAIRO-LED <version>'."""
        self.ser.write(b"PING\n")
        self.ser.flush()
        line = self.ser.readline().decode(errors='replace').strip()
        return line, line.startswith("OK KAIRO-LED")

    def status(self, timeout=2.0):
        """S3 panels only: expect 'STAT ' + 32 duties; returns the list or None."""
        self.ser.write(b"STATUS\n")
        self.ser.flush()
        line = self.ser.readline().decode(errors='replace').strip()
        tok = line.split()
        if len(tok) != 1 + 32 or tok[0] != 'STAT':
            return None
        return [int(x) for x in tok[1:]]

    def send(self, wavelength, intensity=100, verify=False, timeout=2.0):
        """Send a turn-on command. Returns True on OK reply (if verify)."""
        cmd = f"{wavelength},{intensity}\n".encode()
        self.ser.write(cmd)
        self.ser.flush()
        if not verify:
            return True
        line = self.ser.readline().decode(errors='replace').strip()
        if line == 'OK':
            return True
        print(f"    ! expected OK, got {line!r} (no reply within {timeout}s"
              if not line else f"    ! expected OK, got {line!r}")
        return False

    def off(self, verify=False):
        return self.send('0', 0, verify=verify)

    def sweep(self, bands, duration=0.8, verify=False):
        print(f"sweeping {len(bands)} bands x {duration}s "
              f"({'ACK-verified' if verify else 'fire-and-forget'})")
        ok = True
        for i, wl in enumerate(bands, 1):
            good = self.send(wl, 100, verify=verify)
            mark = 'ok' if good else 'FAIL'
            print(f"  {i:2d}/{len(bands)}  {wl} nm  [{mark}]")
            ok = ok and good
            time.sleep(duration)
        good = self.off(verify=verify)
        print(f"  off          [{'ok' if good else 'FAIL'}]")
        return ok and good


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument('--auto', action='store_true',
                     help='auto-detect the panel (S3 native USB, then CP210x)')
    src.add_argument('--port', help='serial port, e.g. /dev/cu.usbmodemXXXX')
    ap.add_argument('--baud', type=int, default=9600,
                    help='115200 for the S3 panel, 9600 for the legacy panel')
    ap.add_argument('--ping', action='store_true',
                    help='handshake: expect "OK KAIRO-LED <version>" (S3)')
    ap.add_argument('--status', action='store_true',
                    help='echo back all 32 duties (S3)')
    ap.add_argument('--sweep', action='store_true', help='light each band in turn')
    ap.add_argument('--board', choices=['V2', 'V1'], default='V2',
                    help='band list for --sweep (default V2 = Kairo 16-band)')
    ap.add_argument('--duration', type=float, default=0.8,
                    help='seconds per band in a sweep (default 0.8)')
    ap.add_argument('--band', help='light one band, e.g. 660')
    ap.add_argument('--intensity', type=int, default=100,
                    help='0-100 (default 100, what Kairo sends)')
    ap.add_argument('--hold', type=float, default=0.0,
                    help='seconds to hold --band lit (0 = flash ~0.5 s)')
    ap.add_argument('--off', action='store_true', help='turn everything off')
    ap.add_argument('--raw', help='send a raw protocol line, e.g. "660,50"')
    ap.add_argument('--verify', action='store_true',
                    help='expect an OK reply after each command '
                         '(firmware/fake-panel send one; Kairo ignores it)')
    args = ap.parse_args()

    port = args.port
    if args.auto:
        port, label = find_panel()
        if not port:
            sys.exit("no panel port found (S3: is it plugged in and booted? "
                     "legacy CP210x: is the Silicon Labs driver installed?)")
        print(f"auto-detected panel: {port} ({label})")
    if not port:
        ap.error("give --port or --auto")

    p = Panel(port, args.baud)
    ok = True
    try:
        if args.ping:
            line, good = p.ping()
            print(f"  ping         [{'ok' if good else 'FAIL'}]  {line!r}")
            ok = ok and good
        if args.status:
            st = p.status()
            print(f"  status       [{'ok' if st is not None else 'FAIL'}]"
                  + (f"  {len(st)} duties, max {max(st)}" if st is not None else ""))
            ok = ok and st is not None
        if args.sweep:
            ok = p.sweep(BOARDS[args.board], args.duration, args.verify)
        if args.band:
            if not 0 <= args.intensity <= 100:
                sys.exit("--intensity must be 0-100")
            hold = args.hold if args.hold > 0 else 0.5
            print(f"lighting {args.band} nm @ {args.intensity}% for {hold}s")
            ok = p.send(args.band, args.intensity, verify=args.verify)
            time.sleep(hold)
            ok = p.off(verify=args.verify) and ok
        if args.raw:
            line = args.raw.rstrip('\n') + '\n'
            print(f"sending raw: {line!r}")
            p.ser.write(line.encode())
            p.ser.flush()
            print(f"reply: {p.ser.readline().decode(errors='replace').strip()!r}")
        if args.off:
            print("off")
            ok = p.off(verify=args.verify)
        if not (args.sweep or args.band or args.off or args.raw
                or args.ping or args.status):
            ap.print_help()
    finally:
        p.close()

    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
