#pragma once

#include <stdint.h>
#include <stdlib.h>

enum class NavigationKey { none, previous, next, left, right, select };

class JoystickNavigation {
 public:
  NavigationKey update(int x, int y, bool pressed, bool usbMounted, uint32_t now) {
    if (!usbMounted) {
      centerSamples = 0;
      calibrated = waitingForNeutral = checkingNeutral = false;
      candidate = NavigationKey::none;
      return NavigationKey::none;
    }
    if (!calibrated) {
      learnCenter(x, y, pressed, now);
      return NavigationKey::none;
    }

    const int xMovement = x - centerX;
    const int yMovement = y - centerY;
    const bool centered = abs(xMovement) <= neutralBand && abs(yMovement) <= neutralBand;
    if (waitingForNeutral) {
      if (!centered || pressed) {
        checkingNeutral = false;
      } else if (!checkingNeutral) {
        checkingNeutral = true;
        neutralSince = now;
      } else if (now - neutralSince >= 65) {
        waitingForNeutral = false;
        checkingNeutral = false;
      }
      return NavigationKey::none;
    }

    NavigationKey requested = NavigationKey::none;
    if (pressed) {
      if (centered) requested = NavigationKey::select;
    } else if (abs(xMovement) <= neutralBand && abs(yMovement) >= directionThreshold) {
      requested = yMovement < 0 ? NavigationKey::previous : NavigationKey::next;
    } else if (abs(yMovement) <= neutralBand && abs(xMovement) >= directionThreshold) {
      requested = xMovement < 0 ? NavigationKey::left : NavigationKey::right;
    }

    if (requested != candidate) {
      candidate = requested;
      candidateSince = now;
    }
    if (requested != NavigationKey::none && now - candidateSince >= 40) {
      candidate = NavigationKey::none;
      waitingForNeutral = true;
      return requested;
    }
    return NavigationKey::none;
  }

 private:
  static constexpr int neutralBand = 265;
  static constexpr int directionThreshold = 620;
  int centerX = 0;
  int centerY = 0;
  int32_t centerSumX = 0;
  int32_t centerSumY = 0;
  uint16_t centerSamples = 0;
  uint32_t centerSince = 0;
  uint32_t candidateSince = 0;
  uint32_t neutralSince = 0;
  bool calibrated = false;
  bool waitingForNeutral = false;
  bool checkingNeutral = false;
  NavigationKey candidate = NavigationKey::none;

  void learnCenter(int x, int y, bool pressed, uint32_t now) {
    if (pressed || abs(x - 1650) > 315 || abs(y - 1650) > 315) {
      centerSamples = 0;
      return;
    }
    if (centerSamples && (abs(x - centerX) > 80 || abs(y - centerY) > 80)) centerSamples = 0;
    if (!centerSamples) {
      centerX = x;
      centerY = y;
      centerSince = now;
      centerSumX = centerSumY = 0;
    }
    centerSumX += x;
    centerSumY += y;
    ++centerSamples;
    if (now - centerSince >= 450) {
      centerX = centerSumX / centerSamples;
      centerY = centerSumY / centerSamples;
      calibrated = true;
    }
  }
};
