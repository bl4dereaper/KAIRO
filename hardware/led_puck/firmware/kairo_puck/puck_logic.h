// Kairo Puck - protocol and band logic. Plain C++ (no Arduino calls) so
// ../test_logic.cpp can run it on the PC.
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct BandMap { uint16_t nm; uint8_t group, port, bit; };
#include "band_map.h"

static const int NUM_BANDS = 16;

// Current limit per band, mA, in BAND_MAP order. Deliberately below the
// datasheet absolute maximums until the board's heat has been measured:
//   365 nm 1.0 A, 385/395/850/940 nm 1.5 A (Luminus SST-10 UV / IR)
//   500 nm 1.2 A (Nichia NCSE219B-V1), 590/615 nm 1.5 A (Cree XP-E2)
//   560 nm: only a 700 mA test current is published (Lumixtar), so 500 here
// 420-470, 530 and 630-730 nm (other SST-10 parts) are still unchecked.
static const uint16_t MAX_MA[NUM_BANDS] = {
  500, 700, 700, 500, 500, 500, 700, 500,     // 365 385 395 420 450 470 500 530
  500, 700, 700, 500, 500, 500, 700, 700      // 560 590 615 630 660 730 850 940
};
// Below this the driver would switch faster than its 1 MHz limit (100 uH, 24 V).
static const uint16_t MIN_MA = 150;
static const uint16_t FULL_SCALE_MA = 1000;   // 0.1 V / 0.1 ohm sense resistor

static inline int bandIndex(long nm) {
  for (int b = 0; b < NUM_BANDS; b++)
    if ((long)BAND_MAP[b].nm == nm) return b;
  return -1;
}

// Intensity 1-100 % of the band's own limit; never below MIN_MA.
static inline uint16_t bandMilliamps(int band, long pct) {
  if (pct <= 0) return 0;
  if (pct > 100) pct = 100;
  long ma = (long)MAX_MA[band] * pct / 100;
  if (ma < MIN_MA) ma = MIN_MA;
  return (uint16_t)ma;
}

// 10-bit PWM duty for the filtered 3.3 V signal on the driver's CTRL pin.
// CTRL 0.3 V = 0 %, 2.5 V = 100 % of FULL_SCALE_MA. Uncalibrated: the chip's
// own pull-up on CTRL shifts this a little, so trim on the bench.
static inline uint16_t ctrlDuty(uint16_t ma) {
  if (ma == 0) return 0;
  if (ma > FULL_SCALE_MA) ma = FULL_SCALE_MA;
  long mv = 300 + 2200L * ma / FULL_SCALE_MA;
  return (uint16_t)(mv * 1023 / 3300);
}

struct Puck {
  int8_t   lit[2];     // band index lit by driver A / B, -1 = none
  uint16_t ma[2];      // its current
};

static inline void puckOff(Puck &p) {
  p.lit[0] = p.lit[1] = -1;
  p.ma[0] = p.ma[1] = 0;
}

// Light one band. exclusive = everything else goes off (what Kairo expects).
// Otherwise only the band's own driver group is replaced.
static inline void puckLight(Puck &p, int band, uint16_t ma, bool exclusive) {
  if (exclusive) puckOff(p);
  int g = BAND_MAP[band].group;
  if (ma == 0) {
    if (p.lit[g] == band) { p.lit[g] = -1; p.ma[g] = 0; }
    return;
  }
  p.lit[g] = (int8_t)band;
  p.ma[g] = ma;
}

// MCP23017 output latches for the band switches: at most one bit per group.
static inline void puckLatches(const Puck &p, uint8_t olat[2]) {
  olat[0] = olat[1] = 0;
  for (int g = 0; g < 2; g++)
    if (p.lit[g] >= 0 && p.ma[g] > 0)
      olat[BAND_MAP[p.lit[g]].port] |= (uint8_t)(1u << BAND_MAP[p.lit[g]].bit);
}

static inline bool puckSame(const Puck &a, const Puck &b) {
  return a.lit[0] == b.lit[0] && a.lit[1] == b.lit[1] && a.ma[0] == b.ma[0] && a.ma[1] == b.ma[1];
}

// "SYNC nmA mA nmB mA" - the whole light state, sent down the chain.
static inline void puckSyncLine(const Puck &p, char *out, size_t n) {
  snprintf(out, n, "SYNC %d %d %d %d\n",
           p.lit[0] >= 0 ? BAND_MAP[p.lit[0]].nm : 0, p.ma[0],
           p.lit[1] >= 0 ? BAND_MAP[p.lit[1]].nm : 0, p.ma[1]);
}

static inline bool allDigits(const char *s) {
  if (!*s) return false;
  for (; *s; s++) if (*s < '0' || *s > '9') return false;
  return true;
}

static inline bool isBlank(char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }

static inline int splitWords(char *s, char **tok, int maxTok) {
  int n = 0;
  while (n < maxTok) {
    while (isBlank(*s)) s++;
    if (!*s) break;
    tok[n++] = s;
    while (*s && !isBlank(*s)) s++;
    if (*s) *s++ = 0;
  }
  return n;
}

// Apply one chain line on a follower puck. Returns false if it is not a valid SYNC.
static inline bool puckApplySync(Puck &p, char *s) {
  char *t[6];
  if (splitWords(s, t, 6) != 5 || strcmp(t[0], "SYNC")) return false;
  for (int i = 1; i < 5; i++) if (!allDigits(t[i])) return false;
  Puck q;
  puckOff(q);
  for (int g = 0; g < 2; g++) {
    long nm = atol(t[1 + 2 * g]), ma = atol(t[2 + 2 * g]);
    if (nm == 0 || ma == 0) continue;
    int b = bandIndex(nm);
    if (b < 0 || BAND_MAP[b].group != g) return false;
    if (ma > MAX_MA[b]) ma = MAX_MA[b];        // a follower enforces its own limits
    q.lit[g] = (int8_t)b;
    q.ma[g] = (uint16_t)ma;
  }
  p = q;
  return true;
}

// One line from the PC. Updates p, writes the reply. Lines:
//   "NNN,II"     Kairo: band NNN nm at II %, everything else off
//   "0,0"        Kairo: all off
//   "ON NNN II"  add a band without switching the other group off
//   "OFF NNN"    switch one band off          "OE 0" all off, "OE 1" no-op
//   "PING"       -> "OK KAIRO-PUCK <version>"
// Returns false for lines it does not know (the sketch handles STATUS).
static inline bool puckHandleLine(Puck &p, char *s, char *reply, size_t n, const char *version) {
  char *comma = strchr(s, ',');
  if (comma) {
    *comma = 0;
    if (!allDigits(s) || !allDigits(comma + 1)) { snprintf(reply, n, "ERR bad line\n"); return true; }
    long nm = atol(s), pct = atol(comma + 1);
    if (nm == 0 && pct == 0) { puckOff(p); snprintf(reply, n, "OK\n"); return true; }
    int b = bandIndex(nm);
    if (b < 0) { snprintf(reply, n, "ERR unknown wavelength\n"); return true; }
    if (pct > 100) { snprintf(reply, n, "ERR intensity range\n"); return true; }
    if (pct == 0) puckOff(p); else puckLight(p, b, bandMilliamps(b, pct), true);
    snprintf(reply, n, "OK\n");
    return true;
  }
  char *t[5];
  int k = splitWords(s, t, 5);
  if (k == 0) { snprintf(reply, n, "ERR empty\n"); return true; }
  if (!strcmp(t[0], "PING")) {
    snprintf(reply, n, "OK KAIRO-PUCK %s\n", version);
  } else if (!strcmp(t[0], "ON")) {
    if (k != 3 || !allDigits(t[1]) || !allDigits(t[2])) { snprintf(reply, n, "ERR ON usage\n"); return true; }
    int b = bandIndex(atol(t[1]));
    long pct = atol(t[2]);
    if (b < 0) { snprintf(reply, n, "ERR unknown wavelength\n"); return true; }
    if (pct > 100) { snprintf(reply, n, "ERR intensity range\n"); return true; }
    puckLight(p, b, bandMilliamps(b, pct), false);
    snprintf(reply, n, "OK\n");
  } else if (!strcmp(t[0], "OFF")) {
    if (k != 2 || !allDigits(t[1])) { snprintf(reply, n, "ERR OFF usage\n"); return true; }
    int b = bandIndex(atol(t[1]));
    if (b < 0) { snprintf(reply, n, "ERR unknown wavelength\n"); return true; }
    puckLight(p, b, 0, false);
    snprintf(reply, n, "OK\n");
  } else if (!strcmp(t[0], "OE")) {
    if (k != 2) { snprintf(reply, n, "ERR OE usage\n"); return true; }
    if (atoi(t[1]) == 0) puckOff(p);
    snprintf(reply, n, "OK\n");
  } else {
    return false;
  }
  return true;
}
