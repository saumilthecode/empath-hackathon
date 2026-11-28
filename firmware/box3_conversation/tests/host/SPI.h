#pragma once

#include "Arduino.h"

constexpr int HSPI = 1;
constexpr int MSBFIRST = 1;
constexpr int SPI_MODE0 = 0;

class SPISettings {
 public:
  SPISettings(int, int, int) {}
};

class SPIClass {
 public:
  explicit SPIClass(int) {}
  bool begin(int, int, int, int) { return true; }
  void beginTransaction(const SPISettings&) {}
  void endTransaction() {}
  void write(uint8_t byte) { command = byte; }
  void writeBytes(const uint8_t* data, size_t size) {
    if (command == 0x2B && size == 4) firstRow = (data[0] << 8) | data[1];
  }
  void writePixels(const uint16_t* rgb565, size_t bytes) {
    const size_t offset = firstRow * 320;
    const size_t count = bytes / sizeof(uint16_t);
    if (command != 0x2C || offset + count > host::pixels.size()) std::abort();
    std::copy_n(rgb565, count, host::pixels.begin() + offset);
  }

 private:
  uint8_t command = 0;
  size_t firstRow = 0;
};
