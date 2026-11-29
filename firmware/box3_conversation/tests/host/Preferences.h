#pragma once

#include <cstddef>
#include <optional>

class Preferences {
 public:
  bool begin(const char*) { return true; }
  bool getBool(const char*, bool fallback) const { return stored.value_or(fallback); }
  std::size_t putBool(const char*, bool value) {
    stored = value;
    return 1;
  }

 private:
  static inline std::optional<bool> stored;
};
