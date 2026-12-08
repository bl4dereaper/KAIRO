/*
 * Kairo LED Panel — firmware (ESP32-WROOM-32E)
 * Shrieve Industries / Project Kairo
 *
 * Hardware: ESP32-WROOM-32E + CP2102N USB-UART bridge, single USB-C port
 * (data + 5 V power). The CP2102N makes the panel show up on macOS/Linux
 * as "Silicon Labs CP210x USB to UART Bridge" — exactly the string
 * Kairo's controllers/led_controller.py searches for, so the panel is a
 * drop-in for the MISHA-style panel with zero Kairo code changes.
 *
 * Protocol (matches Kairo byte-for-byte):
 *   "<wavelength>,<intensity>\n"   e.g. "660,100\n" -> drive 660 nm band at 100 %
 *   "0,0\n"                        -> all channels off
 *   Kairo always sends intensity 100. Any 0-100 value is accepted.
 *
 * Replies:
 *   "OK\n"  on a valid command, "ERR\n" on a malformed / unknown one.
 *   Kairo never reads the port, so replies are harmless to it;
 *   tools/panel_test.py uses them for verification.
 *
 * Channels (18 = 16-band V2 list + 2 V1 extras, 490 / 520 nm):
 *   ch  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 17
 *   nm 365 385 395 420 450 470 500 530 560 590 615 630 660 730 850 940 490 520
 *   ch 0-15 use LEDC hardware PWM (20 kHz, 8-bit duty);
 *   ch 16-17 (V1 extras) use RMT PWM (8 kHz, 1 % duty resolution).
 *
 * Bench button (GPIO35, to GND): flashes all 18 channels in order
 * (150 ms each @ 100 %) then turns off — hardware test with no computer.
 *
 * Flashing: see firmware/README.md (arduino-cli or Arduino IDE).
 */

#include <Arduino.h>
#include "esp32-hal-ledc.h"
#include <driver/rmt.h>

// ---------------- configuration ------------------------------------------
static const uint32_t BAUD     = 9600;   // must match Kairo
static const uint32_t PWM_FREQ = 20000;  // 20 kHz: inaudible, flicker-free
static const uint8_t  PWM_RES  = 8;      // 8-bit duty (0-255)

// Wavelength (nm) -> channel. 18 entries: V2 list in spectral order,
// the two V1-only bands (490, 520) appended as channels 16, 17.
static const uint16_t BAND_NM[] = {
  365, 385, 395, 420, 450, 470, 500, 530, 560, 590,
  615, 630, 660, 730, 850, 940, 490, 520
};
static const int NUM_BANDS = sizeof(BAND_NM) / sizeof(BAND_NM[0]);

// Channel -> GPIO. ESP32-WROOM-32: avoid flash pins (6-10), strapping
// GPIO0, reset pin GPIO2, protocol UART2 pins (16 = RX, 17 = TX),
// UART0 (1 = TX0, 3 = RX0) are free because the protocol runs on UART2.
// GPIO5 (ch 7) is the VDD_SDIO strap: the chip samples it during reset
// before our code can drive it, so a 3.3 V PWM output is safe.
// (GPIO20 does not exist on the classic ESP32.)
static const uint8_t CH_PIN[18] = {
  4, 12, 13, 14, 15, 18, 19, 5, 21, 22, 23, 25, 26, 27, 32, 33, 1, 3
};

// Protocol UART: UART2 -> CP2102N. (The global `Serial` is UART0 on
// GPIO1/3, which this board uses for two LED channels, so the protocol
// explicitly rides UART2.)
static const int PIN_PROTO_RX = 16;  // CP2102N TXD
static const int PIN_PROTO_TX = 17;  // CP2102N RXD
static HardwareSerial ProtoSerial(2);

// Bench test button (input-only pin, to GND, internal pullup)
static const int PIN_BUTTON   = 35;

// RMT settings for the two extra channels (legacy driver: tick = 80 MHz /
// clk_div; clk_div 64 -> 1.25 us/tick, 100 ticks/period -> 8 kHz,
// 1 % duty resolution)
static const uint8_t  RMT_CLK_DIV  = 64;
static const uint32_t RMT_PERIOD   = 100;  // ticks per PWM period (8 kHz)
static rmt_channel_t  RMT_CH[2]  = { RMT_CHANNEL_0, RMT_CHANNEL_1 };
static rmt_item32_t   rmt_items[2][2];

// ---------------- LED drive ----------------------------------------------
static uint32_t ledc_ch[16];  // channel ids from ledcAttach (core 3.x)
static int activeCh = -1;  // channel currently lit, -1 = all off

static void ledc_set(int ch, int percent) {
  if (ch < 0 || ch >= 16) return;
  ledcWrite(ledc_ch[ch], (uint32_t)percent * 255 / 100);
}

static void rmt_set(int idx, int percent) {  // idx 0..1 -> channel 16, 17
  int duty = percent * RMT_PERIOD / 100;
  if (duty < 0) duty = 0;
  if (duty > (int)RMT_PERIOD) duty = RMT_PERIOD;
  rmt_item32_t *it = rmt_items[idx];
  it[0].duration0 = (uint32_t)duty;             it[0].level0 = 1;
  it[0].duration1 = RMT_PERIOD - (uint32_t)duty; it[0].level1 = 0;
  it[1] = it[0];  // two identical periods fill the RMT memory
  rmt_write_items(RMT_CH[idx], it, 2, false);
}

static void allOff() {
  for (int ch = 0; ch < 16; ch++) ledcWrite(ledc_ch[ch], 0);
  rmt_set(0, 0);
  rmt_set(1, 0);
  activeCh = -1;
}

static void setBand(int ch, int percent) {
  allOff();                       // one band at a time, always
  if (ch < 0 || ch >= NUM_BANDS) return;
  if (percent <= 0) { activeCh = -1; return; }
  if (percent > 100) percent = 100;
  if (ch < 16) ledc_set(ch, percent);
  else rmt_set(ch - 16, percent);
  activeCh = ch;
}

// ---------------- protocol -----------------------------------------------
static void reply(const char *s) {
  ProtoSerial.write((const uint8_t *)s, strlen(s));
}

static void handleLine(char *s) {
  char *comma = strchr(s, ',');
  if (!comma) { reply("ERR\n"); return; }
  *comma = 0;
  long w = atol(s);
  long i = atol(comma + 1);

  if (w == 0 && i == 0) {            // "0,0" -> all off
    allOff();
    reply("OK\n");
    return;
  }
  for (int b = 0; b < NUM_BANDS; b++) {
    if ((long)BAND_NM[b] == w) {
      setBand(b, (int)i);
      reply("OK\n");
      return;
    }
  }
  reply("ERR\n");                    // unknown wavelength or garbage
}

// ---------------- setup / loop -------------------------------------------
static void benchSweep() {
  for (int c = 0; c < NUM_BANDS; c++) {
    setBand(c, 100);
    delay(150);
  }
  allOff();
}

void setup() {
  ProtoSerial.begin(BAUD);               // UART2 (protocol), 9600 like Kairo
  delay(50);

  for (int i = 0; i < 18; i++) pinMode(CH_PIN[i], OUTPUT);

  // 16 LEDC channels (core 3.x: ledcAttach auto-assigns timer + channel)
  for (int ch = 0; ch < 16; ch++) {
    ledc_ch[ch] = ledcAttach(CH_PIN[ch], PWM_FREQ, PWM_RES);
  }

  // 2 RMT channels for the V1 extras
  for (int i = 0; i < 2; i++) {
    rmt_config_t cfg = RMT_DEFAULT_CONFIG_TX((gpio_num_t)CH_PIN[16 + i], RMT_CH[i]);
    cfg.channel     = RMT_CH[i];
    cfg.clk_div     = RMT_CLK_DIV;
    cfg.mem_block_num = 4;
    rmt_config(&cfg);
    rmt_driver_install(RMT_CH[i], 0, 0);
  }

  pinMode(PIN_BUTTON, INPUT_PULLUP);
  allOff();
}

static char  line[16];
static int   lineLen = 0;
static bool  lastBtn = true;
static uint32_t lastBtnMs = 0;

void loop() {
  // --- parse protocol lines (max 15 chars + newline) ---
  while (ProtoSerial.available()) {
    char c = (char)ProtoSerial.read();
    if (c == '\n') {
      if (lineLen > 0) {
        line[lineLen] = 0;
        handleLine(line);
        lineLen = 0;
      }
    } else if (c == '\r') {
      // tolerate \r\n
    } else if (lineLen < 15) {
      line[lineLen++] = c;
    }
  }

  // --- bench button: debounced, fires the sweep ---
  bool btn = (digitalRead(PIN_BUTTON) == LOW);
  if (btn && !lastBtn && (millis() - lastBtnMs) > 300) {
    lastBtnMs = millis();
    benchSweep();
  }
  lastBtn = btn;
}
