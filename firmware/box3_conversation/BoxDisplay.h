#pragma once

#include <Adafruit_GFX.h>
#include <SPI.h>
#include <Wire.h>
#include <initializer_list>

// The BOX-3 panel uses four-wire SPI.
constexpr uint8_t lcdDc = 4;
constexpr uint8_t lcdCs = 5;
constexpr uint8_t lcdMosi = 6;
constexpr uint8_t lcdClock = 7;
constexpr uint8_t lcdReset = 48;
constexpr uint8_t lcdBacklight = 47;
constexpr int screenWidth = 320;
constexpr int screenHeight = 240;

const SPISettings displaySpiSettings(40000000, MSBFIRST, SPI_MODE0);
SPIClass displayBus(HSPI);
GFXcanvas16* canvas = nullptr;
uint32_t screenRevision = 0;

void writeDisplayCommand(uint8_t command, std::initializer_list<uint8_t> data = {}) {
  digitalWrite(lcdDc, LOW);
  displayBus.write(command);
  digitalWrite(lcdDc, HIGH);
  if (data.size()) {
    displayBus.writeBytes(data.begin(), data.size());
  }
}

void sendDisplayCommand(uint8_t command, std::initializer_list<uint8_t> data = {}) {
  displayBus.beginTransaction(displaySpiSettings);
  digitalWrite(lcdCs, LOW);
  writeDisplayCommand(command, data);
  digitalWrite(lcdCs, HIGH);
  displayBus.endTransaction();
}

void flushDisplayRows(int first, int count) {
  const int last = first + count - 1;
  const int lastColumn = screenWidth - 1;
  displayBus.beginTransaction(displaySpiSettings);
  digitalWrite(lcdCs, LOW);
  writeDisplayCommand(0x2A, {0, 0, uint8_t(lastColumn >> 8), uint8_t(lastColumn)});
  writeDisplayCommand(0x2B, {uint8_t(first >> 8), uint8_t(first), uint8_t(last >> 8), uint8_t(last)});
  writeDisplayCommand(0x2C);
  displayBus.writePixels(canvas->getBuffer() + first * screenWidth,
                         count * screenWidth * sizeof(uint16_t));
  digitalWrite(lcdCs, HIGH);
  displayBus.endTransaction();
  if (++screenRevision == 0) ++screenRevision;
}

void startDisplay() {
  pinMode(lcdBacklight, OUTPUT);
  digitalWrite(lcdBacklight, LOW);
  pinMode(lcdReset, OUTPUT);
  digitalWrite(lcdReset, HIGH);
  delay(10);
  digitalWrite(lcdReset, LOW);
  delay(120);

  Wire.beginTransmission(0x24);  // A TT21100 touch controller is paired with ST7789.
  const bool hasSt7789 = Wire.endTransmission() == 0;

  if (!displayBus.begin(lcdClock, -1, lcdMosi, -1)) {
    return;
  }
  pinMode(lcdCs, OUTPUT);
  digitalWrite(lcdCs, HIGH);
  pinMode(lcdDc, OUTPUT);

  if (!hasSt7789) {
    // The ILI panel needs the BOX-3-specific power and gamma settings.
    sendDisplayCommand(0xC8, {0xFF, 0x93, 0x42});
    sendDisplayCommand(0xC0, {0x0E, 0x0E});
    sendDisplayCommand(0xC5, {0xD0});
    sendDisplayCommand(0xC1, {0x02});
    sendDisplayCommand(0xB4, {0x02});
    sendDisplayCommand(0xE0, {0x00, 0x03, 0x08, 0x06, 0x13, 0x09, 0x39, 0x39,
                              0x48, 0x02, 0x0A, 0x08, 0x17, 0x17, 0x0F});
    sendDisplayCommand(0xE1, {0x00, 0x28, 0x29, 0x01, 0x0D, 0x03, 0x3F, 0x33,
                              0x52, 0x04, 0x0F, 0x0E, 0x37, 0x38, 0x0F});
    sendDisplayCommand(0xB1, {0x00, 0x1B});
    sendDisplayCommand(0xB7, {0x06});
  }
  sendDisplayCommand(0x11);  // Exit sleep.
  delay(120);
  // Mirror both axes and use BGR, as in the BSP's panel configuration.
  sendDisplayCommand(0x36, {0xC8});
  sendDisplayCommand(0x3A, {0x55});  // RGB565.
  if (hasSt7789) {
    sendDisplayCommand(0xB0, {0x00, 0xF0});  // Send the high pixel byte first.
  }
  sendDisplayCommand(0x29);  // Display on.

  static GFXcanvas16 display(screenWidth, screenHeight);
  if (!display.getBuffer()) {
    return;
  }
  canvas = &display;

  digitalWrite(lcdBacklight, HIGH);
}
