#pragma once

#include "Arduino.h"

constexpr int I2S_MODE_STD = 0;
constexpr int I2S_DATA_BIT_WIDTH_16BIT = 16;
constexpr int I2S_SLOT_MODE_STEREO = 2;
constexpr int ESP_OK = 0;

class I2SClass {
 public:
  void setPins(int, int, int, int, int) {}
  void setTimeout(int) {}
  bool begin(int, uint32_t, int, int) { return true; }
  int rxChan() const { return 0; }
  size_t readBytes(char* data, size_t size) const { std::memset(data, 0, size); return size; }
  size_t write(const int16_t*, size_t bytes) const { return bytes; }
};

inline int i2s_channel_read(int, int16_t* destination, size_t capacity, size_t* bytes, int) {
  for (size_t index = 0; index < capacity / sizeof(int16_t); ++index) {
    destination[index] = index % 4 < 2 ? 300 : -300;
  }
  *bytes = capacity;
  return ESP_OK;
}
