#pragma once

#include "Arduino.h"

class TestWire {
 public:
  int16_t motionX = 0;
  void setBufferSize(size_t) {}
  void begin(int, int, int) {}
  void setClock(uint32_t) {}
  void beginTransmission(uint8_t value) {
    address = value;
    sent.clear();
  }
  void write(uint8_t value) { sent.push_back(value); }
  int endTransmission(bool = true) {
    if (sent.size() >= 2) requestedRegister = sent[0] << 8 | sent[1];
    if (address == 0x5D && requestedRegister == 0x814E && sent.size() == 3) host::touch.pending = false;
    if (address == 0x24) return host::ttTouch ? 0 : 2;
    if (address == 0x5D) return host::ttTouch ? 2 : 0;
    if (address == 0x14) return 2;
    return 0;
  }
  size_t requestFrom(uint8_t peripheral, size_t responseSize) {
    received.assign(responseSize, 0);
    if (peripheral == 0x68 && sent.size() == 1 && sent[0] == 0x0B && responseSize == 6) {
      received[0] = uint16_t(motionX) >> 8;
      received[1] = uint8_t(motionX);
    } else if (peripheral == 0x5D && requestedRegister == 0x814E && responseSize == 1) {
      if (host::touch.pending) received[0] = host::touch.pressed ? 0x81 : 0x80;
    } else if (peripheral == 0x5D && requestedRegister == 0x814F && responseSize == 8) {
      coordinates(1, host::touch.x, host::touch.y);
    } else if (peripheral == 0x24 && responseSize == 2) {
      received[0] = 17;
    } else if (peripheral == 0x24 && responseSize == 17) {
      received[0] = 17;
      if (host::touch.pressed) {
        received[5] = 1;
        received[8] = 0x80;
        coordinates(9, 319 - host::touch.x, host::touch.y);
      }
      host::touch.pending = false;
    }
    return responseSize;
  }
  int read() {
    const uint8_t byte = received.front();
    received.pop_front();
    return byte;
  }

 private:
  void coordinates(size_t start, uint16_t x, uint16_t y) {
    received[start] = uint8_t(x);
    received[start + 1] = uint8_t(x >> 8);
    received[start + 2] = uint8_t(y);
    received[start + 3] = uint8_t(y >> 8);
  }
  uint8_t address;
  uint16_t requestedRegister = 0;
  std::deque<uint8_t> sent;
  std::deque<uint8_t> received;
};
inline TestWire Wire;
