#include <Adafruit_GFX.h>
#include <SPI.h>
#include <Wire.h>
#include <initializer_list>

constexpr uint8_t pulsePin = 9;  // G9 on the BOX-3-BREAD adapter.
constexpr uint8_t lcdDc = 4;
constexpr uint8_t lcdCs = 5;
constexpr uint8_t lcdMosi = 6;
constexpr uint8_t lcdClock = 7;
constexpr uint8_t lcdReset = 48;
constexpr uint8_t lcdBacklight = 47;
constexpr int screenWidth = 320;
constexpr int screenHeight = 240;
constexpr int chartX = 20;
constexpr int chartY = 58;
constexpr int chartWidth = 280;
constexpr int chartHeight = 144;
constexpr unsigned long sampleIntervalMs = 10;
constexpr unsigned long frameIntervalMs = 100;

constexpr uint16_t backgroundColor = 0x0863;
constexpr uint16_t gridColor = 0x21AA;
constexpr uint16_t traceColor = 0x5FD5;

// LCD wiring and controller detection follow Espressif's ESP-BOX-3 BSP.
// https://github.com/espressif/esp-bsp/tree/master/bsp/esp-box-3
const SPISettings displaySpiSettings(40000000, MSBFIRST, SPI_MODE0);
SPIClass displayBus(HSPI);
GFXcanvas16* canvas = nullptr;
const char* lcdController = "uninitialized";
unsigned long renderedFrames = 0;

uint16_t history[chartWidth];
int historyWriteIndex = 0;
int historyCount = 0;
int pairSum = 0;
int pairCount = 0;
unsigned long lastSampleMs = 0;
unsigned long lastFrameMs = 0;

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
}

void startDisplay() {
  pinMode(lcdBacklight, OUTPUT);
  digitalWrite(lcdBacklight, LOW);
  pinMode(lcdReset, OUTPUT);
  digitalWrite(lcdReset, HIGH);
  delay(10);
  digitalWrite(lcdReset, LOW);
  delay(120);

  Wire.begin(8, 18);
  Wire.beginTransmission(0x24);  // A TT21100 touch controller is paired with ST7789.
  const bool hasSt7789 = Wire.endTransmission() == 0;
  Wire.end();

  lcdController = hasSt7789 ? "ST7789" : "ILI9341";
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

  display.fillScreen(backgroundColor);
  display.setTextColor(0xFFFF);
  display.setTextSize(2);
  display.setCursor(20, 15);
  display.print("EMpath pulse signal");
  display.setTextSize(1);
  display.setCursor(20, 41);
  display.print("Live PulseSensor / GPIO9");
  display.setCursor(20, 226);
  display.print("Rest a fingertip lightly on the sensor.");
  flushDisplayRows(0, screenHeight);
  digitalWrite(lcdBacklight, HIGH);
}

int historyAt(int index) {
  const int oldest = (historyWriteIndex + chartWidth - historyCount) % chartWidth;
  return history[(oldest + index) % chartWidth];
}

void drawWaveform() {
  canvas->fillRect(chartX, chartY, chartWidth, chartHeight, backgroundColor);
  canvas->drawRect(chartX, chartY, chartWidth, chartHeight, gridColor);
  for (int row = 1; row < 4; ++row) {
    canvas->drawFastHLine(chartX + 1, chartY + row * chartHeight / 4, chartWidth - 2, gridColor);
  }
  for (int col = 40; col < chartWidth; col += 40) {
    canvas->drawFastVLine(chartX + col, chartY + 1, chartHeight - 2, gridColor);
  }

  int low = historyAt(0);
  int high = low;
  for (int index = 1; index < historyCount; ++index) {
    const int value = historyAt(index);
    low = min(low, value);
    high = max(high, value);
  }
  canvas->fillRect(chartX, 209, chartWidth, 8, backgroundColor);
  canvas->setCursor(chartX, 209);
  canvas->print("ADC range ");
  canvas->print(low);
  canvas->print(" to ");
  canvas->print(high);
  const int padding = max(10, (80 - (high - low)) / 2);
  low -= padding;
  high += padding;

  int x = chartX + chartWidth - historyCount;
  int previousY = map(historyAt(0), low, high, chartY + chartHeight - 6, chartY + 5);
  for (int index = 1; index < historyCount; ++index) {
    const int y = map(historyAt(index), low, high, chartY + chartHeight - 6, chartY + 5);
    canvas->drawLine(x, previousY, x + 1, y, traceColor);
    previousY = y;
    ++x;
  }
  flushDisplayRows(chartY, 217 - chartY);
  ++renderedFrames;
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetPinAttenuation(pulsePin, ADC_11db);
  startDisplay();
}

void loop() {
  const unsigned long now = millis();
  if (now - lastSampleMs >= sampleIntervalMs) {
    lastSampleMs = now;
    const int reading = analogRead(pulsePin);
    if (Serial.availableForWrite() >= 6) {
      Serial.println(reading);
    }
    pairSum += reading;
    if (++pairCount == 2) {
      history[historyWriteIndex] = pairSum / pairCount;
      historyWriteIndex = (historyWriteIndex + 1) % chartWidth;
      historyCount = min(historyCount + 1, chartWidth);
      pairCount = 0;
      pairSum = 0;
    }
  }
  if (canvas && historyCount >= 2 && now - lastFrameMs >= frameIntervalMs) {
    lastFrameMs = now;
    drawWaveform();
  }
  if (Serial.available() && Serial.read() == '?') {
    Serial.printf("LCD %s frames=%lu\n", lcdController, renderedFrames);
  }
  delay(1);
}
