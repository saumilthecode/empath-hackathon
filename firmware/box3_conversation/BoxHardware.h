#pragma once

#include <ESP_I2S.h>
#include <Wire.h>

constexpr uint32_t sampleRate = 16000;
constexpr uint8_t touchInterrupt = 3;
constexpr uint8_t ampEnable = 46;
constexpr uint8_t micMute = 1;
constexpr uint8_t touchTtAddress = 0x24;

I2SClass audioBus;
uint8_t touchAddress = 0;
bool microphoneReady = false;
bool speakerReady = false;
bool audioBusReady = false;
uint8_t motionAddress = 0;

bool probe(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission() == 0;
}

bool readBus(uint8_t address, uint8_t* bytes, size_t length) {
  if (Wire.requestFrom(address, length) != length) {
    return false;
  }
  for (size_t index = 0; index < length; ++index) {
    bytes[index] = Wire.read();
  }
  return true;
}

bool readTouchRegister(uint16_t reg, uint8_t* bytes, size_t length) {
  Wire.beginTransmission(touchAddress);
  Wire.write(uint8_t(reg >> 8));
  Wire.write(uint8_t(reg));
  return Wire.endTransmission(false) == 0 && readBus(touchAddress, bytes, length);
}

uint16_t little16(const uint8_t* bytes) {
  return uint16_t(bytes[0]) | (uint16_t(bytes[1]) << 8);
}

// GPIOs and report layouts follow Espressif's BOX-3 BSP and touch drivers.
void startTouch() {
  pinMode(touchInterrupt, INPUT);
  for (uint8_t address : {uint8_t(0x5D), uint8_t(0x14), touchTtAddress}) {
    if (probe(address)) {
      touchAddress = address;
      return;
    }
  }
}

bool touchUpdate(bool& pressed, uint16_t& x, uint16_t& y) {
  if (touchAddress == 0) return false;
  if (touchAddress == touchTtAddress) {
    if (digitalRead(touchInterrupt) != LOW) return false;
    uint8_t header[2];
    if (!readBus(touchAddress, header, sizeof(header))) return false;
    const auto size = little16(header);
    uint8_t report[107];
    if (size < 7 || size > sizeof(report) || !readBus(touchAddress, report, size)) return false;
    if (size == 14) return false;  // capacitive front button
    pressed = size >= 17 && (report[5] & 0x1F) && (report[8] & 0x80);
    if (pressed) {
      uint16_t rawX = little16(report + 9);
      y = little16(report + 11);
      if (rawX >= 320 || y >= 240) return false;
      x = 319 - rawX;
    }
    return true;
  }
  uint8_t status;
  if (!readTouchRegister(0x814E, &status, 1) || !(status & 0x80)) return false;
  uint8_t point[8] = {};
  const auto count = status & 0x0F;
  const bool readPoint = count > 0 && count <= 5 && !(status & 0x10) &&
                         readTouchRegister(0x814F, point, sizeof(point));
  Wire.beginTransmission(touchAddress);
  Wire.write(0x81);
  Wire.write(0x4E);
  Wire.write(0x00);
  Wire.endTransmission();
  pressed = readPoint;
  if (pressed) {
    x = little16(point + 1);
    y = little16(point + 3);
    if (x >= 320 || y >= 240) return false;
  }
  return true;
}

struct RegisterValue {
  uint8_t reg;
  uint8_t value;
};

template<size_t Size>
bool writeRegisters(uint8_t address, const RegisterValue (&registers)[Size]) {
  Wire.setClock(100000);  // Espressif's codec control clock; touch runs at 400 kHz.
  bool acknowledged = true;
  for (const auto& write : registers) {
    Wire.beginTransmission(address);
    Wire.write(write.reg);
    Wire.write(write.value);
    if (Wire.endTransmission() != 0) {
      acknowledged = false;
      break;
    }
  }
  Wire.setClock(400000);
  return acknowledged;
}

bool readMotionRegister(uint8_t address, uint8_t reg, uint8_t* bytes, size_t length) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  return Wire.endTransmission(false) == 0 && readBus(address, bytes, length);
}

void startMotion() {
  // Espressif uses the ICM-42607-P on BOX-3. The related ICM-42670 uses the same data registers.
  for (uint8_t address : {uint8_t(0x68), uint8_t(0x69)}) {
    uint8_t id = 0;
    if (!readMotionRegister(address, 0x75, &id, 1) || (id != 0x60 && id != 0x67)) continue;
    constexpr RegisterValue setup[] = {{0x21, 0x6A}, {0x1F, 0x03}}; // ±2 g, 50 Hz, accel only
    if (writeRegisters(address, setup)) motionAddress = address;
    return;
  }
}

bool motionSample(int16_t (&axes)[3]) {
  uint8_t data[6];
  if (!motionAddress || !readMotionRegister(motionAddress, 0x0B, data, sizeof(data))) return false;
  for (uint8_t axis = 0; axis < 3; ++axis) {
    axes[axis] = int16_t(uint16_t(data[axis * 2]) << 8 | data[axis * 2 + 1]);
    if (axes[axis] == INT16_MIN) return false;
  }
  return true;
}

bool micIsMuted() {
  return digitalRead(micMute) == LOW;
}

void initializeMicrophone() {
  if (!audioBusReady || micIsMuted()) return;
  // ESPHome's BOX-3 ES7210 settings: 16 kHz, 16-bit Philips I2S, no TDM,
  // 24 dB channel gain and 4.096 MHz MCLK. Only SDOUT1 (MIC1/2) is wired to RX.
  constexpr RegisterValue adc[] = {
    {0x00, 0xFF}, {0x00, 0x32}, {0x01, 0x3F}, // reset and gate codec clocks
    {0x09, 0x30}, {0x0A, 0x30},
    {0x23, 0x2A}, {0x22, 0x0A}, {0x20, 0x0A}, {0x21, 0x2A},
    {0x08, 0x10}, // preserve the reset value with slave mode selected
    {0x40, 0xC3}, {0x41, 0x70}, {0x42, 0x70},
    {0x11, 0x60}, {0x12, 0x00},
    {0x02, 0xC1}, {0x07, 0x20}, {0x04, 0x01}, {0x05, 0x00},
    // Initialize each input in the same order as the reference driver.
    {0x43, 0x00}, {0x44, 0x00}, {0x45, 0x00}, {0x46, 0x00},
    {0x4B, 0xFF}, {0x4C, 0xFF},
    {0x01, 0x34}, {0x4B, 0x00}, {0x43, 0x10}, {0x43, 0x18},
    {0x01, 0x34}, {0x4B, 0x00}, {0x44, 0x10}, {0x44, 0x18},
    {0x01, 0x20}, {0x4C, 0x00}, {0x45, 0x10}, {0x45, 0x18},
    {0x01, 0x20}, {0x4C, 0x00}, {0x46, 0x10}, {0x46, 0x18},
    // Start the chip's automatic power sequence last.
    {0x47, 0x08}, {0x48, 0x08}, {0x49, 0x08}, {0x4A, 0x08},
    {0x06, 0x04}, {0x4B, 0x0F}, {0x4C, 0x0F},
    {0x00, 0x71}, {0x00, 0x41},
  };
  microphoneReady = writeRegisters(0x40, adc);
}

void startAudio() {
  pinMode(ampEnable, OUTPUT);
  digitalWrite(ampEnable, LOW);
  pinMode(micMute, INPUT_PULLUP);
  audioBus.setPins(17, 45, 15, 16, 2);
  audioBus.setTimeout(24);
  audioBusReady = audioBus.begin(I2S_MODE_STD, sampleRate, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
  if (!audioBusReady) return;
  initializeMicrophone();

  // ES8311 DAC precharge, clock and output route follow Espressif's codec
  // open/set_fs/start order. The external amplifier stays off until playback.
  constexpr RegisterValue dac[] = {
    {0x0D, 0xFA}, {0x44, 0x08}, {0x44, 0x08}, {0x01, 0x30},
    {0x02, 0x00}, {0x03, 0x10}, {0x16, 0x24}, {0x04, 0x10},
    {0x05, 0x00}, {0x0B, 0x00}, {0x0C, 0x00},
    {0x10, 0x1F}, {0x11, 0x7F}, {0x00, 0x80},
    {0x01, 0x3F}, {0x13, 0x10}, {0x1B, 0x0A}, {0x1C, 0x6A}, {0x44, 0x58},
    {0x09, 0x0C}, {0x0A, 0x0C},  // 16-bit Philips slots
    {0x02, 0x00}, {0x05, 0x00}, {0x03, 0x10}, {0x04, 0x20},
    {0x07, 0x00}, {0x08, 0xFF}, {0x06, 0x03},  // 16 kHz, 256 × fs MCLK
    {0x00, 0x80}, {0x01, 0x3F},
    {0x17, 0xBF}, {0x0E, 0x02}, {0x12, 0x00}, {0x14, 0x1A},
    {0x0D, 0x01}, {0x15, 0x40}, {0x37, 0x08}, {0x45, 0x00},
    {0x31, 0x00}, {0x32, 0xB8},
  };
  speakerReady = writeRegisters(0x18, dac);
  if (!speakerReady) {
    delay(15);
    speakerReady = writeRegisters(0x18, dac);
  }
}
