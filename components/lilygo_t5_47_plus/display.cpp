#include "display.h"
#include "esphome/core/log.h"
#include "esphome/core/application.h"
#include "esphome/core/helpers.h"
#ifdef USE_ESP32_FRAMEWORK_ARDUINO

#include <esp32-hal-gpio.h>
#include <esp_heap_caps.h>
#include <esp_sleep.h>
#include <algorithm>
#include <cstring>

namespace esphome {
namespace lilygo_t5_47_plus {

static const char *const TAG = "lilygo_t5_47_plus";

void LilygoT5_47PlusDisplay::setup() {
  ESP_LOGV(TAG, "Initialize called");

  ESP_LOGV(TAG, "Free heap: %d bytes", heap_caps_get_free_size(MALLOC_CAP_8BIT));
  ESP_LOGV(TAG, "Free PSRAM: %d bytes", heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
  ESP_LOGV(TAG, "Largest free PSRAM block: %d bytes", heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));

  epd_init();
  uint32_t buffer_size = this->get_buffer_length_();
  ESP_LOGD(TAG, "Buffer size: %u bytes", buffer_size);

  this->buffer_ = (uint8_t *) heap_caps_malloc(buffer_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (this->buffer_ == nullptr) {
    ESP_LOGE(TAG, "Could not allocate display buffer (%u bytes). Is PSRAM enabled?", buffer_size);
    this->mark_failed();
    return;
  }

  memset(this->buffer_, 0xFF, buffer_size);
}

float LilygoT5_47PlusDisplay::get_setup_priority() const { return setup_priority::PROCESSOR; }
size_t LilygoT5_47PlusDisplay::get_buffer_length_() {
  return this->get_width_internal() * this->get_height_internal() / 2;
}

void LilygoT5_47PlusDisplay::update() {
  uint32_t t0 = esphome::millis();
  this->do_update_();
  uint32_t t1 = esphome::millis();
  this->display();
  uint32_t t2 = esphome::millis();
  ESP_LOGV(TAG, "update(): do_update_=%ums, display=%ums, total=%ums", t1 - t0, t2 - t1, t2 - t0);
}

void LilygoT5_47PlusDisplay::partial_update(int x, int y, int w, int h) {
  if (this->buffer_ == nullptr)
    return;
  if (this->full_refresh_every_ > 0 && this->partial_count_ >= this->full_refresh_every_) {
    ESP_LOGD(TAG, "%u partial updates since the last full one: full update to clear ghosting", this->partial_count_);
    this->update();
    return;
  }

  const int width = this->get_width_internal();
  const int height = this->get_height_internal();
  // Two pixels share a byte, so start and end on an even column.
  int x0 = std::max(x, 0) & ~1;
  int x1 = (std::min(x + w, width) + 1) & ~1;
  int y0 = std::max(y, 0);
  int y1 = std::min(y + h, height);
  if (x1 > width)
    x1 = width;
  if (x1 <= x0 || y1 <= y0)
    return;
  const int area_w = x1 - x0;
  const int area_h = y1 - y0;

  uint32_t t0 = esphome::millis();
  this->do_update_();

  const size_t row_bytes = area_w / 2;
  auto *area_buf = (uint8_t *) heap_caps_malloc(row_bytes * area_h, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (area_buf == nullptr) {
    ESP_LOGW(TAG, "No memory for a partial update, doing a full one");
    this->display();
    return;
  }
  for (int row = 0; row < area_h; row++) {
    memcpy(area_buf + row * row_bytes, this->buffer_ + (y0 + row) * (width / 2) + x0 / 2, row_bytes);
  }

  Rect_t area;
  area.x = x0;
  area.y = y0;
  area.width = area_w;
  area.height = area_h;

  uint32_t t1 = esphome::millis();
  epd_poweron();
  epd_clear_area_cycles(area, this->partial_clear_cycles_, 50);
  epd_draw_grayscale_image(area, area_buf);
  epd_poweroff();
  heap_caps_free(area_buf);
  this->partial_count_++;
  uint32_t t2 = esphome::millis();

  ESP_LOGD(TAG, "Partial update %d,%d %dx%d (#%u): render=%ums panel=%ums", x0, y0, area_w, area_h,
           this->partial_count_, t1 - t0, t2 - t1);
}

void HOT LilygoT5_47PlusDisplay::draw_absolute_pixel_internal(int x, int y, Color color) {
  if (x >= this->get_width_internal() || y >= this->get_height_internal() || x < 0 || y < 0)
    return;
  // ESPHome's logical COLOR_ON is a marked pixel. On E-Paper that means black,
  // while COLOR_OFF is the unmarked white paper background.
  uint8_t luminance =
      (color.red * 2126 / 10000) + (color.green * 7152 / 10000) + (color.blue * 722 / 10000);
  uint8_t gs = 255 - luminance;
  epd_draw_pixel(x, y, gs, this->buffer_);
}

void LilygoT5_47PlusDisplay::fill(Color color) {
  if (this->buffer_ == nullptr)
    return;
  // Match draw_absolute_pixel_internal(): logical OFF is white paper and ON is
  // black ink.
  uint8_t luminance =
      (color.red * 2126 / 10000) + (color.green * 7152 / 10000) + (color.blue * 722 / 10000);
  uint8_t gs = 255 - luminance;
  // 4-bit per pixel: pack same value into both nibbles
  uint8_t fill_byte = (gs & 0xF0) | (gs >> 4);
  memset(this->buffer_, fill_byte, this->get_buffer_length_());
}

void LilygoT5_47PlusDisplay::dump_config() {
  LOG_DISPLAY("", "LilygoT5_47PlusDisplay", this);
  LOG_UPDATE_INTERVAL(this);
  // Log why the ESP32-S3 woke up — helps verify deep sleep is working
  esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
  switch (cause) {
    case ESP_SLEEP_WAKEUP_UNDEFINED:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: power-on / normal reset");
      break;
    case ESP_SLEEP_WAKEUP_TIMER:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: timer (deep sleep)");
      break;
    case ESP_SLEEP_WAKEUP_EXT0:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: ext0 pin");
      break;
    case ESP_SLEEP_WAKEUP_EXT1:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: ext1 pin(s)");
      break;
    case ESP_SLEEP_WAKEUP_TOUCHPAD:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: touch pad");
      break;
    default:
      ESP_LOGCONFIG(TAG, "  Wakeup cause: other (%d)", (int) cause);
      break;
  }
}

void LilygoT5_47PlusDisplay::display() {
  uint32_t t0 = esphome::millis();
  ESP_LOGD(TAG, "Refreshing EPD...");

  epd_poweron();
  uint32_t t1 = esphome::millis();

  epd_clear();
  uint32_t t2 = esphome::millis();

  epd_draw_grayscale_image(epd_full_screen(), this->buffer_);
  uint32_t t3 = esphome::millis();

  epd_poweroff();
  uint32_t t4 = esphome::millis();
  this->partial_count_ = 0;

  ESP_LOGD(TAG, "EPD refresh done: poweron=%ums clear=%ums draw=%ums poweroff=%ums total=%ums", t1 - t0, t2 - t1,
           t3 - t2, t4 - t3, t4 - t0);
}

void LilygoT5_47PlusDisplay::on_safe_shutdown() {
  // Fully power off the EPD supply before entering deep sleep.
  // The e-paper retains its image without power, so this is safe.
  epd_poweroff_all();
  ESP_LOGD(TAG, "EPD powered off for shutdown");
}

}  // namespace lilygo_t5_47_plus
}  // namespace esphome

#endif  // USE_ESP32_FRAMEWORK_ARDUINO
