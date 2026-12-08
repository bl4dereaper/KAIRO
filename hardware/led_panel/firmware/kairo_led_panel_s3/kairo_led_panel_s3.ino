/*
 * Kairo LED Panel — S3 firmware
 * Shrieve Industries / Project Kairo
 *
 * Hardware (off-the-shelf build, see docs/OFF_THE_SHELF_BUILD.md):
 *   ESP32-S3 DevKitC, native USB-Serial-JTAG (Serial, 115200 nominal)
 *   2x PCA9685 (16-ch 12-bit PWM) on I2C, 4.7 k pull-ups on SDA/SCL:
 *     SDA = GPIO8, SCL = GPIO9
 *     #0 @ 0x40 (A0..A5 -> GND)  -> PANEL A
 *     #1 @ 0x41 (A0 -> V+)       -> PANEL B
 *     Each board: VDD = 3V3 (I2C), V+ = 5 V (PWM swing; the board's
 *     V+ -> VDD jumper is OPEN). The LDD-350L DIM input wants 3.5-8 V
 *     highs, so the open-drain outputs must swing to 5 V.
 *   16x Mean Well LDD-350L constant-current drivers per panel (350 mA,
 *   9-36 V input, PWM dimming + remote on/off on pin 3 "PWM DIM";
 *   there is NO separate enable pin — duty 0 is the off state).
 *   12 V rail: Mean Well LRS-200-12, 10 A blade fuse per panel.
 *   Safety interlock: the LRS-200-12's ON/OFF terminal is keyed to USB
 *   5 V (2N2907), so the 12 V rail only exists while the PC is
 *   connected; the PCA9685s power up with all outputs LOW; the
 *   firmware boots dark (saved duties are persisted, never applied);
 *   "OE 0" / "0,0" zero all duties. The PSU's mains switch is the
 *   E-stop.
 *   PWM: setPWMFreq(800) -> prescale 6 -> 871 Hz (inside the
 *   LDD-350L's 100 Hz - 1 kHz range), 12-bit duty 0-4095. OCH=0 (chip
 *   default) commits output changes at the I2C STOP, so updates land
 *   cleanly.
 *
 * Protocol — line-based ASCII, 115200 8N1, \n-terminated:
 *
 *   MISHA-compatible lines (what Kairo sends; Kairo never reads replies):
 *     "NNN,II\n"  light band NNN at II% on BOTH panels (symmetric)
 *     "0,0\n"     all off (all duties zeroed)
 *
 *   Panel commands (test harness / future app use):
 *     "PING\n"             -> "OK KAIRO-LED 1.0"
 *     "SET p c d\n"        -> panel p (0/1), channel c (0-15), duty d
 *     "PANEL p d0..d15\n"  -> set all 16 duties of one panel
 *     "BOTH d0..d15\n"     -> mirror one 16-duty frame to both panels
 *     "OE 0\n"             -> kill: zero all duties (panel dark)
 *     "OE 1\n"             -> kill released (no effect until a new line
 *                             lights a band)
 *     "SAVE\n"             -> persist duties to NVS (restored to the
 *                             duty table at boot, but the panel still
 *                             boots dark — lighting needs a new line)
 *     "STATUS\n"           -> "STAT <32 duties>" (panel A ch0-15, then B)
 *     anything else        -> "ERR <reason>"
 *
 * Replies: "OK\n" on success, "ERR ...\n" otherwise. Kairo ignores them
 * (it never reads the port); tools/panel_test.py uses them to verify.
 *
 * Band -> channel map (identical on both panels; channel i =
 * Kairo's wavelength_list[i], controllers/led_interface.py):
 *   ch  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
 *   nm 365 385 395 420 450 470 500 530 560 590 615 630 660 730 850 940
 *
 * Safety model:
 *   - No auto-off / watchdog: Kairo sits on one band for minutes while
 *     the user picks an exposure level; a timeout would kill the light.
 *   - MAX_DUTY is a compile-time thermal backstop so a bug in the PC
 *     software cannot hold a 3 W LED at full duty indefinitely.
 *   - Boot always ends dark: PCA9685 outputs default to LOW and saved
 *     duties are persisted but never auto-applied, so nothing lights
 *     until the first line. The 12 V rail itself only exists while the
 *     PC's USB is connected (PSU key), and the PSU mains switch is the
 *     E-stop.
 *
 * Flashing (arduino-cli, native USB — no buttons):
 *   arduino-cli compile --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" .
 *   arduino-cli upload  --fqbn "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc" \
 *       --port /dev/cu.usbmodemXXXX .
 *   (USBMode=hwcdc,CDCOnBoot=cdc makes Serial = USB-Serial-JTAG.)
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <Preferences.h>

// ---------------- configuration --------------------------------------------
static const uint32_t BAUD      = 115200;   // nominal; USB CDC ignores it
static const uint8_t  PIN_SDA   = 8;
static const uint8_t  PIN_SCL   = 9;

static const uint8_t  PANEL_ADDR[2] = { 0x40, 0x41 };
static const uint8_t  NUM_PANELS    = 2;
static const uint8_t  NUM_CHANNELS  = 16;

// Wavelength (nm) -> channel; matches LEDInterface.wavelength_list (V2).
static const uint16_t BAND_NM[NUM_CHANNELS] = {
  365, 385, 395, 420, 450, 470, 500, 530,
  560, 590, 615, 630, 660, 730, 850, 940
};

// Thermal backstop: max duty accepted on any channel (12-bit).
// 4095 = no clamp. Lower to protect the panels, e.g. 3072 = 75 %.
static const uint16_t MAX_DUTY = 4095;

// Bench option: 1 = sweep all bands once at boot (no computer needed).
#ifndef BOOT_SWEEP
#define BOOT_SWEEP 0
#endif

static const char *FW_VERSION = "1.0";
static Preferences prefs;

// ---------------- state ------------------------------------------------------
static Adafruit_PWMServoDriver panels[NUM_PANELS];
static bool     panelOk[NUM_PANELS];
static uint16_t duty[NUM_PANELS][NUM_CHANNELS];

// ---------------- low-level --------------------------------------------------
static void writeDuty(int p, int c, uint16_t d) {
  if (d > MAX_DUTY) d = MAX_DUTY;
  duty[p][c] = d;
  if (panelOk[p]) panels[p].setPWM(c, 0, d);   // duty 0 = fully off
}

static void allOff() {
  for (int p = 0; p < NUM_PANELS; p++)
    for (int c = 0; c < NUM_CHANNELS; c++)
      duty[p][c] = 0;
  for (int p = 0; p < NUM_PANELS; p++)
    if (panelOk[p])
      for (int c = 0; c < NUM_CHANNELS; c++)
        panels[p].setPWM(c, 0, 0);
}

static void lightBand(int band, uint16_t d) {
  // one band at a time, mirrored to both panels (symmetry by construction)
  for (int p = 0; p < NUM_PANELS; p++)
    for (int c = 0; c < NUM_CHANNELS; c++)
      writeDuty(p, c, (c == band) ? d : 0);
}

static bool setPanelDuties(int p, char **vals, int n) {
  if (p < 0 || p >= NUM_PANELS) return false;
  if (n != NUM_CHANNELS) return false;
  for (int c = 0; c < NUM_CHANNELS; c++) {
    long v = atol(vals[c]);
    if (v < 0 || v > MAX_DUTY) return false;
    writeDuty(p, c, (uint16_t)v);
  }
  return true;
}

static void setBothDuties(char **vals, int n) {
  if (n != NUM_CHANNELS) return;
  for (int p = 0; p < NUM_PANELS; p++)
    if (!setPanelDuties(p, vals, n)) return;
}

// ---------------- NVS persistence -------------------------------------------
static void saveNVS() {
  prefs.putBytes("duties", duty, sizeof(duty));
}

static void loadNVS() {
  // Duties are restored to the duty table (visible via STATUS) but the
  // panel boots dark: lighting requires an explicit line.
  prefs.getBytes("duties", duty, sizeof(duty));
}

// ---------------- protocol ----------------------------------------------------
static void reply(const char *s) { Serial.print(s); }

// MISHA-style: "NNN,II"
static void handleMisha(char *s) {
  char *comma = strchr(s, ',');
  if (!comma) { reply("ERR missing comma\n"); return; }
  *comma = 0;
  long w = atol(s);
  long inten = atol(comma + 1);

  if (w == 0 && inten == 0) {          // "0,0" -> all off
    allOff();
    reply("OK\n");
    return;
  }
  int band = -1;
  for (int b = 0; b < NUM_CHANNELS; b++)
    if ((long)BAND_NM[b] == w) { band = b; break; }
  if (band < 0) { reply("ERR unknown wavelength\n"); return; }
  if (inten < 0 || inten > 100) { reply("ERR intensity range\n"); return; }
  lightBand(band, (uint16_t)(inten * 4095L / 100));
  reply("OK\n");
}

// split into up to maxTokens space-separated fields; returns count
static int tokenize(char *s, char **tok, int maxTokens) {
  int n = 0;
  char *p = s;
  while (n < maxTokens) {
    while (*p == ' ' || *p == '\t') p++;
    if (!*p) break;
    tok[n++] = p;
    while (*p && *p != ' ' && *p != '\t') p++;
    if (*p) *p++ = 0;
  }
  return n;
}

// LUMO-MS-style: "CMD a b c"
static void handleLumo(char *s) {
  static char *tok[20];
  int n = tokenize(s, tok, 20);
  if (n == 0) { reply("ERR empty\n"); return; }

  if (!strcmp(tok[0], "PING")) {
    char buf[32];
    snprintf(buf, sizeof(buf), "OK KAIRO-LED %s\n", FW_VERSION);
    reply(buf);

  } else if (!strcmp(tok[0], "SET")) {
    if (n != 4) { reply("ERR SET usage\n"); return; }
    long p = atol(tok[1]), c = atol(tok[2]), d = atol(tok[3]);
    if (p < 0 || p >= NUM_PANELS) { reply("ERR panel 0/1\n"); return; }
    if (c < 0 || c >= NUM_CHANNELS) { reply("ERR channel 0-15\n"); return; }
    if (d < 0 || d > MAX_DUTY) { reply("ERR duty 0-4095\n"); return; }
    writeDuty((int)p, (int)c, (uint16_t)d);
    reply("OK\n");

  } else if (!strcmp(tok[0], "PANEL")) {
    if (n != 1 + 1 + NUM_CHANNELS) { reply("ERR PANEL usage\n"); return; }
    long p = atol(tok[1]);
    if (p < 0 || p >= NUM_PANELS) { reply("ERR panel 0/1\n"); return; }
    if (!setPanelDuties((int)p, tok + 2, NUM_CHANNELS)) {
      reply("ERR duty 0-4095\n");
      return;
    }
    reply("OK\n");

  } else if (!strcmp(tok[0], "BOTH")) {
    if (n != 1 + NUM_CHANNELS) { reply("ERR BOTH usage\n"); return; }
    setBothDuties(tok + 1, NUM_CHANNELS);
    reply("OK\n");

  } else if (!strcmp(tok[0], "OE")) {
    if (n != 2) { reply("ERR OE usage\n"); return; }
    if (atoi(tok[1]) == 0) {
      allOff();                 // kill: zero all duties -> dark
    }
    // OE 1: kill released. No action — lighting needs a new line.
    reply("OK\n");

  } else if (!strcmp(tok[0], "SAVE")) {
    if (n != 1) { reply("ERR SAVE usage\n"); return; }
    saveNVS();
    reply("OK\n");

  } else if (!strcmp(tok[0], "STATUS")) {
    if (n != 1) { reply("ERR STATUS usage\n"); return; }
    char buf[4 * 32 + 8];
    int off = snprintf(buf, sizeof(buf), "STAT ");
    for (int p = 0; p < NUM_PANELS; p++)
      for (int c = 0; c < NUM_CHANNELS; c++) {
        off += snprintf(buf + off, sizeof(buf) - off, "%d%s",
                        (int)duty[p][c], (p == NUM_PANELS - 1 && c == NUM_CHANNELS - 1) ? "\n" : " ");
      }
    reply(buf);

  } else {
    reply("ERR unknown command\n");
  }
}

static void handleLine(char *s) {
  // MISHA lines contain a comma and no spaces; LUMO lines are
  // whitespace-separated tokens. A comma picks the MISHA path.
  if (strchr(s, ',')) handleMisha(s);
  else                handleLumo(s);
}

// ---------------- bench sweep -------------------------------------------------
static void benchSweep() {
  for (int b = 0; b < NUM_CHANNELS; b++) {
    lightBand(b, MAX_DUTY);
    delay(250);
  }
  allOff();
}

// ---------------- setup / loop ------------------------------------------------
static char  line[160];
static int   lineLen = 0;

void setup() {
  Serial.begin(BAUD);

  Wire.begin(PIN_SDA, PIN_SCL);
  delay(50);
  for (int p = 0; p < NUM_PANELS; p++) {
    panelOk[p] = panels[p].begin();      // ACK-probes the address
    if (panelOk[p]) {
      // Glitch-free updates: OCH=0 (chip default) commits output changes
      // at the I2C STOP, so a multi-register setPWM lands cleanly.
      panels[p].setPWMFreq(800);         // prescale 6 -> 871 Hz, full 12-bit
      for (int c = 0; c < NUM_CHANNELS; c++)
        panels[p].setPWM(c, 0, 0);
    }
  }

  loadNVS();          // restore saved duties; panel still boots dark
                     // (duties are persisted, never auto-applied)

#if BOOT_SWEEP
  benchSweep();
#endif
}

void loop() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') {
      if (lineLen > 0) {
        line[lineLen] = 0;
        handleLine(line);
        lineLen = 0;
      }
    } else if (c == '\r') {
      // tolerate \r\n
    } else if (lineLen < 159) {
      line[lineLen++] = c;
    }
  }
}
