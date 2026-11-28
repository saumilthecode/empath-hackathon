#include <Arduino.h>

#ifndef EMPATH_PULSE_PIN
#define EMPATH_PULSE_PIN 9
#endif

constexpr uint8_t pulsePin = EMPATH_PULSE_PIN;
constexpr uint8_t buttonPin = 6;
constexpr uint8_t indicatorPin = 4;
constexpr uint32_t sampleIntervalMs = 10;
constexpr uint32_t debounceMs = 25;
constexpr uint32_t announceIntervalMs = 2000;
constexpr char identityLine[] = "EMPATH EMBAND 1\n";
constexpr char buttonLine[] = "BUTTON PRESS\n";

uint32_t lastSampleAt;
uint32_t buttonChangedAt;
uint32_t lastAnnouncedAt;
bool rawPressed;
bool stablePressed;
bool identityPending = true;
uint8_t pendingPresses = 0;

bool tryWriteLine(const char *line, size_t length) {
  return Serial.availableForWrite() >= static_cast<int>(length) &&
         Serial.write(reinterpret_cast<const uint8_t *>(line), length) == length;
}

void updateButton(uint32_t now) {
  const bool pressed = digitalRead(buttonPin) == LOW;
  if (pressed != rawPressed) {
    rawPressed = pressed;
    buttonChangedAt = now;
  }
  if (pressed == stablePressed || now - buttonChangedAt < debounceMs) {
    return;
  }

  stablePressed = pressed;
  digitalWrite(indicatorPin, pressed ? HIGH : LOW);
  if (pressed && pendingPresses < UINT8_MAX) {
    ++pendingPresses;
  }
}

void serviceSerial(uint32_t now) {
  if (!identityPending) {
    identityPending = Serial.read() == '?' || now - lastAnnouncedAt >= announceIntervalMs;
  }
  if (identityPending && tryWriteLine(identityLine, sizeof(identityLine) - 1)) {
    identityPending = false;
    lastAnnouncedAt = now;
  }
  if (pendingPresses && tryWriteLine(buttonLine, sizeof(buttonLine) - 1)) {
    --pendingPresses;
  }
}

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);
#endif
  analogReadResolution(12);
  analogSetPinAttenuation(pulsePin, ADC_11db);
  pinMode(buttonPin, INPUT_PULLUP);
  pinMode(indicatorPin, OUTPUT);
  stablePressed = rawPressed = digitalRead(buttonPin) == LOW;
  digitalWrite(indicatorPin, stablePressed ? HIGH : LOW);
  lastSampleAt = buttonChangedAt = millis();
}

void loop() {
  const uint32_t now = millis();
  updateButton(now);
  serviceSerial(now);

  if (now - lastSampleAt >= sampleIntervalMs) {
    lastSampleAt = now;
    const unsigned int sample = analogRead(pulsePin);
    char line[6];  // Four digits, newline and terminator.
    const int length = snprintf(line, sizeof(line), "%u\n", sample);
    tryWriteLine(line, length);
  }
  delay(1);
}
