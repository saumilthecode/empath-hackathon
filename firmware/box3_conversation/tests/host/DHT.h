#pragma once

#include <cmath>

constexpr int DHT11 = 11;

class DHT {
 public:
  DHT(int, int) {}
  void begin() {}
  float readHumidity() const { return NAN; }
  float readTemperature() const { return NAN; }
};
