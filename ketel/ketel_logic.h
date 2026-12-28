// Ketel-ESP32 control logic. Pure C++ (no ESPHome headers), so it can be
// unit-tested on the Mac: see ketel/tests/test_ketel_logic.cpp.
// Spec: docs/ketel-esp32-design.md ("Control logic" and "Fallback").
#pragma once

#include <cmath>
#include <cstdint>

namespace ketel {

enum class Mode : uint8_t { NORMAL = 0, HOLD = 1, LOST_OFF = 2, UIT = 3 };

struct Settings {
  float min_flow_c = 25.0f;
  float max_flow_c = 70.0f;
  bool return_limiter_on = false;
  float max_return_c = 55.0f;
  float limiter_gain = 2.0f;      // °C less flow per °C return above the limit
  float limiter_floor_c = 40.0f;  // the limiter never lowers below this
  uint32_t link_timeout_ms = 180000;  // 3 min without screen data = contact lost
  uint32_t hold_ms = 3600000;         // keep the last setpoint this long
  uint32_t extra_ttl_ms = 900000;     // HA extra demand expires after 15 min
  float uit_below_c = 15.0f;          // screen target below this means "Uit"
};

struct Inputs {
  uint32_t now_ms;
  bool screen_seen;       // any packet from the screen since boot
  uint32_t screen_rx_ms;  // time of the last packet from the screen
  float room_c;           // NAN when unknown
  float target_c;         // NAN when unknown
  float pid_fraction;     // PID climate heat output, 0..1
  uint32_t pid_seq;       // counts PID outputs; changes with every new one
  bool extra_seen;        // HA has written "Extra warmtevraag" since boot
  uint32_t extra_set_ms;
  float extra_c;
  float return_c;     // DS18B20 return, else boiler t_ret, else NAN
  bool uit_restored;  // "Uit" remembered in flash; read on the first update only
};

struct Result {
  Mode mode;
  float t_set_c;   // 0 = no heating demand
  bool reset_pid;  // reset the PID integral (just came back to NORMAL)
  bool uit;        // remember this in flash, so "Uit" survives a reboot
};

inline uint32_t elapsed_ms(uint32_t now, uint32_t since) {
  return now - since;  // unsigned: correct across the 49.7-day millis() wrap
}

inline float effective_max_flow(const Settings &s) {
  return std::fmax(s.max_flow_c, s.min_flow_c);
}

// PID output 0..1 to a flow temperature. 0 (or less, or NaN) = no demand.
inline float pid_to_flow(float fraction, const Settings &s) {
  if (std::isnan(fraction) || fraction <= 0.0f) return 0.0f;
  const float f = std::fmin(fraction, 1.0f);
  return s.min_flow_c + f * (effective_max_flow(s) - s.min_flow_c);
}

inline bool extra_demand_valid(const Inputs &in, const Settings &s) {
  return in.extra_seen && elapsed_ms(in.now_ms, in.extra_set_ms) <= s.extra_ttl_ms;
}

// Lowers the setpoint when the return water is too hot; never raises it.
inline float apply_return_limiter(float t_set_c, float return_c, const Settings &s) {
  if (!s.return_limiter_on || t_set_c <= 0.0f || std::isnan(return_c) ||
      return_c <= s.max_return_c)
    return t_set_c;
  return std::fmax(t_set_c - s.limiter_gain * (return_c - s.max_return_c),
                   std::fmin(t_set_c, s.limiter_floor_c));
}

inline const char *mode_name(Mode m) {
  switch (m) {
    case Mode::NORMAL: return "Normaal";
    case Mode::HOLD: return "Vasthouden";
    case Mode::LOST_OFF: return "Uit, geen verbinding";
    case Mode::UIT: return "Uit";
  }
  return "?";
}

class Controller {
 public:
  Result update(const Inputs &in, const Settings &s) {
    if (!started_) {
      started_ = true;
      last_uit_ = in.uit_restored;
    }

    // Once contact is lost, only a packet newer than the last one seen brings it
    // back. This keeps an old receive time from looking fresh after a millis() wrap.
    const bool rx_is_new = !(lost_ && in.screen_rx_ms == lost_rx_stamp_);
    const bool link_ok = in.screen_seen && rx_is_new &&
                         elapsed_ms(in.now_ms, in.screen_rx_ms) <= s.link_timeout_ms &&
                         !std::isnan(in.room_c) && !std::isnan(in.target_c);
    const float extra = extra_demand_(in, s);

    Mode mode;
    float t = 0.0f;
    if (link_ok) {
      lost_ = false;
      hold_expired_ = false;
      if (in.target_c < s.uit_below_c) {
        mode = Mode::UIT;
        last_uit_ = true;
        held_c_ = 0.0f;
      } else {
        mode = Mode::NORMAL;
        last_uit_ = false;
        // The PID's first output after a gap uses the whole gap as its time step
        // and can spike. Keep the held value until a new output arrives.
        if (prev_mode_ != Mode::NORMAL) {
          waiting_for_pid_ = true;
          pid_stamp_ = in.pid_seq;
        } else if (waiting_for_pid_ && in.pid_seq != pid_stamp_) {
          waiting_for_pid_ = false;
        }
        if (!waiting_for_pid_) held_c_ = pid_to_flow(in.pid_fraction, s);
        t = std::fmax(held_c_, extra);
      }
    } else {
      if (!lost_) {
        lost_ = true;
        lost_since_ms_ = in.now_ms;
        lost_rx_stamp_ = in.screen_rx_ms;
      }
      if (!hold_expired_ && elapsed_ms(in.now_ms, lost_since_ms_) >= s.hold_ms) {
        hold_expired_ = true;  // latched: a millis() wrap can't bring the hold back
        held_c_ = 0.0f;
      }
      if (last_uit_) {
        mode = Mode::UIT;
      } else if (!hold_expired_) {
        mode = Mode::HOLD;
        t = std::fmax(held_c_, extra);
      } else {
        mode = Mode::LOST_OFF;
        t = extra;
      }
    }

    t = std::fmin(t, effective_max_flow(s));
    t = apply_return_limiter(t, in.return_c, s);

    const Result r{mode, t, mode == Mode::NORMAL && prev_mode_ != Mode::NORMAL, last_uit_};
    prev_mode_ = mode;
    return r;
  }

 private:
  // HA extra demand in °C, or 0. Below the minimum flow temperature it would only
  // make the boiler fire at its own minimum, so it counts as no demand. Once a
  // write has expired it stays expired until HA writes again (millis() wrap).
  float extra_demand_(const Inputs &in, const Settings &s) {
    if (!in.extra_seen) return 0.0f;
    if (!extra_known_ || in.extra_set_ms != extra_stamp_) {
      extra_known_ = true;
      extra_stamp_ = in.extra_set_ms;
      extra_expired_ = false;
    }
    if (!extra_expired_ && !extra_demand_valid(in, s)) extra_expired_ = true;
    if (extra_expired_ || std::isnan(in.extra_c) || in.extra_c < s.min_flow_c) return 0.0f;
    return in.extra_c;
  }

  bool started_ = false;
  Mode prev_mode_ = Mode::HOLD;
  float held_c_ = 0.0f;
  bool last_uit_ = false;
  bool lost_ = false;
  bool hold_expired_ = false;
  uint32_t lost_since_ms_ = 0;
  uint32_t lost_rx_stamp_ = 0;
  bool waiting_for_pid_ = false;
  uint32_t pid_stamp_ = 0;
  bool extra_known_ = false;
  bool extra_expired_ = false;
  uint32_t extra_stamp_ = 0;
};

}  // namespace ketel
