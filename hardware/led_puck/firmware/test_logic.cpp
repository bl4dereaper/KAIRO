// PC test of the puck protocol logic (no hardware).
//   clang++ -std=c++17 -Wall -o /tmp/puck_test test_logic.cpp && /tmp/puck_test
#include "kairo_puck/puck_logic.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const char *send(Puck &p, const char *line) {
  static char reply[64];
  char buf[160];
  snprintf(buf, sizeof(buf), "%s", line);
  reply[0] = 0;
  if (!puckHandleLine(p, buf, reply, sizeof(reply), "T")) snprintf(reply, sizeof(reply), "UNKNOWN\n");
  return reply;
}

static int bits(uint8_t v) { int n = 0; for (; v; v >>= 1) n += v & 1; return n; }

int main() {
  Puck p;
  puckOff(p);
  uint8_t o[2];

  // map sanity: 8 bands per group, every (port, bit) used once
  int perGroup[2] = {0, 0}, used[2] = {0, 0};
  for (int b = 0; b < NUM_BANDS; b++) {
    perGroup[BAND_MAP[b].group]++;
    CHECK(!(used[BAND_MAP[b].port] & (1 << BAND_MAP[b].bit)));
    used[BAND_MAP[b].port] |= 1 << BAND_MAP[b].bit;
    CHECK(MAX_MA[b] >= MIN_MA && MAX_MA[b] <= FULL_SCALE_MA);
  }
  CHECK(perGroup[0] == 8 && perGroup[1] == 8 && used[0] == 0xFF && used[1] == 0xFF);

  // every Kairo line: exactly one switch closed, current = that band's limit
  for (int b = 0; b < NUM_BANDS; b++) {
    char line[16];
    snprintf(line, sizeof(line), "%d,100", BAND_MAP[b].nm);
    CHECK(!strcmp(send(p, line), "OK\n"));
    puckLatches(p, o);
    CHECK(bits(o[0]) + bits(o[1]) == 1);
    CHECK(o[BAND_MAP[b].port] == (1 << BAND_MAP[b].bit));
    CHECK(p.ma[BAND_MAP[b].group] == MAX_MA[b] && p.lit[1 - BAND_MAP[b].group] == -1);
  }
  CHECK(!strcmp(send(p, "0,0"), "OK\n"));
  puckLatches(p, o);
  CHECK(o[0] == 0 && o[1] == 0 && p.ma[0] == 0 && p.ma[1] == 0);

  // two at once: one band from each group; same group replaces
  send(p, "ON 365 100"); send(p, "ON 385 50");
  CHECK(p.lit[0] == bandIndex(365) && p.lit[1] == bandIndex(385));
  puckLatches(p, o);
  CHECK(bits(o[0]) == 1 && bits(o[1]) == 1);
  send(p, "ON 395 100");                       // 395 is group A like 365
  CHECK(p.lit[0] == bandIndex(395) && p.lit[1] == bandIndex(385));
  puckLatches(p, o);
  CHECK(bits(o[0]) + bits(o[1]) == 2);
  send(p, "OFF 365");                          // not lit: no change
  CHECK(p.lit[0] == bandIndex(395));
  send(p, "OFF 395");
  CHECK(p.lit[0] == -1 && p.lit[1] == bandIndex(385));
  send(p, "660,100");                          // Kairo line clears the other group
  CHECK(p.lit[0] == bandIndex(660) && p.lit[1] == -1);
  send(p, "OE 0");
  CHECK(p.lit[0] == -1 && p.lit[1] == -1);

  // limits
  CHECK(bandMilliamps(bandIndex(365), 100) == 500 && bandMilliamps(bandIndex(365), 1) == MIN_MA);
  CHECK(bandMilliamps(bandIndex(365), 0) == 0 && bandMilliamps(bandIndex(365), 500) == 500);
  CHECK(ctrlDuty(0) == 0 && ctrlDuty(1000) == 775 && ctrlDuty(5000) == 775);
  CHECK(ctrlDuty(MIN_MA) > 93 && ctrlDuty(500) > ctrlDuty(350));   // 93 = 0.3 V, the off threshold

  // bad input leaves the state alone
  send(p, "450,100");
  Puck before = p;
  CHECK(!strncmp(send(p, "451,100"), "ERR", 3) && !strncmp(send(p, "450,101"), "ERR", 3));
  CHECK(!strncmp(send(p, "abc,10"), "ERR", 3) && !strncmp(send(p, "450,-5"), "ERR", 3));
  CHECK(!strncmp(send(p, "ON 450"), "ERR", 3) && !strcmp(send(p, "BOGUS"), "UNKNOWN\n"));
  CHECK(puckSame(p, before));
  CHECK(!strcmp(send(p, "PING"), "OK KAIRO-PUCK T\n"));

  // chain: a follower reproduces the leader, clamps, and rejects nonsense
  send(p, "0,0"); send(p, "ON 940 100"); send(p, "ON 850 40");
  char line[40];
  puckSyncLine(p, line, sizeof(line));
  Puck f;
  puckOff(f);
  CHECK(puckApplySync(f, line) && puckSame(f, p));
  char over[] = "SYNC 365 999 0 0";
  CHECK(puckApplySync(f, over) && f.ma[0] == 500 && f.lit[1] == -1);
  Puck keep = f;
  char wrongGroup[] = "SYNC 385 300 0 0", junk[] = "SYNC 365 x 0 0", shortLine[] = "SYNC 365 300";
  CHECK(!puckApplySync(f, wrongGroup) && !puckApplySync(f, junk) && !puckApplySync(f, shortLine));
  CHECK(puckSame(f, keep));
  char dark[] = "SYNC 0 0 0 0";
  CHECK(puckApplySync(f, dark) && f.lit[0] == -1 && f.lit[1] == -1);

  printf(fails ? "%d FAILED\n" : "all puck logic checks passed\n", fails);
  return fails ? 1 : 0;
}
