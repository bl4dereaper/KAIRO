/*
 * Kairo Puck firmware - controller board KPC-01
 * Shrieve Industries / Project Kairo
 *
 * NOT YET RUN ON HARDWARE. It compiles and the protocol logic is tested on
 * the PC (../test_logic.cpp); pins and timings follow pcb/controller.
 *
 * Board: Seeed XIAO ESP32-S3 on KPC-01
 *   D0  GPIO1   PWM -> driver A CTRL (1 k / 1 uF filter)
 *   D1  GPIO2   PWM -> driver B CTRL
 *   D3  GPIO4   NTC divider (10 k to 3V3, 10 k NTC to GND)
 *   D4  GPIO5   SDA  -> MCP23017 @ 0x20 -> TBD62083 -> 16 band switches
 *   D5  GPIO6   SCL
 *   D6  GPIO43  RS-485 TX      D7 GPIO44 RS-485 RX      D8 GPIO7 RS-485 DE
 *   D10 GPIO9   status LED
 *
 * Two constant-current drivers, A and B. Each lights one of its 8 bands, so
 * one A band and one B band can be on together (band_map.h).
 *
 * PC protocol (USB serial, lines end in \n), same lines Kairo already sends:
 *   "NNN,II"  band NNN nm at II %, everything else off     "0,0"  all off
 *   "ON NNN II" add a band    "OFF NNN"    "OE 0"    "PING"    "STATUS"
 * 100 % means the band's own current limit (MAX_MA in puck_logic.h).
 *
 * Chain: the puck with a PC on its USB port is the leader. It repeats its
 * whole light state on RS-485 twice a second ("SYNC ..."). Every other puck
 * follows it and goes dark if the leader is silent for 2 s. Followers never
 * transmit.
 *
 * Safety: boots dark. Band switches are off until commanded. Over 70 C on the
 * LED board sensor everything goes off until it cools below 60 C and a new
 * command arrives. With no sensor fitted there is NO thermal cut-out.
 *
 * Build:  arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3 .
 * Flash:  arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32S3 --port /dev/cu.usbmodemXXXX .
 */
#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include "puck_logic.h"

static const char *FW_VERSION = "2.0";
static const uint8_t CTRL_PINS[2] = { 1, 2 };
static const uint8_t PIN_NTC = 4, PIN_SDA = 5, PIN_SCL = 6;
static const uint8_t PIN_TX = 43, PIN_RX = 44, PIN_DE = 7, PIN_STAT = 9;
static const uint8_t MCP_ADDR = 0x20;
static const uint8_t MCP_IODIRA = 0x00, MCP_OLATA = 0x14;
static const uint32_t PWM_HZ = 20000;
static const uint8_t  PWM_BITS = 10;
static const float TEMP_TRIP_C = 70.0f, TEMP_CLEAR_C = 60.0f;
static const uint32_t SYNC_MS = 500, FOLLOW_TIMEOUT_MS = 2000;

static Puck want, applied;       // commanded state, state on the hardware
static bool mcpOk = false, hot = false;
static float tempC = NAN;
static uint32_t lastSync = 0, lastHeard = 0, lastTemp = 0;

static bool mcpWrite2(uint8_t reg, uint8_t a, uint8_t b) {
  Wire.beginTransmission(MCP_ADDR);
  Wire.write(reg);
  Wire.write(a);
  Wire.write(b);
  return Wire.endTransmission() == 0;
}

// Move the hardware to `want`. A driver's current is taken to zero before its
// band switch changes, and raised again only after the new switch is closed.
static void applyState() {
  if (!mcpOk || hot) puckOff(want);
  bool swap = false;
  for (int g = 0; g < 2; g++)
    if (want.lit[g] != applied.lit[g]) { ledcWrite(CTRL_PINS[g], 0); swap = true; }
  if (swap) {
    delay(8);                                   // CTRL filter is 1 ms; let the current fall
    uint8_t olat[2];
    puckLatches(want, olat);
    if (!mcpWrite2(MCP_OLATA, olat[0], olat[1])) {
      mcpOk = false;                            // switches unknown: keep both drivers at zero
      puckOff(want);
      ledcWrite(CTRL_PINS[0], 0);
      ledcWrite(CTRL_PINS[1], 0);
    }
    delay(2);
  }
  for (int g = 0; g < 2; g++)
    ledcWrite(CTRL_PINS[g], want.lit[g] >= 0 ? ctrlDuty(want.ma[g]) : 0);
  applied = want;
  digitalWrite(PIN_STAT, (applied.lit[0] >= 0 || applied.lit[1] >= 0) ? HIGH : LOW);
}

static bool isLeader() { return HWCDC::isPlugged(); }

static void sendSync() {
  char buf[40];
  puckSyncLine(applied, buf, sizeof(buf));
  digitalWrite(PIN_DE, HIGH);
  Serial1.print(buf);
  Serial1.flush();
  digitalWrite(PIN_DE, LOW);
  lastSync = millis();
}

static void readTemp() {
  uint32_t mv = analogReadMilliVolts(PIN_NTC);
  if (mv > 3200 || mv < 50) { tempC = NAN; return; }      // no sensor / shorted
  float r = 10000.0f * mv / (3300.0f - mv);
  tempC = 1.0f / (1.0f / 298.15f + logf(r / 10000.0f) / 3950.0f) - 273.15f;
  if (tempC > TEMP_TRIP_C) hot = true;
  else if (tempC < TEMP_CLEAR_C) hot = false;
}

static void statusLine() {
  char t[12] = "none";
  if (!isnan(tempC)) snprintf(t, sizeof(t), "%.0f", tempC);
  Serial.printf("STAT A=%d:%d B=%d:%d T=%s HOT=%d SWITCHES=%s ROLE=%s\n",
                applied.lit[0] >= 0 ? BAND_MAP[applied.lit[0]].nm : 0, applied.ma[0],
                applied.lit[1] >= 0 ? BAND_MAP[applied.lit[1]].nm : 0, applied.ma[1],
                t, hot ? 1 : 0, mcpOk ? "ok" : "MISSING", isLeader() ? "leader" : "follower");
}

static void handlePcLine(char *s) {
  char reply[48];
  if (!strcmp(s, "STATUS")) { statusLine(); return; }
  if (!puckHandleLine(want, s, reply, sizeof(reply), FW_VERSION)) {
    Serial.print("ERR unknown command\n");
    return;
  }
  bool asked = want.lit[0] >= 0 || want.lit[1] >= 0;
  applyState();
  if (asked && applied.lit[0] < 0 && applied.lit[1] < 0)      // applyState refused
    strcpy(reply, hot ? "ERR too hot\n" : "ERR band switches not responding\n");
  Serial.print(reply);
  sendSync();
}

static bool readLine(Stream &in, char *buf, int &len, int cap) {
  while (in.available()) {
    char c = (char)in.read();
    if (c == '\n') {
      buf[len] = 0;
      bool got = len > 0;
      len = 0;
      if (got) return true;
    } else if (c != '\r' && len < cap - 1) {
      buf[len++] = c;
    }
  }
  return false;
}

void setup() {
  for (int g = 0; g < 2; g++) {
    pinMode(CTRL_PINS[g], OUTPUT);
    digitalWrite(CTRL_PINS[g], LOW);
  }
  pinMode(PIN_DE, OUTPUT);
  digitalWrite(PIN_DE, LOW);
  pinMode(PIN_STAT, OUTPUT);
  digitalWrite(PIN_STAT, LOW);
  puckOff(want);
  puckOff(applied);

  Serial.begin(115200);
  Serial1.begin(115200, SERIAL_8N1, PIN_RX, PIN_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  // Latches to 0 (all band switches open) before the pins become outputs.
  mcpOk = mcpWrite2(MCP_OLATA, 0, 0) && mcpWrite2(MCP_IODIRA, 0, 0);
  for (int g = 0; g < 2; g++) {
    ledcAttach(CTRL_PINS[g], PWM_HZ, PWM_BITS);
    ledcWrite(CTRL_PINS[g], 0);
  }
  lastHeard = millis();
}

void loop() {
  static char pc[160], bus[64];
  static int pcLen = 0, busLen = 0;
  uint32_t now = millis();

  if (now - lastTemp >= 500) {
    lastTemp = now;
    bool was = hot;
    readTemp();
    if (hot && !was) applyState();
  }

  if (isLeader()) {
    while (readLine(Serial, pc, pcLen, sizeof(pc))) handlePcLine(pc);
    while (Serial1.available()) Serial1.read();            // followers never talk
    if (now - lastSync >= SYNC_MS) sendSync();
    lastHeard = now;
  } else {
    while (readLine(Serial1, bus, busLen, sizeof(bus))) {
      if (puckApplySync(want, bus)) { lastHeard = millis(); applyState(); }
    }
    if (now - lastHeard > FOLLOW_TIMEOUT_MS && (applied.lit[0] >= 0 || applied.lit[1] >= 0)) {
      puckOff(want);
      applyState();
    }
  }
}
