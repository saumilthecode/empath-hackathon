#include <Arduino.h>
#include <USB.h>
#include <USBHIDKeyboard.h>
#include <class/hid/hid.h>

#include "navigation.h"

#if ARDUINO_USB_MODE != 0
#error "Select USB-OTG (TinyUSB) for the EMpath joystick."
#endif

#ifndef EMPATH_JOYSTICK_Y_PIN
#define EMPATH_JOYSTICK_Y_PIN 5
#endif

static_assert(EMPATH_JOYSTICK_Y_PIN == 5 || EMPATH_JOYSTICK_Y_PIN == 2,
              "Use GPIO5 or GPIO2 for the joystick Y axis.");

constexpr uint8_t xPin = 4;
constexpr uint8_t yPin = EMPATH_JOYSTICK_Y_PIN;
constexpr uint8_t switchPin = 6;
constexpr uint8_t joystickPower = 7;
constexpr bool reverseX = false;
constexpr bool reverseY = false;

USBHIDKeyboard keyboard;
JoystickNavigation navigation;

void sendKey(NavigationKey key) {
  KeyReport press{};
  switch (key) {
    case NavigationKey::previous:
      press.modifiers = KEYBOARD_MODIFIER_LEFTSHIFT;
      press.keys[0] = HID_KEY_TAB;
      break;
    case NavigationKey::next:
      press.keys[0] = HID_KEY_TAB;
      break;
    case NavigationKey::left:
      press.keys[0] = HID_KEY_ARROW_LEFT;
      break;
    case NavigationKey::right:
      press.keys[0] = HID_KEY_ARROW_RIGHT;
      break;
    case NavigationKey::select:
      press.keys[0] = HID_KEY_ENTER;
      break;
    case NavigationKey::none:
      return;
  }
  keyboard.sendReport(&press);
  KeyReport release{};
  keyboard.sendReport(&release);
}

void setup() {
  pinMode(switchPin, INPUT_PULLUP);
  pinMode(joystickPower, OUTPUT);
  digitalWrite(joystickPower, LOW);
  analogReadResolution(12);
  analogSetPinAttenuation(xPin, ADC_11db);
  analogSetPinAttenuation(yPin, ADC_11db);
  delay(20);
  // The joystick is a passive two-potentiometer module. Power it after reset.
  digitalWrite(joystickPower, HIGH);

  keyboard.begin();
  USB.productName("EMpath Joystick");
  USB.begin();
}

void loop() {
  const bool mounted = static_cast<bool>(USB);
  const int x = analogReadMilliVolts(xPin);
  const int y = analogReadMilliVolts(yPin);
  const bool pressed = digitalRead(switchPin) == LOW;
  const NavigationKey key = navigation.update(reverseX ? 3300 - x : x, reverseY ? 3300 - y : y,
                                               pressed, mounted, millis());
  if (mounted) sendKey(key);
  delay(8);
}
