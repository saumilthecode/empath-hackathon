#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <type_traits>

#define PROGMEM
class __FlashStringHelper;

using std::isfinite;
using std::lround;
using std::max;
using std::min;
using std::size_t;
using std::sqrt;

class String {
 public:
  String() = default;
  String(const char* text) : value(text ? text : "") {}

  template <typename Integer, std::enable_if_t<std::is_integral_v<Integer>, int> = 0>
  explicit String(Integer number) : value(std::to_string(number)) {}

  const char* c_str() const { return value.c_str(); }
  size_t length() const { return value.size(); }
  void reserve(size_t size) { value.reserve(size); }
  char operator[](size_t index) const { return value[index]; }

  bool concat(const char* text) {
    value += text;
    return true;
  }

  String substring(size_t start, size_t end) const { return String(value.substr(start, end - start).c_str()); }
  String& operator+=(char c) { value += c; return *this; }
  String& operator+=(const char* text) { value += text; return *this; }
  String operator+(const char* text) const { return String((value + text).c_str()); }
  friend String operator+(const char* prefix, const String& suffix) {
    return String((prefix + suffix.value).c_str());
  }
  bool operator==(const String& other) const { return value == other.value; }
  bool operator!=(const String& other) const { return !(*this == other); }

 private:
  std::string value;
};

class Print {
 public:
  virtual ~Print() = default;
  virtual size_t write(uint8_t byte) = 0;
  virtual size_t print(const String& value) {
    size_t written = 0;
    for (size_t i = 0; i < value.length(); ++i) written += write(value[i]);
    return written;
  }
};

namespace host {
struct Touch {
  bool pending = false;
  bool pressed = false;
  uint16_t x = 0;
  uint16_t y = 0;
};
inline Touch touch;
inline bool ttTouch = false;
inline bool micMuted = false;
inline uint32_t now = 0;
inline std::array<uint16_t, 320 * 240> pixels{};
}

constexpr int HIGH = 1;
constexpr int LOW = 0;
constexpr int INPUT = 1;
constexpr int OUTPUT = 2;
constexpr int INPUT_PULLUP = 3;
constexpr int INPUT_PULLDOWN = 4;
constexpr int ADC_11db = 3;

inline unsigned long millis() { return host::now; }
inline void delay(unsigned long ms) { host::now += ms; }
inline void delayMicroseconds(unsigned int) {}
inline void yield() {}
inline double radians(double degrees) { return degrees * 0.017453292519943295; }
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int digitalRead(int pin) {
  if (pin == 1) return host::micMuted ? LOW : HIGH;
  if (pin == 3) return host::touch.pending ? LOW : HIGH;
  return LOW;
}
inline int analogRead(int) { return 1940; }
inline void analogReadResolution(int) {}
inline void analogSetPinAttenuation(int, int) {}
inline void* ps_malloc(size_t bytes) { return std::malloc(bytes); }

template <typename Value>
Value constrain(Value value, Value low, Value high) { return std::clamp(value, low, high); }

class TestSerial {
 public:
  void setRxBufferSize(size_t) {}
  void setTxBufferSize(size_t) {}
  void setTxTimeoutMs(uint32_t) {}
  void begin(unsigned long) {}
  explicit operator bool() const { return true; }
  int available() const { return static_cast<int>(input.size()); }
  int availableForWrite() const { return 4096; }
  int read() {
    if (input.empty()) return -1;
    const uint8_t byte = input.front();
    input.pop_front();
    return byte;
  }
  size_t print(const String& line) {
    output += line.c_str();
    return line.length();
  }
  void printf(const char* format, ...) {
    char line[1024];
    va_list args;
    va_start(args, format);
    std::vsnprintf(line, sizeof(line), format, args);
    va_end(args);
    output += line;
  }
  std::deque<uint8_t> input;
  std::string output;
};
inline TestSerial Serial;
