#pragma once

#include "esphome/core/component.h"
#include "esphome/core/hal.h"
#include "esphome/components/display/display_buffer.h"

#include "epd_driver.h"

#ifdef USE_ESP32_FRAMEWORK_ARDUINO

namespace esphome {
namespace lilygo_t5_47_plus {

class LilygoT5_47PlusDisplay : public display::DisplayBuffer {
 public:
  float get_setup_priority() const override;

  void dump_config() override;

  void display();
  void update() override;

  // Redraw the whole buffer, but send only this rectangle to the panel.
  // Only the rectangle flashes, so this is much faster than update().
  // After full_refresh_every partial updates, a full update() runs instead
  // to clear ghosting.
  void partial_update(int x, int y, int w, int h);
  void set_full_refresh_every(uint16_t count) { this->full_refresh_every_ = count; }
  void set_partial_clear_cycles(uint8_t cycles) { this->partial_clear_cycles_ = cycles; }
  void fill(Color color) override;

  void setup() override;
  void on_safe_shutdown() override;

  display::DisplayType get_display_type() override { return display::DisplayType::DISPLAY_TYPE_GRAYSCALE; }

 protected:
  void draw_absolute_pixel_internal(int x, int y, Color color) override;

  int get_width_internal() override { return 960; }

  int get_height_internal() override { return 540; }

  size_t get_buffer_length_();

  uint16_t full_refresh_every_{20};
  uint8_t partial_clear_cycles_{2};
  uint16_t partial_count_{0};
};

}  // namespace lilygo_t5_47_plus
}  // namespace esphome

#endif  // USE_ESP32_FRAMEWORK_ARDUINO
