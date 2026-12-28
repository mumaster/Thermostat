// Host tests for ketel_logic.h. Build and run on the Mac:
//   clang++ -std=c++17 -Wall -Wextra -Werror -I ketel ketel/tests/test_ketel_logic.cpp -o /tmp/ketel_tests && /tmp/ketel_tests
#include "ketel_logic.h"

#include <cmath>
#include <cstdio>
#include <cstring>

using namespace ketel;

static int failures = 0;
static int checks_in_test = 0;

#define CHECK(cond)                                                     \
  do {                                                                  \
    checks_in_test++;                                                   \
    if (!(cond)) {                                                      \
      std::printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);     \
      failures++;                                                       \
    }                                                                   \
  } while (0)

#define CHECK_NEAR(a, b)                                                        \
  do {                                                                          \
    checks_in_test++;                                                           \
    const double va = (a), vb = (b);                                            \
    if (!(std::fabs(va - vb) <= 0.01)) {                                        \
      std::printf("  FAIL %s:%d  %s = %.3f, expected %.3f\n", __FILE__, __LINE__, \
                  #a, va, vb);                                                  \
      failures++;                                                               \
    }                                                                           \
  } while (0)

static uint32_t next_pid_seq = 1;

// A packet from the screen at `now`; each call also simulates a new PID output.
static Inputs fresh(uint32_t now, float room, float target, float pid) {
  Inputs in{};
  in.pid_seq = next_pid_seq++;
  in.now_ms = now;
  in.screen_seen = true;
  in.screen_rx_ms = now;
  in.room_c = room;
  in.target_c = target;
  in.pid_fraction = pid;
  in.extra_seen = false;
  in.extra_set_ms = 0;
  in.extra_c = 0.0f;
  in.return_c = NAN;
  return in;
}

static Inputs with_extra(Inputs in, float extra_c) {
  in.extra_seen = true;
  in.extra_set_ms = in.now_ms;
  in.extra_c = extra_c;
  return in;
}

// Enter NORMAL and let one new PID output arrive, as on the device.
static Result settle(Controller &c, uint32_t now, float pid, const Settings &s) {
  c.update(fresh(now, 19.0f, 20.0f, pid), s);
  return c.update(fresh(now + 5000, 19.0f, 20.0f, pid), s);
}

// Inputs for a moment with no new screen packet since `last_rx`.
static Inputs stale(uint32_t now, uint32_t last_rx) {
  Inputs in = fresh(now, 19.0f, 20.0f, 0.5f);
  in.screen_rx_ms = last_rx;
  return in;
}

static void test_pid_to_flow() {
  Settings s;
  CHECK_NEAR(pid_to_flow(0.0f, s), 0.0);
  CHECK_NEAR(pid_to_flow(1.0f, s), 70.0);
  CHECK_NEAR(pid_to_flow(0.5f, s), 47.5);
  CHECK_NEAR(pid_to_flow(NAN, s), 0.0);
  CHECK_NEAR(pid_to_flow(1.5f, s), 70.0);
  CHECK_NEAR(pid_to_flow(-0.2f, s), 0.0);
}

static void test_bad_max_flow() {
  Settings s;
  s.max_flow_c = 20.0f;
  CHECK_NEAR(pid_to_flow(1.0f, s), 25.0);
  CHECK_NEAR(pid_to_flow(0.5f, s), 25.0);
}

static void test_limiter() {
  Settings s;
  CHECK_NEAR(apply_return_limiter(60.0f, 60.0f, s), 60.0);  // off
  s.return_limiter_on = true;
  CHECK_NEAR(apply_return_limiter(60.0f, 58.0f, s), 54.0);
  CHECK_NEAR(apply_return_limiter(60.0f, 70.0f, s), 40.0);
  CHECK_NEAR(apply_return_limiter(35.0f, 70.0f, s), 35.0);
  CHECK_NEAR(apply_return_limiter(60.0f, NAN, s), 60.0);
  CHECK_NEAR(apply_return_limiter(0.0f, 70.0f, s), 0.0);
}

static void test_extra_valid() {
  Settings s;
  Inputs in = fresh(0, 19.0f, 20.0f, 0.5f);
  in.extra_seen = true;
  in.extra_set_ms = 0;
  in.extra_c = 60.0f;
  in.now_ms = 899999;
  CHECK(extra_demand_valid(in, s));
  in.now_ms = 900001;
  CHECK(!extra_demand_valid(in, s));
  in.now_ms = 1000;
  in.extra_seen = false;
  CHECK(!extra_demand_valid(in, s));
}

static void test_boot_without_data() {
  Settings s;
  Controller c;
  Inputs in = fresh(0, NAN, NAN, 0.0f);
  in.screen_seen = false;
  Result r = c.update(in, s);
  CHECK(r.mode == Mode::HOLD);
  CHECK_NEAR(r.t_set_c, 0.0);
  in.now_ms = 3600001;
  r = c.update(in, s);
  CHECK(r.mode == Mode::LOST_OFF);
  CHECK_NEAR(r.t_set_c, 0.0);
}

static void test_normal() {
  Settings s;
  Controller c;
  // First NORMAL update waits for a fresh PID output (no spike from a stale one).
  Result r = c.update(fresh(1000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK_NEAR(r.t_set_c, 0.0);
  r = c.update(fresh(6000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK_NEAR(r.t_set_c, 47.5);
}

static void test_extra_demand_wins() {
  Settings s;
  Controller c;
  Result r = c.update(with_extra(fresh(1000, 19.0f, 20.0f, 0.5f), 60.0f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK_NEAR(r.t_set_c, 60.0);
  r = c.update(with_extra(fresh(2000, 19.0f, 20.0f, 0.5f), 80.0f), s);
  CHECK_NEAR(r.t_set_c, 70.0);
}

static void test_extra_demand_clamped() {
  Settings s;
  s.max_flow_c = 50.0f;
  Controller c;
  Result r = c.update(with_extra(fresh(1000, 19.0f, 20.0f, 1.0f), 65.0f), s);
  CHECK_NEAR(r.t_set_c, 50.0);
}

static void test_uit() {
  Settings s;
  Controller c;
  Result r = c.update(with_extra(fresh(1000, 19.0f, 14.5f, 0.8f), 60.0f), s);
  CHECK(r.mode == Mode::UIT);
  CHECK_NEAR(r.t_set_c, 0.0);
}

static void test_hold_then_off() {
  Settings s;
  Controller c;
  settle(c, 0, 0.5f, s);
  Result r = c.update(stale(185001, 5000), s);
  CHECK(r.mode == Mode::HOLD);
  CHECK_NEAR(r.t_set_c, 47.5);
  r = c.update(stale(185001 + 3600000, 5000), s);
  CHECK(r.mode == Mode::LOST_OFF);
  CHECK_NEAR(r.t_set_c, 0.0);
  r = c.update(with_extra(stale(185001 + 3600001, 5000), 45.0f), s);
  CHECK(r.mode == Mode::LOST_OFF);
  CHECK_NEAR(r.t_set_c, 45.0);
}

static void test_hold_plus_extra() {
  Settings s;
  Controller c;
  settle(c, 0, 0.5f, s);
  Result r = c.update(with_extra(stale(200000, 0), 60.0f), s);
  CHECK(r.mode == Mode::HOLD);
  CHECK_NEAR(r.t_set_c, 60.0);
}

static void test_room_nan_counts_as_lost() {
  Settings s;
  Controller c;
  Result r = settle(c, 0, 0.5f, s);
  CHECK_NEAR(r.t_set_c, 47.5);
  r = c.update(fresh(6000, NAN, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::HOLD);
  CHECK_NEAR(r.t_set_c, 47.5);
}

static void test_uit_then_lost() {
  Settings s;
  Controller c;
  c.update(fresh(0, 19.0f, 14.5f, 0.8f), s);
  Result r = c.update(with_extra(stale(3 * 3600000u, 0), 60.0f), s);
  CHECK(r.mode == Mode::UIT);
  CHECK_NEAR(r.t_set_c, 0.0);
}

static void test_reset_pid_on_return() {
  Settings s;
  Controller c;
  settle(c, 0, 0.5f, s);
  Result r = c.update(stale(200000, 0), s);
  CHECK(r.mode == Mode::HOLD);
  r = c.update(fresh(201000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK(r.reset_pid);
  r = c.update(fresh(206000, 19.0f, 20.0f, 0.5f), s);
  CHECK(!r.reset_pid);
  r = c.update(fresh(211000, 19.0f, 14.5f, 0.5f), s);
  CHECK(r.mode == Mode::UIT);
  r = c.update(fresh(216000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK(r.reset_pid);
}

static void test_limiter_in_normal() {
  Settings s;
  s.return_limiter_on = true;
  Controller c;
  settle(c, 0, 1.0f, s);
  Inputs in = fresh(10000, 19.0f, 20.0f, 1.0f);
  in.return_c = 60.0f;
  Result r = c.update(in, s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK_NEAR(r.t_set_c, 60.0);
}

static void test_wraparound() {
  Settings s;
  Controller c;
  Inputs in = fresh(0x00000100u, 19.0f, 20.0f, 0.5f);
  in.screen_rx_ms = 0xFFFFFF00u;
  Result r = c.update(in, s);
  CHECK(r.mode == Mode::NORMAL);
}

static void test_mode_names() {
  CHECK(std::strcmp(mode_name(Mode::NORMAL), "Normaal") == 0);
  CHECK(std::strcmp(mode_name(Mode::HOLD), "Vasthouden") == 0);
  CHECK(std::strcmp(mode_name(Mode::LOST_OFF), "Uit, geen verbinding") == 0);
  CHECK(std::strcmp(mode_name(Mode::UIT), "Uit") == 0);
}


static void test_no_spike_after_return() {
  Settings s;
  Controller c;
  settle(c, 0, 0.5f, s);                      // 47.5
  c.update(stale(200000, 5000), s);           // HOLD 47.5
  // Contact back: the PID's first output after the gap is a spike (1.0).
  Result r = c.update(fresh(210000, 19.0f, 20.0f, 1.0f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK(r.reset_pid);
  CHECK_NEAR(r.t_set_c, 47.5);                // keeps the held value
  Inputs same = fresh(215000, 19.0f, 20.0f, 1.0f);
  same.pid_seq = next_pid_seq - 2;            // no new PID output yet
  r = c.update(same, s);
  CHECK_NEAR(r.t_set_c, 47.5);
  r = c.update(fresh(225000, 19.0f, 20.0f, 0.6f), s);  // fresh output after the reset
  CHECK_NEAR(r.t_set_c, 52.0);
}

static void test_lost_off_latched_across_wrap() {
  Settings s;
  Controller c;
  settle(c, 0, 0.5f, s);
  c.update(stale(185001, 5000), s);                       // HOLD
  Result r = c.update(stale(185001 + 3600000, 5000), s);  // LOST_OFF
  CHECK(r.mode == Mode::LOST_OFF);
  // 49.7 days later millis() has wrapped: "elapsed since lost" looks tiny again.
  r = c.update(stale(185001u + 7u, 5000), s);
  CHECK(r.mode == Mode::LOST_OFF);
  CHECK_NEAR(r.t_set_c, 0.0);
  // ...and the old receive time looks fresh again: still no contact.
  r = c.update(stale(6000, 5000), s);
  CHECK(r.mode == Mode::LOST_OFF);
  CHECK_NEAR(r.t_set_c, 0.0);
  // A real new packet brings it back.
  r = c.update(fresh(7000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
}

static void test_extra_not_revived_by_wrap() {
  Settings s;
  Controller c;
  Inputs in = stale(0, 0);
  in.screen_seen = false;
  in.extra_seen = true;
  in.extra_set_ms = 0;
  in.extra_c = 60.0f;
  Result r = c.update(in, s);
  CHECK_NEAR(r.t_set_c, 60.0);
  in.now_ms = 900001;
  r = c.update(in, s);
  CHECK_NEAR(r.t_set_c, 0.0);
  in.now_ms = 10;  // wrapped: same old write must stay expired
  r = c.update(in, s);
  CHECK_NEAR(r.t_set_c, 0.0);
  in.extra_set_ms = 10;  // HA writes again
  in.now_ms = 20;
  r = c.update(in, s);
  CHECK_NEAR(r.t_set_c, 60.0);
}

static void test_small_extra_ignored() {
  Settings s;
  Controller c;
  settle(c, 0, 0.0f, s);
  Result r = c.update(with_extra(fresh(10000, 19.0f, 20.0f, 0.0f), 10.0f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK_NEAR(r.t_set_c, 0.0);
  r = c.update(with_extra(fresh(15000, 19.0f, 20.0f, 0.0f), NAN), s);
  CHECK_NEAR(r.t_set_c, 0.0);
}

static void test_uit_restored_after_reboot() {
  Settings s;
  Controller c;  // fresh boot, screen unreachable, "Uit" remembered in flash
  Inputs in = with_extra(stale(0, 0), 60.0f);
  in.screen_seen = false;
  in.uit_restored = true;
  Result r = c.update(in, s);
  CHECK(r.mode == Mode::UIT);
  CHECK_NEAR(r.t_set_c, 0.0);
  CHECK(r.uit);
  // Later, contact with a normal target clears it.
  r = c.update(fresh(10000, 19.0f, 20.0f, 0.5f), s);
  CHECK(r.mode == Mode::NORMAL);
  CHECK(!r.uit);
}

#define RUN(t)                                                        \
  do {                                                                \
    const int before = failures;                                      \
    checks_in_test = 0;                                               \
    t();                                                              \
    std::printf("%s %s (%d checks)\n", failures == before ? "ok  " : "FAIL", #t, \
                checks_in_test);                                      \
  } while (0)

int main() {
  RUN(test_pid_to_flow);
  RUN(test_bad_max_flow);
  RUN(test_limiter);
  RUN(test_extra_valid);
  RUN(test_boot_without_data);
  RUN(test_normal);
  RUN(test_extra_demand_wins);
  RUN(test_extra_demand_clamped);
  RUN(test_uit);
  RUN(test_hold_then_off);
  RUN(test_hold_plus_extra);
  RUN(test_room_nan_counts_as_lost);
  RUN(test_uit_then_lost);
  RUN(test_reset_pid_on_return);
  RUN(test_limiter_in_normal);
  RUN(test_wraparound);
  RUN(test_mode_names);
  RUN(test_no_spike_after_return);
  RUN(test_lost_off_latched_across_wrap);
  RUN(test_extra_not_revived_by_wrap);
  RUN(test_small_extra_ignored);
  RUN(test_uit_restored_after_reboot);
  std::printf("%s: %d failure(s)\n", failures ? "FAILED" : "PASSED", failures);
  return failures ? 1 : 0;
}
